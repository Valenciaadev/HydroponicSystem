from uuid import uuid4

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.alert_service import AlertService
from views.ui_components import EmptyStateCard


SEVERITY_LABELS = {
    "info": "Información",
    "warning": "Advertencia",
    "critical": "Crítica",
}

STATUS_LABELS = {
    "open": "Abierta",
    "acknowledged": "Reconocida",
    "resolved": "Resuelta",
}


class AlertView(QWidget):
    """Durable in-app alert list; it never turns missing data into a modal."""

    def __init__(self, parent_app, embed=False, *, service=None):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        self.service = service or AlertService()
        self.repository = self.service.repository
        self.alerts = []

        root = QVBoxLayout(self)
        root.setContentsMargins(9, 9, 9, 9)

        page_card = QFrame()
        page_card.setObjectName("AlertPageCard")
        page_card.setProperty("uiCard", True)
        page_card.setStyleSheet(
            "QFrame#AlertPageCard {"
            "background-color: #28243C; border: none; border-radius: 15px;"
            "}"
        )
        page = QVBoxLayout(page_card)
        page.setContentsMargins(20, 40, 20, 20)
        page.setSpacing(18)
        root.addWidget(page_card)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        icon = QLabel()
        pixmap = QPixmap("assets/icons/info.svg")
        if not pixmap.isNull():
            icon.setPixmap(pixmap.scaledToHeight(28, Qt.SmoothTransformation))
        icon.setFixedSize(38, 32)
        icon.setAlignment(Qt.AlignCenter)
        title = QLabel("Alertas")
        title.setProperty("uiRole", "pageTitle")
        title_row.addWidget(icon)
        title_row.addWidget(title)
        title_row.addStretch()
        heading.addLayout(title_row)
        subtitle = QLabel(
            "Revisa incidentes operativos y reconoce los que ya fueron atendidos. "
            "Reconocer una alerta no la resuelve: se cerrará con evidencia de recuperación."
        )
        subtitle.setProperty("uiRole", "muted")
        subtitle.setWordWrap(True)
        heading.addWidget(subtitle)
        header.addLayout(heading, 1)
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setIcon(QIcon("assets/icons/history-white.svg"))
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button)
        page.addLayout(header)

        stats = QHBoxLayout()
        self.active_stat = self._stat_card("Activas")
        self.critical_stat = self._stat_card("Críticas activas")
        self.acknowledged_stat = self._stat_card("Reconocidas")
        stats.addWidget(self.active_stat)
        stats.addWidget(self.critical_stat)
        stats.addWidget(self.acknowledged_stat)
        page.addLayout(stats)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        page.addWidget(self.notice)

        self.content = QStackedWidget()
        self.empty_state = EmptyStateCard(
            "No hay alertas registradas",
            "HydroBox mostrará aquí incidentes sustentados por telemetría, "
            "health, comandos, dosificación o Automation.",
        )
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ("Severidad", "Resumen", "Sujeto", "Estado", "Última vez", "Eventos", "Acción")
        )
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setMinimumHeight(260)
        self.content.addWidget(self.empty_state)
        self.content.addWidget(self.table)
        page.addWidget(self.content, 1)

        self.refresh()

    @staticmethod
    def _stat_card(caption):
        card = QFrame()
        card.setProperty("uiCard", True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 13, 16, 13)
        label = QLabel(caption)
        label.setProperty("uiRole", "muted")
        value = QLabel("0")
        value.setStyleSheet(
            "font-size: 20px; font-weight: 700; color: #F5F3FA; background: transparent;"
        )
        layout.addWidget(label)
        layout.addWidget(value)
        card.value_label = value
        return card

    def _user_id(self):
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _show_notice(self, text=None, *, error=False):
        if not text:
            self.notice.hide()
            return
        self.notice.setProperty("notice", "error" if error else "info")
        self.notice.setText(str(text))
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.show()

    @staticmethod
    def _format_time(value):
        if value is None:
            return "—"
        if hasattr(value, "strftime"):
            return value.strftime("%d/%m/%Y %H:%M UTC")
        return str(value)

    def _update_stats(self):
        active = [item for item in self.alerts if item["status_key"] != "resolved"]
        self.active_stat.value_label.setText(str(len(active)))
        self.critical_stat.value_label.setText(
            str(sum(item["severity_key"] == "critical" for item in active))
        )
        self.acknowledged_stat.value_label.setText(
            str(sum(item["status_key"] == "acknowledged" for item in active))
        )

    def _acknowledge(self, alert):
        user_id = self._user_id()
        if user_id is None:
            self._show_notice(
                "No hay una identidad autenticada válida para reconocer la alerta.",
                error=True,
            )
            return
        try:
            self.service.acknowledge(
                alert["alert_uuid"],
                user_id,
                f"desktop-alert-ack-{uuid4()}",
            )
        except Exception as error:
            self._show_notice(f"No fue posible reconocer la alerta: {error}", error=True)
            return
        self.refresh()

    def _render_table(self):
        self.table.setRowCount(len(self.alerts))
        for row, alert in enumerate(self.alerts):
            subject = f"{alert['subject_type']} · {alert['subject_key']}"
            values = (
                SEVERITY_LABELS.get(alert["severity_key"], alert["severity_key"]),
                alert["summary"],
                subject,
                STATUS_LABELS.get(alert["status_key"], alert["status_key"]),
                self._format_time(alert.get("last_occurred_at")),
                str(alert.get("occurrence_count") or 0),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 3, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, column, item)

            button = QPushButton(
                "Reconocida" if alert["status_key"] == "acknowledged" else "Reconocer"
            )
            button.setProperty("variant", "primary")
            button.setEnabled(alert["status_key"] == "open" and self._user_id() is not None)
            button.clicked.connect(
                lambda _checked=False, current=alert: self._acknowledge(current)
            )
            self.table.setCellWidget(row, 6, button)
        self.table.resizeRowsToContents()

    def refresh(self):
        try:
            if not self.repository.is_schema_ready():
                raise RuntimeError(
                    "Core v6 no está instalado. Aplica la migration 006 antes de usar Alertas."
                )
            self.alerts = self.repository.list_alerts(limit=200)
        except Exception as error:
            self.alerts = []
            self._update_stats()
            self._show_notice(
                "Alertas no está disponible todavía. La aplicación continuará operativa. "
                f"Detalle: {error}",
                error=True,
            )
            self.empty_state.title_label.setText("Alertas no disponibles")
            self.empty_state.message_label.setText(
                "Actualiza Core de forma explícita y vuelve a intentarlo; HydroBox no migra tu DB automáticamente."
            )
            self.content.setCurrentWidget(self.empty_state)
            return

        self._show_notice()
        self._update_stats()
        if not self.alerts:
            self.empty_state.title_label.setText("No hay alertas registradas")
            self.empty_state.message_label.setText(
                "HydroBox mostrará aquí incidentes sustentados por evidencia operativa."
            )
            self.content.setCurrentWidget(self.empty_state)
            return
        self._render_table()
        self.content.setCurrentWidget(self.table)
