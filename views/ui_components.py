"""Small reusable presentation components for HydroBox Desktop."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from views.title_bar import TitleBar


MODAL_WINDOW_FLAGS = (
    Qt.FramelessWindowHint
    | Qt.Dialog
)

MODAL_SURFACE_STYLE = (
    "QDialog { background-color: #171522; border: 1px solid white; border-radius: 0; }"
)


def configure_modal_window(dialog):
    """Apply the common square, borderless HydroBox modal surface."""
    if not isinstance(dialog, QDialog):
        raise TypeError("dialog debe ser un QDialog")
    dialog.setWindowFlags(MODAL_WINDOW_FLAGS)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setStyleSheet(MODAL_SURFACE_STYLE)
    return dialog


def exec_message_box(
    parent,
    title,
    message,
    *,
    icon=QMessageBox.Information,
    buttons=QMessageBox.Ok,
    default_button=QMessageBox.NoButton,
    dialog_observer=None,
):
    """Run an icon-free HydroBox alert with explicit, centered actions."""
    box = HydroBoxMessageDialog(
        parent,
        title,
        message,
        icon=icon,
        buttons=buttons,
        default_button=default_button,
    )
    try:
        if dialog_observer is not None:
            dialog_observer(box)
        owner = box.parentWidget()
        result = box.exec_()
        if owner is not None and owner.isVisible():
            owner.setWindowState(owner.windowState() & ~Qt.WindowMinimized)
            owner.raise_()
            owner.activateWindow()
        return result
    finally:
        if dialog_observer is not None:
            dialog_observer(None)


class HydroBoxMessageDialog(QDialog):
    """Consistent alert that avoids native help buttons and ambiguous icons."""

    BUTTONS = (
        (QMessageBox.Ok, "Aceptar", "primary"),
        (QMessageBox.Yes, "Sí", "primary"),
        (QMessageBox.No, "No", "outline"),
        (QMessageBox.Cancel, "Cancelar", "outline"),
    )

    TONE_COLORS = {
        QMessageBox.Critical: "#FB7185",
        QMessageBox.Warning: "#FBBF24",
        QMessageBox.Question: "#60A5FA",
        QMessageBox.Information: "#60D4B8",
        QMessageBox.NoIcon: "#60D4B8",
    }

    def __init__(
        self,
        parent,
        title,
        message,
        *,
        icon=QMessageBox.Information,
        buttons=QMessageBox.Ok,
        default_button=QMessageBox.NoButton,
    ):
        # Qt window modality must target the top-level login/dialog, not its
        # embedded form. Otherwise dismissing a nested alert can hide the owner.
        super().__init__(parent.window() if parent is not None else None)
        self.setObjectName("HydroBoxMessageDialog")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(
            Qt.WindowModal if parent is not None else Qt.ApplicationModal
        )
        self.setMinimumWidth(420)
        self.setMaximumWidth(560)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(TitleBar(self))

        content = QVBoxLayout()
        content.setContentsMargins(28, 24, 28, 24)
        content.setSpacing(16)

        self.title_label = QLabel(str(title))
        self.title_label.setObjectName("AlertTitle")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet(
            "font-size: 20px; font-weight: 700; background: transparent; "
            f"color: {self.TONE_COLORS.get(icon, '#60D4B8')};"
        )
        content.addWidget(self.title_label)

        self.message_label = QLabel(str(message))
        self.message_label.setObjectName("AlertMessage")
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setWordWrap(True)
        self.message_label.setMinimumWidth(340)
        self.message_label.setMaximumWidth(480)
        self.message_label.setStyleSheet(
            "font-size: 14px; color: #F5F3FA; background: transparent;"
        )
        content.addWidget(self.message_label)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addStretch()
        self.action_buttons = {}
        for code, label, variant in self.BUTTONS:
            if not buttons & code:
                continue
            button = QPushButton(label)
            button.setProperty("variant", variant)
            if variant == "primary":
                button.setObjectName("HydroBoxAlertPrimaryButton")
                button.setStyleSheet(
                    "QPushButton#HydroBoxAlertPrimaryButton {"
                    " color: white; background-color: #237A6B;"
                    " border: 2px solid #30EACE; border-radius: 8px;"
                    " font-weight: 700;"
                    "}"
                    "QPushButton#HydroBoxAlertPrimaryButton:hover {"
                    " background-color: #2B927F;"
                    "}"
                    "QPushButton#HydroBoxAlertPrimaryButton:pressed {"
                    " background-color: #1B6256;"
                    "}"
                )
            button.setMinimumWidth(112)
            button.clicked.connect(
                lambda _checked=False, result=code: self.done(int(result))
            )
            actions.addWidget(button)
            self.action_buttons[code] = button
        actions.addStretch()
        content.addLayout(actions)
        root.addLayout(content)

        default = self.action_buttons.get(default_button)
        if default is not None:
            default.setDefault(True)
            default.setFocus()

        self.adjustSize()
        screen = QApplication.primaryScreen()
        available_height = screen.availableGeometry().height() if screen else 720
        self.resize(
            max(440, self.sizeHint().width()),
            min(max(240, self.sizeHint().height()), available_height - 48),
        )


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
