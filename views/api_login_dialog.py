"""Single API login form selected by Main when shared API settings are explicit."""
from PyQt5.QtCore import Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

from views.display import available_screen_size
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window


class APILoginDialog(QDialog):
    local_recovery_requested = pyqtSignal()

    def __init__(self, controller, parent=None, *, local_available=False):
        super().__init__(parent)
        configure_modal_window(self)
        self.setWindowTitle("Iniciar sesión — HydroBox")
        self.controller = controller
        self.principal = None
        self._accepted_login = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.setSpacing(14)
        layout.addWidget(TitleBar(self))
        title = QLabel("Inicia sesión en HydroBox")
        title.setAlignment(Qt.AlignCenter)
        title.setTextFormat(Qt.PlainText)
        layout.addWidget(title)
        self.endpoint = QLabel("API: " + controller.config.base_url
                               + "\nSitio: " + controller.config.site_key)
        self.endpoint.setTextFormat(Qt.PlainText)
        self.endpoint.setWordWrap(True)
        layout.addWidget(self.endpoint)
        form = QFormLayout()
        self.email = QLineEdit()
        self.email.setMaxLength(256)
        self.email.setPlaceholderText("Correo electrónico")
        self.email.setAccessibleName("Correo electrónico")
        self.password = QLineEdit()
        self.password.setMaxLength(4096)
        self.password.setPlaceholderText("Contraseña")
        self.password.setAccessibleName("Contraseña")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setAttribute(Qt.WA_InputMethodEnabled, False)
        form.addRow("&Correo", self.email)
        form.addRow("Contra&seña", self.password)
        layout.addLayout(form)
        self.feedback = QLabel(controller.message)
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.recover_button = QPushButton("Recuperar contraseña en Web")
        self.recover_button.setAutoDefault(False)
        self.recover_button.setProperty("variant", "outline")
        self.recover_button.setToolTip("Abre la recuperación segura de la misma cuenta en el navegador.")
        self.recover_button.clicked.connect(self._recover_password)
        layout.addWidget(self.recover_button, alignment=Qt.AlignRight)
        self.local_button = QPushButton("Recuperación local en esta Jetson")
        self.local_button.setAutoDefault(False)
        self.local_button.setProperty("variant", "outline")
        self.local_button.setVisible(local_available)
        self.local_button.clicked.connect(self._request_local)
        layout.addWidget(self.local_button, alignment=Qt.AlignRight)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.setProperty("variant", "outline")
        self.submit = QPushButton("Iniciar sesión")
        self.submit.setDefault(True)
        self.submit.setProperty("variant", "outline")
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.submit)
        layout.addLayout(buttons)
        self.cancel_button.clicked.connect(self.reject)
        self.submit.clicked.connect(self._submit)
        self.email.returnPressed.connect(self.submit.click)
        self.password.returnPressed.connect(self.submit.click)
        controller.changed.connect(self._render)
        controller.authenticated.connect(self._authenticated)
        self.destroyed.connect(controller.cancel)
        self._bound = True
        size = available_screen_size(parent)
        self.resize(min(560, size.width() - 40), min(440, size.height() - 40))
        self._render()

    def _submit(self):
        email, password = self.email.text(), self.password.text()
        self.password.clear()
        self.controller.submit(email, password)

    def _render(self):
        busy = self.controller.busy
        self.email.setEnabled(not busy)
        self.password.setEnabled(not busy)
        self.submit.setEnabled(not busy)
        self.recover_button.setEnabled(not busy)
        self.local_button.setEnabled(not busy)
        self.submit.setText("Conectando…" if busy else "Iniciar sesión")
        self.feedback.setText(self.controller.message)

    def _request_local(self):
        if (self._bound and not self._accepted_login and self.isVisible()
                and self.local_button.isVisible() and not self.controller.busy):
            self.password.clear()
            self.local_recovery_requested.emit()

    def _recover_password(self):
        if (not self._bound or self._accepted_login or not self.isVisible()
                or self.controller.busy):
            return
        self.password.clear()
        if not QDesktopServices.openUrl(QUrl(self.controller.config.password_recovery_url)):
            self.feedback.setText("No se pudo abrir el navegador. Abre HydroBox Web y elige recuperar contraseña.")

    def _authenticated(self, principal):
        if not self.isVisible():
            self.controller.cancel()
            return
        self.principal = principal
        self._accepted_login = True
        # Successful form disposal transfers the same session to the owner;
        # it must not log that user out simply because the dialog is deleted.
        self._detach()
        self.password.clear()
        self.accept()

    def reject(self):
        self.password.clear()
        if not self._accepted_login:
            self.controller.cancel()
        self._detach()
        super().reject()

    def _detach(self):
        """Finished forms must not receive/cancel a later account's login."""
        if self._bound:
            self.controller.changed.disconnect(self._render)
            self.controller.authenticated.disconnect(self._authenticated)
            self.destroyed.disconnect(self.controller.cancel)
            self._bound = False

    def hideEvent(self, event):
        self.password.clear()
        if not self._accepted_login:
            self.controller.cancel()
        self._detach()
        super().hideEvent(event)
