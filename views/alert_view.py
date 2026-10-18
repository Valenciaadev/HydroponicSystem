"""Human-readable notifications over the existing durable incident service."""
from uuid import uuid4
import logging
from PyQt5 import sip
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
from services.alert_service import AlertService
from controllers.alert_tick_controller import AlertTickController
from controllers.control_controller import ControlController
from views.presentation_text import local_time, notification_text
from views.ui_components import EmptyStateCard
from views.background import BackgroundCall
from config.logging_config import get_logger, log_event

LOGGER = get_logger(__name__)

STATUS_LABELS = {"open": "Pendiente de revisar", "acknowledged": "Ya revisada; el problema continúa", "resolved": "Problema resuelto"}
SEVERITY_LABELS = {"critical": "Atención urgente", "warning": "Requiere atención", "info": "Información"}

class AlertView(QWidget):
    def __init__(self, parent_app, embed=False, *, service=None, defer_load=False):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        self.service = service or AlertService()
        self.repository = self.service.repository
        self.alerts = []
        self.action_buttons = {}
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._read_finished)
        self._defer_load = defer_load
        self._load_status = "idle"
        self._read_generation = 0
        self._accept_reads = True
        self._load_again = False
        self._snapshot_user_id = None
        self._snapshot_session = None
        self._ack_pending = False
        self._ack_result = None
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("Notificaciones")
        title.setProperty("uiRole", "pageTitle")
        header.addWidget(title, 1)
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.clicked.connect(self.refresh_async)
        header.addWidget(self.refresh_button)
        root.addLayout(header)
        hint = QLabel("Revisa lo que necesita atención. ‘Ya la revisé’ registra que viste el aviso; el problema se cerrará cuando el sistema confirme su recuperación.")
        hint.setWordWrap(True)
        hint.setProperty("uiRole", "muted")
        root.addWidget(hint)
        self.count_label = QLabel()
        root.addWidget(self.count_label)
        self.filter_combo = QComboBox()
        for label, value in (("Problemas actuales", "active"), ("Pendientes de revisar", "open"), ("Resueltos", "resolved"), ("Todos", "all")):
            self.filter_combo.addItem(label, value)
        self.filter_combo.currentIndexChanged.connect(self.render_notifications)
        root.addWidget(self.filter_combo)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        root.addWidget(self.notice)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        container = QWidget()
        self.cards_layout = QVBoxLayout(container)
        self.cards_layout.setContentsMargins(0, 0, 8, 0)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(container)
        root.addWidget(self.scroll, 1)
        if defer_load:
            self.render_notifications()  # No DB read until the panel is shown.
        else:
            self.refresh()

    def _user_id(self):
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _session(self):
        controller = getattr(self.parent_app, "control_controller", None)
        return controller.state.session if isinstance(controller, ControlController) else None

    def _owns_review(self, user_id, session):
        if sip.isdeleted(self) or not self._accept_reads:
            return False
        try:
            return user_id == self._user_id() and session is self._session()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.alert.identity.failed",
                      component="alert_view", operation="review_context",
                      exception_type=type(error).__name__, outcome="failed")
            return False

    def _show_notice(self, text=None, *, error=False):
        self.notice.setVisible(bool(text))
        if text:
            self.notice.setProperty("notice", "error" if error else "info")
            self.notice.setText(text)
            self.notice.style().unpolish(self.notice)
            self.notice.style().polish(self.notice)

    def _acknowledge(self, alert):
        if self._ack_pending:
            return
        try:
            user_id = self._user_id()
        except Exception as error:
            self._failed(error)
            return
        if user_id is None:
            self._show_notice("Inicia sesión para registrar que revisaste esta notificación.", error=True)
            return
        session = self._session()
        generation = self._read_generation
        if user_id != self._snapshot_user_id or session is not self._snapshot_session or not self._accept_reads:
            self.refresh_async()
            return  # Never acknowledge an old card for a different session.
        controller = getattr(self.parent_app, "alert_controller", None)
        controller = controller if isinstance(controller, AlertTickController) else None
        lease = controller.begin_review() if controller is not None else None
        if controller is not None and lease is None:
            self._show_notice("Los avisos se están evaluando o la aplicación está cerrando. Vuelve a intentarlo cuando termine.", error=True)
            return
        attempted, confirmed = False, False
        try:
            # begin_review emits state: an earlier subscriber may logout, hide
            # this panel, relogin as the same actor, or start closing Main.
            if (self._ack_pending or generation != self._read_generation
                    or user_id != self._snapshot_user_id or session is not self._snapshot_session
                    or not self._owns_review(user_id, session)
                    or (controller is not None and controller.state.closing)):
                return
            self._ack_pending = True
            self._reader.cancel_delivery()
            for button in self.action_buttons.values():
                button.setEnabled(False)
                button.setText("Guardando…")
            attempted = True
            try:
                self.service.acknowledge(alert["alert_uuid"], user_id, f"desktop-alert-ack-{uuid4()}")
                confirmed = True
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "desktop.alert.ack.failed",
                          component="alert_view", operation="acknowledge",
                          exception_type=type(error).__name__, outcome="unconfirmed")
        except Exception as error:
            self._ack_pending = False
            log_event(LOGGER, logging.ERROR, "desktop.alert.review.failed",
                      component="alert_view", operation="review_context",
                      exception_type=type(error).__name__, outcome="unconfirmed")
            if not sip.isdeleted(self) and self._accept_reads:
                self._show_notice("No se pudo preparar la revisión. Actualiza los avisos antes de continuar.", error=True)
            return
        finally:
            if controller is not None:
                controller.finish_review(lease, confirmed=confirmed if attempted else True)
        if (generation != self._read_generation or not self._owns_review(user_id, session)
                or (controller is not None and controller.state.closing)):
            self._ack_pending = False
            return
        self._ack_result = confirmed, user_id, session
        # Re-read the durable status, never retry an ambiguous write or invent
        # resolution. The write remains synchronous; only its refresh is async.
        if self._defer_load:
            self.refresh_async()
        else:
            self.refresh()

    def render_notifications(self):
        while self.cards_layout.count():
            widget = self.cards_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.action_buttons = {}
        if self._load_status != "ready":
            self.count_label.setText("Cargando avisos…" if self._load_status == "loading" else "Conteo no disponible")
            title, detail = {
                "loading": ("Cargando notificaciones", "Espera mientras se consultan los avisos."),
                "error": ("No se pudieron cargar las notificaciones", "Pulsa Actualizar para reintentar."),
            }.get(self._load_status, ("Actualiza las notificaciones", "El panel consultará los avisos al abrirse."))
            self.cards_layout.addWidget(EmptyStateCard(title, detail))
            return
        active = sum(item["status_key"] != "resolved" for item in self.alerts)
        pending = sum(item["status_key"] == "open" for item in self.alerts)
        self.count_label.setText(f"{active} problemas actuales · {pending} pendientes de revisar")
        selected = self.filter_combo.currentData()
        visible = [item for item in self.alerts if selected == "all" or
                   (selected == "active" and item["status_key"] != "resolved") or item["status_key"] == selected]
        visible.sort(key=lambda item: (item["severity_key"] != "critical", item["status_key"] != "open"))
        if not visible:
            self.cards_layout.addWidget(EmptyStateCard("No hay notificaciones en esta sección", "Los avisos aparecerán cuando el sistema detecte un problema."))
        for alert in visible:
            card = QFrame()
            card.setProperty("uiCard", True)
            body = QVBoxLayout(card)
            body.setContentsMargins(16, 12, 16, 12)
            body.setSpacing(8)
            title, detail = notification_text(alert)
            heading = QLabel(title)
            heading.setProperty("uiRole", "sectionTitle")
            heading.setWordWrap(True)
            body.addWidget(heading)
            message = QLabel(detail)
            message.setWordWrap(True)
            body.addWidget(message)
            state = QLabel(SEVERITY_LABELS.get(alert["severity_key"], "Información") + " · " + STATUS_LABELS.get(alert["status_key"], "Por comprobar"))
            state.setProperty("uiRole", "muted")
            state.setWordWrap(True)
            body.addWidget(state)
            actions = QHBoxLayout()
            when = QLabel("Último aviso: " + local_time(alert.get("last_occurred_at")))
            when.setProperty("uiRole", "muted")
            actions.addWidget(when, 1)
            button = QPushButton("Ya la revisé" if alert["status_key"] == "open" else "Revisada" if alert["status_key"] == "acknowledged" else "Resuelta")
            button.setProperty("variant", "outline")
            button.setProperty("reviewable", alert["status_key"] == "open")
            button.setEnabled(alert["status_key"] == "open" and self._snapshot_user_id is not None and not self._ack_pending)
            button.setToolTip("Registra tu revisión; no confirma la recuperación del equipo.")
            button.clicked.connect(lambda _checked=False, current=alert: self._acknowledge(current))
            self.action_buttons[alert["alert_uuid"]] = button
            actions.addWidget(button)
            body.addLayout(actions)
            self.cards_layout.addWidget(card)

    def _read_alerts(self):
        if not self.repository.is_schema_ready():
            raise RuntimeError("schema no disponible")
        return self.repository.list_alerts(limit=200)

    def refresh_async(self):
        self._read_generation += 1
        self._reader.cancel_delivery()
        self._load_again = True
        self.alerts = []
        self._snapshot_user_id = None
        self._show_notice()
        if not self._accept_reads:
            self._load_status = "idle"
            self.render_notifications()
            return False
        self._load_status = "loading"
        self.render_notifications()
        self.refresh_button.setText("Cargando…")
        self.refresh_button.setEnabled(False)
        if self._reader.running:
            return False
        return self._start_read()

    def _owns_result(self, generation, user_id, session=None):
        if not self._accept_reads or generation != self._read_generation:
            return False
        try:
            return user_id == self._user_id() and session is self._session()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.alert.identity.failed",
                      component="alert_view", operation="delivery",
                      exception_type=type(error).__name__, outcome="failed")
            return False

    def _start_read(self):
        self._load_again = False
        generation = self._read_generation
        try:
            user_id = self._user_id()
            session = self._session()
            ready, query = self.repository.is_schema_ready, self.repository.list_alerts
            def read():
                if not ready():
                    raise RuntimeError("Schema de avisos no disponible.")
                return query(limit=200)
            def loaded(rows):
                if not self._owns_result(generation, user_id, session):
                    self._load_status = "idle"
                    self.render_notifications()
                    return
                try:
                    self._snapshot_user_id = user_id
                    self._snapshot_session = session
                    self._loaded(rows)
                except Exception as error:
                    self._failed(error)
            def failed(error):
                if self._owns_result(generation, user_id, session):
                    self._failed(error)
                else:
                    self._load_status = "idle"
                    self.render_notifications()
            return self._reader.start(read, loaded, failed)
        except Exception as error:
            self._failed(error)
            self._read_finished()
            return False

    def _loaded(self, alerts):
        self._load_status = "ready"
        self.alerts = alerts
        self._show_notice()
        self.render_notifications()

    def _failed(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.alert.read.failed",
                  component="alert_view", operation="list_alerts",
                  exception_type=type(error).__name__, outcome="failed")
        self._load_status = "error"
        self._snapshot_user_id = None
        self.alerts = []
        self._show_notice("Las notificaciones no están disponibles. Comprueba la conexión y la versión de la base de datos.", error=True)
        self.render_notifications()

    def refresh(self):
        self._read_generation += 1
        self._load_again = False
        self._reader.cancel_delivery()
        try:
            self._snapshot_user_id = self._user_id()
            self._snapshot_session = self._session()
            self._loaded(self._read_alerts())
        except Exception as error:
            self._failed(error)
        finally:
            self._read_finished()

    def _read_finished(self):
        if self._reader.running:
            return
        if self._load_again and self._accept_reads:
            self._start_read()
            return
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        result, self._ack_result = self._ack_result, None
        was_ack_pending, self._ack_pending = self._ack_pending, False
        if was_ack_pending and self._load_status == "ready":
            try:
                for button in self.action_buttons.values():
                    button.setEnabled(bool(button.property("reviewable")) and self._snapshot_user_id is not None)
            except Exception as error:
                self._failed(error)
        if result is not None and self._owns_result(self._read_generation, result[1], result[2]):
            if result[0] and self._load_status != "ready":
                self._show_notice("Tu revisión se guardó, pero no se pudo actualizar el panel.", error=True)
            elif not result[0]:
                self._show_notice("No se pudo confirmar tu revisión. Comprueba el estado actual antes de volver a intentarlo.", error=True)

    def stop_reads(self):
        self._accept_reads = False
        self._read_generation += 1
        self._load_again = False
        self._reader.cancel_delivery()
        self._snapshot_user_id = None
        self.alerts = []
        self._load_status = "idle"
        self._show_notice()
        self.render_notifications()

    def _stop_reads_safely(self):
        try:
            self.stop_reads()
        except Exception as error:
            log_event(LOGGER, logging.WARNING, "desktop.alert.cleanup.failed",
                      component="alert_view", operation="stop_reads",
                      exception_type=type(error).__name__, outcome="unconfirmed")

    def hideEvent(self, event):
        self._stop_reads_safely()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_reads_safely()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._accept_reads = True
        if self._defer_load or self._load_status == "idle":
            self.refresh_async()
