from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class TitleBar(QWidget):
    """Reusable frameless-window title bar used by HydroBox dialogs."""

    def __init__(
        self,
        parent,
        *,
        height=40,
        allow_minimize=False,
        allow_maximize=False,
        contents_margins=(8, 0, 4, 0),
    ):
        super().__init__(parent)
        self.parent_window = parent
        self.drag_position = None
        self._native_drag = False

        self.setFixedHeight(height)
        self.setCursor(Qt.OpenHandCursor)
        # The host dialog owns the surface color. Keeping the title bar
        # transparent prevents a second, mismatched strip above themed dialogs.
        self.setStyleSheet("background-color: transparent; color: white;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*contents_margins)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignVCenter)

        title_label = QLabel("Sistema Hidropónico")
        title_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title_label.setStyleSheet("font-size: 14px; background: transparent;")
        layout.addWidget(title_label)

        if allow_minimize:
            minimize_button = self._create_window_button(
                "assets/icons/minimize-white.svg",
                QSize(24, 24),
                self.parent_window.showMinimized,
            )
            layout.addWidget(minimize_button)

        if allow_maximize:
            maximize_button = self._create_window_button(
                "assets/icons/maximize-white.svg",
                QSize(16, 16),
                self.toggle_maximize,
            )
            layout.addWidget(maximize_button)

        close_button = self._create_window_button(
            "assets/icons/close-white.svg",
            QSize(18, 18),
            self.parent_window.close,
        )
        layout.addWidget(close_button)

    def _create_window_button(self, icon_path, icon_size, callback):
        button = QPushButton("")
        # Window actions must never become a dialog's implicit Enter action.
        button.setAutoDefault(False)
        button.setObjectName("TitleBarWindowButton")
        button.setIcon(QIcon(icon_path))
        button.setIconSize(icon_size)
        button.setFixedSize(32, 32)
        button.setCursor(Qt.PointingHandCursor)
        button.setStyleSheet(
            "QPushButton#TitleBarWindowButton {"
            " min-width: 32px; max-width: 32px;"
            " min-height: 32px; max-height: 32px;"
            " padding: 0; margin: 0; background-color: transparent;"
            " color: white; border: none; border-radius: 0;"
            "}"
            "QPushButton#TitleBarWindowButton:hover { background-color: #34304A; }"
        )
        button.clicked.connect(callback)
        return button

    def toggle_maximize(self):
        if self.parent_window.isMaximized():
            self.parent_window.showNormal()
        else:
            self.parent_window.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_position = (
                event.globalPos() - self.parent_window.frameGeometry().topLeft()
            )
            self.setCursor(Qt.ClosedHandCursor)
            handle = self.parent_window.windowHandle()
            start_move = getattr(handle, 'startSystemMove', None)
            self._native_drag = bool(start_move()) if callable(start_move) else False
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.drag_position is not None:
            if not self._native_drag:
                self.parent_window.move(event.globalPos() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_position = None
            self._native_drag = False
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
