"""Small reusable presentation components for HydroBox Desktop."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QLabel, QVBoxLayout


class EmptyStateCard(QFrame):
    """Visible card used when a section is healthy but has no records yet."""

    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setProperty("uiCard", True)
        self.setObjectName("EmptyStateCard")
        self.setMinimumHeight(180)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(8)
        layout.addStretch()

        icon = QLabel("⌁")
        icon.setObjectName("EmptyStateIcon")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(
            "font-size: 34px; color: #60D4B8; background: transparent;"
        )
        layout.addWidget(icon)

        self.title_label = QLabel(title)
        self.title_label.setProperty("uiRole", "sectionTitle")
        self.title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title_label)

        self.message_label = QLabel(message)
        self.message_label.setProperty("uiRole", "muted")
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setWordWrap(True)
        layout.addWidget(self.message_label)
        layout.addStretch()
