"""Local accessibility preferences and safe session identity presentation."""

from PyQt5.QtCore import QSettings, QTimer
from PyQt5.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QLabel, QPushButton, QVBoxLayout

from views.title_bar import TitleBar
from views.theme import apply_application_theme, ui_preferences
from views.ui_components import configure_modal_window


class SettingsDialog(QDialog):
    def __init__(self, parent, session=None, *, account=None):
        super().__init__(parent)
        configure_modal_window(self)
        self.setWindowTitle("Configuración")
        self.setMinimumWidth(560)
        root = QVBoxLayout(self)
        root.addWidget(TitleBar(self))
        body = QVBoxLayout()
        body.setContentsMargins(20, 16, 20, 20)
        body.setSpacing(16)
        title = QLabel("Configuración")
        title.setProperty("uiRole", "pageTitle")
        body.addWidget(title)
        form = QFormLayout()
        form.setSpacing(14)
        self.font_size = QComboBox()
        for caption, value in (("Compacta", 90), ("Normal", 100), ("Grande", 110), ("Muy grande", 120)):
            self.font_size.addItem(caption, value)
        preferences = ui_preferences()
        self.font_size.setCurrentIndex(max(0, self.font_size.findData(preferences["font_percent"])))
        form.addRow("Tamaño de texto", self.font_size)
        self.contrast = QCheckBox("Mayor contraste en textos y bordes")
        self.contrast.setChecked(preferences["contrast"])
        form.addRow("Colores", self.contrast)
        body.addLayout(form)
        user = session if isinstance(session, dict) else {}
        account = account or {}
        identity = QLabel("Mi cuenta\n" + str(user.get("name") or "Sesión de desarrollo") + "\n" +
                          {"administrator": "Administrador", "operator": "Trabajador"}.get(user.get("role_key"), "Sin usuario autenticado"))
        identity.setWordWrap(True)
        body.addWidget(identity)
        self.account_status = QLabel()
        self.account_status.setWordWrap(True)
        body.addWidget(self.account_status)
        self.set_account(account)
        hint = QLabel("Estos ajustes se guardan en este equipo. El tamaño de las ventanas sigue la escala de tu sistema.")
        hint.setWordWrap(True)
        hint.setProperty("uiRole", "muted")
        body.addWidget(hint)
        save = QPushButton("Guardar y cerrar")
        self.save_button = save
        save.setProperty("variant", "primary")
        save.clicked.connect(self.save_preferences)
        body.addWidget(save)
        root.addLayout(body)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._apply_preferences)

    def save_preferences(self):
        if not self.save_button.isEnabled():
            return
        self.save_button.setEnabled(False)
        self.save_button.setText("Aplicando cambios…")
        # Let Qt paint the busy state before propagating font/palette changes.
        self._save_timer.start(50)

    def set_account(self, account):
        if account.get("unavailable"):
            self.account_status.setText("No se pudieron consultar los datos de tu cuenta. Comprueba la conexión.")
            return
        fields = []
        if account.get("email"):
            fields.append("Correo: " + str(account["email"]))
        if account.get("phone"):
            fields.append("Teléfono: " + str(account["phone"]))
        self.account_status.setText("\n".join(fields))

    def _apply_preferences(self):
        settings = QSettings("HydroBox", "DesktopAccessibility")
        settings.setValue("font_percent", self.font_size.currentData())
        settings.setValue("contrast", self.contrast.isChecked())
        settings.sync()
        apply_application_theme(QApplication.instance())
        self.accept()
