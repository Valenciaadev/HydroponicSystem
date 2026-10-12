"""Cancelable preparation dialog; SQL and QWidget construction remain separated."""
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from views.title_bar import TitleBar
from views.ui_components import configure_modal_window


class RuleCatalogDialog(QDialog):
    def __init__(self, view, query, context):
        super().__init__(view)
        self.view = view
        self.query = query  # Plain repository methods captured before scheduling.
        self.context = context
        self.catalogs = None
        self._started = False
        configure_modal_window(self)
        self.setWindowTitle("Preparar editor de reglas")
        self.setMinimumWidth(480)
        self.setMaximumWidth(620)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(TitleBar(self))
        body = QVBoxLayout()
        body.setContentsMargins(24, 16, 24, 24)
        body.setSpacing(14)
        title = QLabel("Preparando el editor")
        title.setProperty("uiRole", "sectionTitle")
        body.addWidget(title)
        self.status = QLabel()
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        body.addWidget(self.progress)
        buttons = QHBoxLayout()
        self.retry = QPushButton("Reintentar")
        self.retry.clicked.connect(self.request)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(self.retry)
        buttons.addWidget(cancel)
        body.addLayout(buttons)
        root.addLayout(body)
        self.set_loading()

    def set_loading(self):
        self.catalogs = None
        self.status.setText("Cargando catálogos. Puedes cancelar sin guardar cambios.")
        self.progress.show()
        self.retry.setEnabled(False)

    def set_failed(self):
        self.catalogs = None
        self.status.setText("No fue posible cargar los catálogos. Comprueba la conexión y vuelve a intentar.")
        self.progress.hide()
        self.retry.setEnabled(True)

    def request(self):
        self.set_loading()
        self.view.request_editor_catalogs(self, self.query, self.context)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._started:
            self._started = True
            self.request()

    def hideEvent(self, event):
        self._started = False
        self.view.cancel_editor_catalogs(self)
        super().hideEvent(event)
