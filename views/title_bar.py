from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class TitleBar(QWidget):
    """Reusable frameless-window title bar used by HydroBox dialogs."""

    def __init__(
        self,
        parent,
        *,
        height=30,
        allow_minimize=False,
        allow_maximize=False,
        contents_margins=(5, 0, 5, 0),
    ):
        super().__init__(parent)
        self.parent_window = parent
        self.drag_position = None

        self.setFixedHeight(height)
        self.setStyleSheet("background-color: #1E1B2E; color: white;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*contents_margins)
        layout.setSpacing(5)

        title_label = QLabel("Sistema Hidropónico")
        title_label.setStyleSheet("font-size: 14px;")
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
            QSize(24, 24),
            self.parent_window.close,
        )
        layout.addWidget(close_button)

    def _create_window_button(self, icon_path, icon_size, callback):
        button = QPushButton("")
        button.setIcon(QIcon(icon_path))
        button.setIconSize(icon_size)
        button.setFixedSize(30, 30)
        button.setCursor(Qt.PointingHandCursor)
        button.setStyleSheet(
            "QPushButton { background-color: transparent; color: white; border: none; }"
            "QPushButton:hover { background-color: blue; }"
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
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.parent_window.move(event.globalPos() - self.drag_position)
            event.accept()
