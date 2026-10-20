"""Read-only execution evidence with async, page-owned delivery."""
from PyQt5.QtWidgets import (
    QDialog, QHeaderView, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from views.presentation_text import local_time, execution_action, execution_result
from views.title_bar import TitleBar
from views.ui_components import EmptyStateCard, configure_modal_window


class RuleExecutionHistoryDialog(QDialog):
    def __init__(self, view, query, context, rule=None, *, api_mode=False):
        super().__init__(view)
        self.view, self.query, self.context = view, query, context
        self.api_mode = api_mode
        self.rows = None
        self.read_status = "idle"
        self._started = False
        configure_modal_window(self)
        self.setWindowTitle("Historial de automatización" if api_mode and rule else
                            f"Historial · {rule['name']}" if rule else "Historial de automatizaciones")
        self.resize(960, 520)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        root.addWidget(TitleBar(self))
        body = QVBoxLayout()
        body.setContentsMargins(24, 8, 24, 22)
        body.setSpacing(14)
        title = QLabel((f"Historial · Regla {rule['rule_uuid']}" if api_mode else
                        f"Historial de {rule['name']}") if rule else "Historial de automatizaciones")
        title.setWordWrap(True)
        title.setProperty("uiRole", "pageTitle")
        body.addWidget(title)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        body.addWidget(self.notice)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        body.addWidget(self.progress)
        content = QWidget()
        self.content = QVBoxLayout(content)
        self.content.setContentsMargins(0, 0, 0, 0)
        body.addWidget(content, 1)
        buttons = QHBoxLayout()
        self.refresh = QPushButton("Actualizar")
        self.refresh.clicked.connect(self.request)
        buttons.addWidget(self.refresh)
        buttons.addStretch()
        close = QPushButton("Cerrar")
        close.setProperty("variant", "primary")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        body.addLayout(buttons)
        root.addLayout(body)
        self.set_loading()

    def _clear(self):
        self.rows = None
        while self.content.count():
            widget = self.content.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def set_loading(self):
        self._clear()
        self.read_status = "loading"
        self.notice.setText("Cargando historial de ejecuciones…")
        self.progress.show()
        self.refresh.setEnabled(False)
        self.refresh.setText("Cargando…")

    def set_failed(self):
        self._clear()
        self.read_status = "error"
        self.progress.hide()
        self.notice.setText("No fue posible cargar el historial. " + (
            "Se volverá a consultar automáticamente." if self.api_mode else
            "Comprueba la conexión y vuelve a intentar."))
        self.refresh.setText("Actualizar")
        self.refresh.setEnabled(True)
        self.content.addWidget(EmptyStateCard("Historial no disponible", (
            "Se volverá a consultar automáticamente; no se ha confirmado una lista vacía." if self.api_mode else
            "Actualiza para consultar las ejecuciones; no se ha confirmado una lista vacía.")))

    def set_rows(self, rows):
        if self.api_mode and self.read_status == "ready" and isinstance(rows, (list, tuple)) and list(rows) == self.rows:
            self.refresh.setEnabled(True)  # No table rebuild/scroll jump on an unchanged poll.
            return
        self._clear()
        if not isinstance(rows, (list, tuple)):
            raise ValueError("Invalid history snapshot")
        if rows:
            table = QTableWidget(len(rows), 4, self)
            try:
                table.setHorizontalHeaderLabels(("Programada", "Regla (UUID)", "Acción registrada", "Resultado")
                                               if self.api_mode else ("Programada", "Regla", "Acción", "Resultado"))
                table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
                table.setEditTriggers(QTableWidget.NoEditTriggers)
                for index, execution in enumerate(rows):
                    values = (local_time(execution["scheduled_for"]),
                              execution["rule_uuid" if self.api_mode else "rule_name"],
                              execution_action(execution), execution_result(execution))
                    for column, value in enumerate(values):
                        item = QTableWidgetItem(str(value))
                        item.setToolTip("Orden enviada no significa ejecución confirmada." if column == 3 and execution["status_key"] == "dispatched" else str(value))
                        table.setItem(index, column, item)
                table.verticalHeader().hide()
                table.resizeRowsToContents()
            except Exception:
                table.deleteLater()
                raise
            self.content.addWidget(table)
        else:
            self.content.addWidget(EmptyStateCard("Aún no hay ejecuciones", "El historial aparecerá cuando una automatización llegue a su horario."))
        self.rows = list(rows)
        self.read_status = "ready"
        self.progress.hide()
        self.notice.setText(("Hasta las 200 ejecuciones más recientes de esta consulta. Actualización automática. "
                             if self.api_mode else "") + "Orden enviada no significa ejecución confirmada.")
        self.refresh.setEnabled(True)
        self.refresh.setText("Actualizar")

    def request(self, _checked=False, *, background=False):
        if not background or self.read_status != "ready":
            self.set_loading()
        else:
            self.refresh.setEnabled(False)
        self.view.request_execution_history(self, self.query, self.context)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._started:
            self._started = True
            self.request()

    def hideEvent(self, event):
        self._started = False
        self.view.cancel_execution_history(self)
        self._clear()
        self.read_status = "idle"
        super().hideEvent(event)
