"""Human-readable notifications over the existing durable incident service."""
from uuid import uuid4
import logging
from PyQt5 import sip
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
from services.alert_service import AlertService
from services.alert_review import AlertReviewRequest
from controllers.alert_tick_controller import AlertTickController
from controllers.control_controller import ControlController
from controllers.api_alert_controller import APIAlertController
from services.api_alerts import APIAlerts
from views.api_alert import APIAlertViewMixin
from views.presentation_text import local_time, notification_text
from views.ui_components import EmptyStateCard
from views.background import BackgroundCall
from config.logging_config import get_logger, log_event

LOGGER = get_logger(__name__)

STATUS_LABELS = {"open": "Pendiente de revisar", "acknowledged": "Ya revisada; el problema continúa", "resolved": "Problema resuelto"}
SEVERITY_LABELS = {"critical": "Atención urgente", "warning": "Requiere atención", "info": "Información"}

class AlertView(APIAlertViewMixin, QWidget):
    def __init__(self, parent_app, embed=False, *, service=None, defer_load=False,
                 api_source=None, api_controller=None):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        if (api_source is not None and (not isinstance(api_source, APIAlerts) or service is not None)
                or api_controller is not None and (api_source is None
                    or not isinstance(api_controller, APIAlertController)
                    or api_controller.session is not api_source.session)):
            raise ValueError('Avisos API requires the same shared session and no Core service.')
        self._api_source, self._api_controller = api_source, api_controller
        self._api_cursor, self._api_page = None, None
        self._api_previous = []
        self._api_epoch = 0
        self._api_owner = None
        self._api_write_context = None
        self._api_review_notice = ''
        self.service = None if api_source is not None else service or AlertService()
        self.repository = None if self.service is None else self.service.repository
        defer_load = defer_load or api_source is not None
        self.alerts = []
        self.action_buttons = {}
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._read_finished)
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.setInterval(15000)
        self._auto_refresh_timer.timeout.connect(self._poll_alerts)
        self._defer_load = defer_load
        self._load_status = "idle"
        self._read_generation = 0
        self._accept_reads = True
        self._load_again = False
        self._snapshot_user_id = None
        self._snapshot_session = None
        self._ack_pending = False
        self._ack_result = None
        self._review_context = None
        owner = getattr(parent_app, "alert_controller", None) if api_source is None else None
        self._review_controller = owner if isinstance(owner, AlertTickController) else None
        if self._review_controller is not None:
            self._review_controller.review_finished.connect(self._review_completed)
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
        self.count_label.setWordWrap(True)
        root.addWidget(self.count_label)
        self.filter_combo = QComboBox()
        filters = (("Pendientes de revisar", "open"), ("Revisados", "acknowledged"),
                   ("Resueltos", "resolved"), ("Todos", "all")) if api_source is not None else (
                   ("Problemas actuales", "active"), ("Pendientes de revisar", "open"), ("Resueltos", "resolved"), ("Todos", "all"))
        for label, value in filters:
            self.filter_combo.addItem(label, value)
        self.filter_combo.currentIndexChanged.connect(self._filter_changed)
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
        if api_source is not None:
            pagination = QHBoxLayout()
            self.previous_button, self.next_button = QPushButton('Anterior'), QPushButton('Siguiente')
            self.previous_button.setProperty('variant', 'outline')
            self.next_button.setProperty('variant', 'outline')
            self.previous_button.clicked.connect(lambda: self._api_move_page(False))
            self.next_button.clicked.connect(lambda: self._api_move_page(True))
            pagination.addStretch()
            pagination.addWidget(self.previous_button)
            pagination.addWidget(self.next_button)
            root.addLayout(pagination)
            if api_controller is not None:
                api_controller.changed.connect(self._api_controller_changed)
                api_controller.completed.connect(self._api_review_completed)
        if defer_load:
            self.render_notifications()  # No DB read until the panel is shown.
        else:
            self.refresh()

    def _filter_changed(self):
        if self._api_source is not None:
            self._api_filter_changed()
        else:
            self.render_notifications()

    def _user_id(self):
        if self._api_source is not None:
            return self._api_context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _session(self):
        if self._api_source is not None:
            return self._api_source.session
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
        if self._api_source is not None:
            return self._api_acknowledge(alert)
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
        attempted, confirmed, transferred = False, False, False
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
            if controller is not None:
                self._review_context = lease, generation, user_id, session
                self.refresh_button.setEnabled(False)
                request = AlertReviewRequest(alert["alert_uuid"], user_id, f"desktop-alert-ack-{uuid4()}")
                transferred = controller.submit_review(lease, request)
                if not transferred:
                    self._review_context = None
                    self._ack_pending = False
                    self.refresh_button.setEnabled(True)
                    self._show_notice("La revisión no se inició. Actualiza los avisos antes de continuar.", error=True)
                return  # Process owner, not this page, retains WRITE/join.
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
            self._review_context = None
            log_event(LOGGER, logging.ERROR, "desktop.alert.review.failed",
                      component="alert_view", operation="review_context",
                      exception_type=type(error).__name__, outcome="unconfirmed")
            if not sip.isdeleted(self) and self._accept_reads:
                self.refresh_button.setEnabled(True)
                self._show_notice("No se pudo preparar la revisión. Actualiza los avisos antes de continuar.", error=True)
            return
        finally:
            if controller is not None and not transferred:
                controller.finish_review(lease, confirmed=confirmed if attempted else True)
        if (generation != self._read_generation or not self._owns_review(user_id, session)
                or (controller is not None and controller.state.closing)):
            self._ack_pending = False
            return
        self._ack_result = confirmed, user_id, session, self._read_generation + 1
        # Re-read the durable status, never retry an ambiguous write or invent
        # resolution. Only standalone compatibility reaches this synchronous WRITE.
        if self._defer_load:
            self.refresh_async()
        else:
            self.refresh()

    def _review_completed(self, lease, result):
        context = self._review_context
        eligible = False
        try:
            eligible = (context is not None and context[0] is lease
                        and context[1] == self._read_generation
                        and self._owns_review(context[2], context[3])
                        and not self._review_controller.state.closing)
            self._apply_review_result(lease, result)
        except Exception as error:
            self._review_context = None
            self._ack_pending = False
            self._snapshot_user_id = self._snapshot_session = None
            self.alerts = []
            self._load_status = "error"
            log_event(LOGGER, logging.ERROR, "desktop.alert.review.delivery.failed",
                      component="alert_view", operation="delivery",
                      exception_type=type(error).__name__, outcome="unconfirmed")
            if not sip.isdeleted(self):
                try:
                    self.refresh_button.setEnabled(True)
                    # Cleanup of a stale delivery must not publish its ACK
                    # notice into another session or a reopened generation.
                    if (eligible
                            and self._read_generation in (context[1], context[1] + 1)
                            and self._owns_review(context[2], context[3])
                            and not self._review_controller.state.closing):
                        self._show_notice("Tu revisión se guardó, pero no se pudo actualizar el panel."
                                          if result.confirmed else "No se pudo confirmar tu revisión. Actualiza los avisos.", error=True)
                    self.render_notifications()
                except Exception as cleanup_error:
                    log_event(LOGGER, logging.ERROR, "desktop.alert.review.cleanup.failed",
                              component="alert_view", operation="delivery_cleanup",
                              exception_type=type(cleanup_error).__name__, outcome="unconfirmed")

    def _apply_review_result(self, lease, result):
        context = self._review_context
        if context is None or context[0] is not lease:
            return
        self._review_context = None
        _, generation, user_id, session = context
        if (generation != self._read_generation or not self._owns_review(user_id, session)
                or self._review_controller.state.closing):
            self._ack_pending = False
            self._snapshot_user_id = self._snapshot_session = None
            self.alerts = []
            self._load_status = "idle"
            self.refresh_button.setText("Actualizar")
            self.refresh_button.setEnabled(True)
            self.render_notifications()  # Explicit fresh read; no adoption by a new context.
            return
        self._ack_result = result.confirmed, user_id, session, self._read_generation + 1
        self.refresh_async()  # Confirm durable status, never replay the WRITE.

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
                "error": ("No se pudieron cargar las notificaciones", "Se reintentará automáticamente mientras este panel esté abierto."),
            }.get(self._load_status, ("Actualiza las notificaciones", "El panel consultará los avisos al abrirse."))
            self.cards_layout.addWidget(EmptyStateCard(title, detail))
            if self._api_source is not None:
                self._api_sync_actions()
            return
        active = sum(item["status_key"] != "resolved" for item in self.alerts)
        pending = sum(item["status_key"] == "open" for item in self.alerts)
        self.count_label.setText(f"{active} problemas actuales · {pending} pendientes de revisar")
        if self._api_source is not None:
            self.count_label.setText(f'Página {len(self._api_previous) + 1} · {len(self.alerts)} avisos consultados '
                                     f'· {pending} pendientes en esta página (hasta 100 por página)')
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
            title, detail = ((alert['summary'], alert['detail']) if self._api_source is not None
                             else notification_text(alert))
            heading = QLabel()
            heading.setTextFormat(Qt.PlainText)
            heading.setText(title)
            heading.setProperty("uiRole", "sectionTitle")
            heading.setWordWrap(True)
            body.addWidget(heading)
            message = QLabel()
            message.setTextFormat(Qt.PlainText)
            message.setText(detail)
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
        if self._api_source is not None:
            self._api_sync_actions()

    def _read_alerts(self):
        if not self.repository.is_schema_ready():
            raise RuntimeError("schema no disponible")
        return self.repository.list_alerts(limit=200)

    def _can_poll_alerts(self):
        return (self._accept_reads and self.isVisible() and not self._ack_pending
                and self._review_context is None)

    def _poll_alerts(self):
        if self._can_poll_alerts() and not self._reader.running:
            self.refresh_async(background=True)

    def refresh_async(self, *, background=False):
        if self._api_source is not None:
            if not self._accept_reads or not self.isVisible():
                return False
            try:
                owner = self._api_context()
            except Exception:
                owner = None
            if owner != self._api_owner:
                # A background poll under a new identity must not keep another
                # account's cards/cursors/notices while its request is pending.
                self._api_owner = owner
                self._api_cursor = self._api_page = None
                self._api_previous = []
                self._api_write_context = None
                self._api_review_notice = ''
                self.alerts = []
                self._snapshot_user_id = self._snapshot_session = None
                self._load_status = 'idle'
                self._show_notice()
                self.render_notifications()
                background = False
            if self._api_controller is not None and self._api_controller.busy:
                self._load_again = True
                return False
        if self._review_context is not None:
            return False
        self._read_generation += 1
        self._reader.cancel_delivery()
        self._load_again = True
        if not background:
            self.alerts = []
            self._snapshot_user_id = None
            self._show_notice()
        if not self._accept_reads:
            self._load_status = "idle"
            self.render_notifications()
            return False
        if not background:
            self._load_status = "loading"
            self.render_notifications()
            self.refresh_button.setText("Cargando…")
            self.refresh_button.setEnabled(False)
        if self._reader.running:
            return False
        return self._start_read(background=background)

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

    def _start_read(self, *, background=False):
        self._load_again = False
        generation = self._read_generation
        try:
            user_id = self._user_id()
            session = self._session()
            if self._api_source is not None:
                read = self._api_read_work(user_id)
            else:
                ready, query = self.repository.is_schema_ready, self.repository.list_alerts
                def read():
                    if not ready():
                        raise RuntimeError("Schema de avisos no disponible.")
                    return query(limit=200)
            def loaded(rows):
                if background and not self._can_poll_alerts():
                    return
                if not self._owns_result(generation, user_id, session):
                    self.alerts = []
                    self._snapshot_user_id = self._snapshot_session = None
                    self._show_notice()
                    self._load_status = "idle"
                    self.render_notifications()
                    return
                try:
                    same_owner = self._snapshot_user_id == user_id and self._snapshot_session is session
                    if background and same_owner and self._load_status == "ready" and rows == self.alerts:
                        return
                    notice = ((self.notice.text(), self.notice.property("notice"))
                              if background and same_owner and self._load_status == "ready"
                              and not self.notice.isHidden() else None)
                    scroll = self.scroll.verticalScrollBar().value()
                    self._snapshot_user_id = user_id
                    self._snapshot_session = session
                    self._loaded(rows)
                    if background:
                        self.scroll.widget().layout().activate()
                        self.scroll.verticalScrollBar().setValue(scroll)
                        if notice:
                            self._show_notice(notice[0], error=notice[1] == "error")
                except Exception as error:
                    self._failed(error)
            def failed(error):
                if background and not self._can_poll_alerts():
                    return
                if self._owns_result(generation, user_id, session):
                    self._failed(error)
                else:
                    self.alerts = []
                    self._snapshot_user_id = self._snapshot_session = None
                    self._show_notice()
                    self._load_status = "idle"
                    self.render_notifications()
            return self._reader.start(read, loaded, failed)
        except Exception as error:
            self._failed(error)
            self._read_finished()
            return False

    def _loaded(self, alerts):
        self._load_status = "ready"
        self.alerts = self._api_load_page(alerts) if self._api_source is not None else alerts
        self._show_notice(self._api_review_notice if self._api_source is not None else None)
        self.render_notifications()

    def _failed(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.alert.read.failed",
                  component="alert_view", operation="list_alerts",
                  exception_type=type(error).__name__, outcome="failed")
        self._load_status = "error"
        self._snapshot_user_id = None
        self.alerts = []
        self._show_notice((self._api_review_notice + ' No se pudo consultar la API; se reintentará la lectura automáticamente.').strip()
                          if self._api_source is not None else
                          "Las notificaciones no están disponibles. Comprueba la conexión y la versión de la base de datos.", error=True)
        self.render_notifications()

    def refresh(self):
        if self._api_source is not None:
            return self.refresh_async()
        if self._review_context is not None:
            return False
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
        if self._api_source is not None:
            return self._api_read_finished()
        if self._reader.running:
            return
        if self._review_context is not None:
            return  # A pre-WRITE READ must not clear WRITE/pending admission.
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
        if result is not None and self._owns_result(result[3], result[1], result[2]):
            if result[0] and self._load_status != "ready":
                self._show_notice("Tu revisión se guardó, pero no se pudo actualizar el panel.", error=True)
            elif not result[0]:
                self._show_notice("No se pudo confirmar tu revisión. Comprueba el estado actual antes de volver a intentarlo.", error=True)

    def stop_reads(self):
        self._auto_refresh_timer.stop()
        self._accept_reads = False
        self._read_generation += 1
        self._load_again = False
        self._reader.cancel_delivery()
        self._snapshot_user_id = None
        self.alerts = []
        self._load_status = "idle"
        self._show_notice()
        self.render_notifications()
        if self._api_source is not None:
            self._api_epoch += 1
            self._api_write_context = None
            self._api_review_notice = ''
            self._api_cursor = self._api_page = None
            self._api_owner = None
            self._api_previous = []
            if self._api_controller is not None:
                self._api_controller.discard_presentation()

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
        self._auto_refresh_timer.start()
