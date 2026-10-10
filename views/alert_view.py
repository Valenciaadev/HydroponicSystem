"""Human-readable notifications over the existing durable incident service."""
from uuid import uuid4
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
from services.alert_service import AlertService
from views.presentation_text import local_time, notification_text
from views.ui_components import EmptyStateCard
from views.background import BackgroundCall

STATUS_LABELS = {"open": "Pendiente de revisar", "acknowledged": "Ya revisada; el problema continúa", "resolved": "Problema resuelto"}
SEVERITY_LABELS = {"critical": "Atención urgente", "warning": "Requiere atención", "info": "Información"}

class AlertView(QWidget):
    def __init__(self, parent_app, embed=False, *, service=None):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        self.service = service or AlertService()
        self.repository = self.service.repository
        self.alerts = []
        self.action_buttons = {}
        self._reader = BackgroundCall(self)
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
        self.refresh()

    def _user_id(self):
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _show_notice(self, text=None, *, error=False):
        self.notice.setVisible(bool(text))
        if text:
            self.notice.setProperty("notice", "error" if error else "info")
            self.notice.setText(text)
            self.notice.style().unpolish(self.notice)
            self.notice.style().polish(self.notice)

    def _acknowledge(self, alert):
        user_id = self._user_id()
        if user_id is None:
            self._show_notice("Inicia sesión para registrar que revisaste esta notificación.", error=True)
            return
        try:
            self.service.acknowledge(alert["alert_uuid"], user_id, f"desktop-alert-ack-{uuid4()}")
        except Exception:
            self._show_notice("No se pudo guardar tu revisión. Comprueba la conexión y vuelve a intentarlo.", error=True)
            return
        self.refresh()

    def render_notifications(self):
        while self.cards_layout.count():
            widget = self.cards_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.action_buttons = {}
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
            button.setEnabled(alert["status_key"] == "open" and self._user_id() is not None)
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
        if self._reader.running:
            return
        self.refresh_button.setText("Cargando…")
        self.refresh_button.setEnabled(False)
        self._reader.start(self._read_alerts, self._loaded, self._failed)

    def _loaded(self, alerts):
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        self.alerts = alerts
        self._show_notice()
        self.render_notifications()

    def _failed(self, error):
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        self.alerts = []
        self._show_notice("Las notificaciones no están disponibles. Comprueba la conexión y la versión de la base de datos.", error=True)
        self.render_notifications()

    def refresh(self):
        try:
            self._loaded(self._read_alerts())
        except Exception as error:
            self._failed(error)
