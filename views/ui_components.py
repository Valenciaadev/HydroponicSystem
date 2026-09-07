"""Small reusable presentation components for HydroBox Desktop."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QFrame, QLabel, QMessageBox, QVBoxLayout


MODAL_WINDOW_FLAGS = (
    Qt.Dialog
    | Qt.WindowTitleHint
    | Qt.WindowSystemMenuHint
    | Qt.WindowCloseButtonHint
)


def configure_modal_window(dialog):
    """Keep a modal owned by its parent and expose only the useful close control."""
    if not isinstance(dialog, QDialog):
        raise TypeError("dialog debe ser un QDialog")
    dialog.setWindowFlags(MODAL_WINDOW_FLAGS)
    dialog.setWindowModality(Qt.WindowModal)
    return dialog


def exec_message_box(
    parent,
    title,
    message,
    *,
    icon=QMessageBox.Information,
    buttons=QMessageBox.Ok,
    default_button=QMessageBox.NoButton,
):
    """Run a themed message box without misleading help/minimize controls."""
    box = QMessageBox(parent)
    configure_modal_window(box)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(icon)
    box.setStandardButtons(buttons)
    if default_button != QMessageBox.NoButton:
        box.setDefaultButton(default_button)
    return box.exec_()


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
