"""Local accessibility preferences and safe session identity presentation."""

from PyQt5.QtCore import QSettings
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
        if account.get("email"):
            body.addWidget(QLabel("Correo: " + str(account["email"])))
        if account.get("phone"):
            body.addWidget(QLabel("Teléfono: " + str(account["phone"])))
        if account.get("unavailable"):
            body.addWidget(QLabel("No se pudieron consultar los datos de tu cuenta. Comprueba la conexión."))
        hint = QLabel("Estos ajustes se guardan en este equipo. El tamaño de las ventanas sigue la escala de tu sistema.")
        hint.setWordWrap(True)
        hint.setProperty("uiRole", "muted")
        body.addWidget(hint)
        save = QPushButton("Guardar y cerrar")
        save.setProperty("variant", "primary")
        save.clicked.connect(self.save_preferences)
        body.addWidget(save)
        root.addLayout(body)

    def save_preferences(self):
        settings = QSettings("HydroBox", "DesktopAccessibility")
        settings.setValue("font_percent", self.font_size.currentData())
        settings.setValue("contrast", self.contrast.isChecked())
        settings.sync()
        apply_application_theme(QApplication.instance())
        self.accept()
