"""Reusable, non-modal operational status widgets."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from services.operational_status import StatusPresentation


def refresh_dynamic_style(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class OperationalStatusBanner(QFrame):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("OperationalStatusBanner")
        self.setProperty("operationalState", "unknown")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(14)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setProperty("uiRole", "sectionTitle")
        self.detail_label = QLabel("Sin evidencia disponible.")
        self.detail_label.setProperty("uiRole", "muted")
        self.detail_label.setWordWrap(True)
        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.detail_label)

        self.state_label = QLabel("Desconocido")
        self.state_label.setObjectName("OperationalStatusBadge")
        self.state_label.setProperty("operationalState", "unknown")
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setMinimumWidth(150)

        layout.addLayout(title_layout, 1)
        layout.addWidget(self.state_label, 0, Qt.AlignVCenter)

    def set_status(self, status):
        if not isinstance(status, StatusPresentation):
            raise TypeError("status debe ser StatusPresentation.")
        if getattr(self, "_last_status", None) == status:
            return
        self._last_status = status
        self.setProperty("operationalState", status.key)
        self.state_label.setProperty("operationalState", status.key)
        self.state_label.setText(status.label)
        self.state_label.setToolTip(status.detail)
        self.detail_label.setText(status.detail)
        refresh_dynamic_style(self)
        refresh_dynamic_style(self.state_label)


class OperationalStatusLabel(QLabel):
    def __init__(self, prefix="", parent=None):
        super().__init__(parent)
        self.prefix = prefix
        self.setProperty("operationalTone", "muted")
        self.setWordWrap(True)

    def set_status(self, status):
        if not isinstance(status, StatusPresentation):
            raise TypeError("status debe ser StatusPresentation.")
        if getattr(self, "_last_status", None) == status:
            return
        self._last_status = status
        self.setProperty("operationalTone", status.tone)
        self.setText(f"{self.prefix}{status.label}")
        self.setToolTip(status.detail)
        refresh_dynamic_style(self)
