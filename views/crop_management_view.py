import logging

from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QPixmap

from models.database import get_crops, update_crop_selection, get_sensors_data
from config.logging_config import get_logger, log_event
from views.display import sharp_pixmap
from views.title_bar import TitleBar
from views.background import BackgroundCall
from views.crop_writes import CropWriteLifecycle
from views.ui_components import EmptyStateCard, configure_modal_window

LOGGER = get_logger(__name__)


def format_range_value(value):
    """Present a sensor limit without leaking DB floating-point precision."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value or "0")
    return f"{number:.2f}".rstrip("0").rstrip(".")


class CropManagementView(CropWriteLifecycle, QWidget):
    crop_changed = pyqtSignal(int)
    api_crop_changed = pyqtSignal(str)
    def __init__(self, parent_app, embed=None, *, defer_load=False, api_source=None, api_selection_controller=None):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self._api_source, self._api_selection = api_source, api_selection_controller
        self._api_write_context = None
        if api_selection_controller is not None and (api_source is None or api_selection_controller.session is not api_source.session):
            raise ValueError("La selección y las lecturas deben compartir la misma sesión API.")
        defer_load = defer_load or api_source is not None
        self.current_expanded = None
        self.arrow_buttons = {}
        self.details_frames = {}
        self.dialog = None  # Referencia al diálogo de selección
        self._loaded_crops = None
        self._selection_pending = False
        self._defer_load = defer_load
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._catalog_finished)
        self._accept_reads = True
        self._catalog_again = False
        self._catalog_status = "idle"
        self._range_snapshots = None
        self._selection_refresh = None
        self._queued_selection_owner = None
        self._selection_epoch = 0
        self._selection_callback = None
        self._selection_timer = QTimer(self)
        self._selection_timer.setSingleShot(True)
        self._selection_timer.timeout.connect(self._deliver_queued_selection)
        self._init_crop_writes()
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.setInterval(15000)
        self._auto_refresh_timer.timeout.connect(self._poll_crops)
        self.init_ui()
        if self._api_selection is not None:
            self._api_selection.changed.connect(self._api_selection_changed)
            self._api_selection.completed.connect(self._api_selection_completed)
            # Qt disconnects these bound methods when this view is destroyed;
            # the process-owned controller continues any accepted write.
            self._api_selection_changed()


    def init_ui(self):
        self.setStyleSheet("""
            QLabel#Title {
                font-size: 32px;
                font-weight: bold;
                color: white;
                margin-top: 20px;
                margin-bottom: 20px;
                font-family: 'Candara';
            }
            QLabel#Subtitle {
                font-size: 22px;
                font-weight: bold;
                color: white;
                margin-top: 10px;
                font-family: 'Candara';
            }
            QPushButton {
                padding: 5px 10px;
                border-radius: 10px;
                background-color: #4A90E2;
                color: white;
            }
            QPushButton:hover {
                background-color: #357ABD;
            }
            QComboBox {
                padding: 5px 10px;
                border: 2px solid #60D4B8;
                border-radius: 10px;
                background-color: #1E1E2E;
                color: white;
                min-width: 150px;
            }
            QPushButton:checked {
                background-color: #546A7B;
                border-left: 5px solid #D4F5F5;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # --- Frame principal ---
        main_frame = QFrame()
        main_frame.setStyleSheet("background-color: #27243A; border-radius: 10px;")
        main_frame.setContentsMargins(20, 10, 20, 20)

        frame_layout = QVBoxLayout(main_frame)

        # --- Título y botón de selección ---
        title_filter_layout = QHBoxLayout()

        # Icono
        icon_label = QLabel()
        icon_pixmap = QPixmap("assets/icons/crop.svg")
        if not icon_pixmap.isNull():
            icon_label.setPixmap(sharp_pixmap("assets/icons/crop.svg", 28, self))
        icon_label.setContentsMargins(10, 0, 0, 0)
        icon_label.setAlignment(Qt.AlignCenter)

        title_label = QLabel("Gestión de Hortalizas")
        title_label.setObjectName("Title")
        title_filter_layout.addWidget(icon_label)
        title_filter_layout.addWidget(title_label)
        title_filter_layout.addStretch()
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setProperty("variant", "outline")
        self.refresh_button.setStyleSheet(
            "QPushButton { font-weight: bold; font-size: 16px; padding: 10px 20px; }"
        )
        self.refresh_button.clicked.connect(self.load_crops_async)

        # Botón para seleccionar cultivo
        self.select_crop_frame = QFrame()
        self.select_crop_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 32px;
            }
        """)
        # The themed button needs at least 56 px with its vertical padding.
        # A fixed 48 px parent clipped its lower edge at normal font size.
        self.select_crop_frame.setMinimumHeight(48)
        self.select_crop_frame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        self.select_crop_button = QPushButton("Selecciona tu cultivo")
        self.select_crop_button.setCursor(Qt.PointingHandCursor)
        self.select_crop_button.setStyleSheet("""
            QPushButton {
                background-color: #1F2232;
                color: white;
                font-weight: bold;
                font-size: 16px;
                border: none;
                padding: 10px 20px;
                border-radius: 30px;
            }
            QPushButton:hover {
                background-color: #2B2E3F;
            }
        """)
        self.select_crop_button.clicked.connect(self.show_crop_selection_dialog)

        select_crop_layout = QHBoxLayout(self.select_crop_frame)
        select_crop_layout.setContentsMargins(2, 2, 2, 2)
        select_crop_layout.addWidget(self.select_crop_button)

        # Keep the two actions centered against each other, not against the
        # taller title row. Let both grow with theme/font metrics, without
        # restoring the fixed height that clipped the crop button.
        self.header_actions = QWidget()
        self.header_actions.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        actions_layout = QHBoxLayout(self.header_actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)
        actions_layout.addWidget(self.refresh_button, 0, Qt.AlignVCenter)
        actions_layout.addWidget(self.select_crop_frame, 0, Qt.AlignVCenter)
        title_filter_layout.addWidget(self.header_actions, 0, Qt.AlignTop)
        frame_layout.addLayout(title_filter_layout)
        self.selection_notice = QLabel()
        self.selection_notice.setWordWrap(True)
        self.selection_notice.hide()
        frame_layout.addWidget(self.selection_notice)

        # --- Scroll Area para las hortalizas ---
        scroll_area = QScrollArea()
        self.list_scroll = scroll_area
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
            }
            QScrollBar:vertical {
                width: 12px;
                background: #252535;
            }
            QScrollBar::handle:vertical {
                background: #4a4a5a;
                min-height: 20px;
                border-radius: 6px;
            }
        """)

        self.scroll_content = QWidget()
        self.scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.crops_layout = QVBoxLayout(self.scroll_content)
        self.crops_layout.setContentsMargins(10, 10, 10, 10)
        self.crops_layout.setSpacing(15)

        scroll_area.setWidget(self.scroll_content)
        frame_layout.addWidget(scroll_area)

        layout.addWidget(main_frame)

        # Cargar datos
        if self._defer_load:
            self.load_crops_async()
        else:
            self.load_crops()
        self.update_button_text()

    def show_crop_selection_dialog(self):
        if self._api_source is not None and (self._api_selection is None or self._api_selection.busy):
            return
        if self._selection_writer.running:
            return
        self.dialog = QDialog(self)  # Guardar referencia
        configure_modal_window(self.dialog)
        self.dialog.setWindowTitle("Seleccionar cultivo")
        self.dialog.setMinimumSize(400, 500)
        self.dialog.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
            }
        """)

        layout = QVBoxLayout(self.dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(TitleBar(self.dialog))

        body = QVBoxLayout()
        body.setContentsMargins(15, 14, 15, 15)
        body.setSpacing(10)

        title_label = QLabel("Selecciona tu cultivo")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            color: #60D4B8;
            margin-bottom: 20px;
        """)
        body.addWidget(title_label)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("border: none; background: transparent;")

        self.scroll_content_dialog = QWidget()
        self.scroll_layout_dialog = QVBoxLayout(self.scroll_content_dialog)
        self.scroll_layout_dialog.setContentsMargins(5, 5, 5, 5)
        self.scroll_layout_dialog.setSpacing(10)

        if self._defer_load:
            self.load_crop_buttons_async()
        else:
            self.load_crop_buttons()

        scroll_area.setWidget(self.scroll_content_dialog)
        body.addWidget(scroll_area)
        layout.addLayout(body)

        self.dialog.exec_()

    def load_crop_buttons(self):
        if self._api_source is not None:
            return self.load_crop_buttons_async()
        self.clear_layout(self.scroll_layout_dialog)
        crops = self._read_crops("selector")
        self._render_crop_buttons(crops, self.scroll_layout_dialog)

    def load_crop_buttons_async(self):
        dialog = self.dialog
        target_layout = self.scroll_layout_dialog
        self.clear_layout(target_layout)
        target_layout.addWidget(EmptyStateCard("Cargando cultivos", "Espera mientras se consulta el catálogo."))
        reader = dialog._crop_reader = BackgroundCall(dialog)
        dialog.finished.connect(lambda _: reader.cancel_delivery())
        query = get_crops
        user_id = None
        def loaded(crops):
            if self.dialog is not dialog or not self._read_owner_matches(user_id):
                return
            try:
                self.clear_layout(target_layout)
                self._render_crop_buttons(crops, target_layout)
            except Exception as error:
                failed(error)
        def failed(error):
            log_event(LOGGER, logging.ERROR, "desktop.crop.selector.failed",
                      component="crop_management_view", operation="selector",
                      exception_type=type(error).__name__, outcome="failed")
            if self.dialog is dialog and self._read_owner_matches(user_id):
                self.clear_layout(target_layout)
                self._render_crop_buttons(None, target_layout)
        try:
            user_id = self._current_user_id()
            if self._api_source is not None:
                source = self._api_source
                # Do not capture a QWidget in worker code.
                project = CropManagementView._api_crop_rows
                operation = lambda: project(source.crops(expected_generation=user_id[0]))
            else:
                operation = lambda: query(strict=True)
            reader.start(operation, loaded, failed)
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crop.selector.failed",
                      component="crop_management_view", operation="selector",
                      exception_type=type(error).__name__, outcome="failed")
            self.clear_layout(target_layout)
            self._render_crop_buttons(None, target_layout)

    def _render_crop_buttons(self, crops, target_layout):
        if crops is None:
            target_layout.addWidget(EmptyStateCard(
                "No se pudo cargar el catálogo",
                "Cierra y vuelve a abrir el selector para reintentar.",
            ))
            return
        if not crops:
            target_layout.addWidget(EmptyStateCard(
                "No hay cultivos disponibles", "El catálogo no contiene cultivos.",
            ))
            return

        for crop in crops:
            btn = QPushButton(crop['name'])
            btn.setCheckable(True)
            btn.setChecked(crop['selected'] == 1)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #27243A;
                    color: white;
                    font-size: 16px;
                    padding: 15px;
                    border-radius: 10px;
                    text-align: center;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #3A3750;
                }
                QPushButton:checked {
                    background-color: #546A7B;
                    border-left: 5px solid #D4F5F5;
                }
            """)
            key = crop["key"] if self._api_source is not None else crop["id"]
            btn.clicked.connect(lambda _, item_crop_id=key: self.handle_crop_selection(item_crop_id))
            target_layout.addWidget(btn)

        target_layout.addStretch()

    def handle_crop_selection(self, crop_id):
        if self._api_source is not None:
            return self._select_api_crop(crop_id)
        if self._selection_pending or self._selection_writer.running or (self._defer_load and not self._accept_reads):
            return
        if self._defer_load:
            try:
                epoch = self._selection_epoch
                user_id = self._current_user_id()
                if not self._accept_reads or epoch != self._selection_epoch:
                    return
                self._queued_selection_owner = (user_id, epoch)
            except Exception as error:
                self._catalog_unavailable(error)
                return
        else:
            self._queued_selection_owner = (None, self._selection_epoch)
        self._selection_pending = True
        self._reader.cancel_delivery()
        self._catalog_again = False
        # Cerrar diálogo principal
        if self.dialog:
            self.dialog.close()

        # The owned timer validates the current page before accepting a write.
        self.selection_notice.hide()
        self.select_crop_button.setText("Guardando…")
        self.select_crop_button.setEnabled(False)
        request = self._queued_selection_owner
        self._queue_crop_selection(lambda: self._finalize_queued_selection(crop_id, request))

    def _queue_crop_selection(self, callback):
        self._selection_callback = callback
        self._selection_timer.start(0)  # QObject-owned timer dies with the view.

    def _deliver_queued_selection(self):
        callback, self._selection_callback = self._selection_callback, None
        if callback is not None:
            callback()

    def _finalize_queued_selection(self, crop_id, request):
        if request is not self._queued_selection_owner:
            return  # An old callback cannot execute or release a newer intent.
        self._queued_selection_owner = None  # Consume before entering persistence.
        if self._defer_load:
            self._start_crop_write(crop_id, request, update_crop_selection)
        else:
            self.finalize_db_update(crop_id, _context=request)

    def update_ui_for_selection(self, crop_id):
        # Actualizar estilo de todas las tarjetas
        for index in range(self.crops_layout.count()):
            item = self.crops_layout.itemAt(index)
            if item.widget() and hasattr(item.widget(), 'crop_id'):
                frame = item.widget().header_frame
                if frame:
                    selected = (item.widget().crop_id == crop_id)
                    frame.setProperty("selected", "true" if selected else "false")
                    frame.style().unpolish(frame)
                    frame.style().polish(frame)
                    item.widget().selection_badge.setVisible(selected)

        # Actualizar texto del botón principal
        self.select_crop_button.setText("Cambiar de cultivo")
        self.update()

    def finalize_db_update(self, crop_id, *, _context=None):
        """Compatibility entrypoint; API mode never reaches Core persistence."""
        if self._api_source is not None:
            return self._select_api_crop(crop_id)
        if self._selection_writer.running:
            return
        epoch = self._selection_epoch
        try:
            user_id = self._current_user_id() if self._defer_load else None
            context = _context or self._queued_selection_owner
            if self._defer_load and (
                not self._accept_reads or
                (context is not None and (user_id, self._selection_epoch) != context) or
                epoch != self._selection_epoch
            ):
                return  # A queued mutation belongs to this session and page lifetime.
            try:
                success = update_crop_selection(crop_id)
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "desktop.crop.selection.failed",
                          component="crop_management_view", operation="selection",
                          exception_type=type(error).__name__, outcome="failed")
                success = False
            # Re-read instead of inventing rollback or success after an ambiguous
            # write failure. Never retry a mutation automatically.
            if self._defer_load:
                if not self._read_owner_matches(user_id) or epoch != self._selection_epoch:
                    return  # A completed write is not rollback; discard stale presentation.
                self._selection_refresh = (crop_id, success, user_id, epoch)
                self.load_crops_async()
                return
            self.load_crops()
            if success:
                self.selection_notice.setText(
                    "El cambio se guardó, pero no se pudo actualizar la vista."
                    if self._loaded_crops is None else ""
                )
                self.selection_notice.setVisible(self._loaded_crops is None)
                self.crop_changed.emit(crop_id)
            else:
                self.selection_notice.setText(
                    "No se pudo confirmar el cambio de cultivo. "
                    "Revisa la selección actual antes de volver a intentarlo."
                )
                self.selection_notice.show()
        except Exception as error:
            self._catalog_unavailable(error)
        finally:
            if epoch == self._selection_epoch:
                self._queued_selection_owner = None
                if self._selection_refresh is None:
                    self._selection_pending = False
                    self.select_crop_button.setEnabled(True)
                    self.update_button_text()


    def update_button_text(self):
        if self._selection_pending or self._selection_writer.running:
            self.select_crop_button.setText("Guardando…")
            return
        if self._catalog_status == "loading":
            self.select_crop_button.setText("Cargando…")
            return
        crops = self._loaded_crops
        if crops is None:
            self.select_crop_button.setText("Cultivos no disponibles")
            return
        selected = any(h['selected'] == 1 for h in crops)
        self.select_crop_button.setText("Cambiar de cultivo" if selected else "Selecciona tu cultivo")

    def load_crops(self):
        if self._api_source is not None:
            return self.load_crops_async()
        if self._selection_writer.running:
            return self.load_crops_async()
        self._reader.cancel_delivery()
        self._catalog_again = False
        self._range_snapshots = None  # Compatibility path retains synchronous reads.
        self._catalog_status = "ready"
        self.clear_layout(self.crops_layout)
        self.arrow_buttons.clear()
        self.details_frames.clear()
        self.current_expanded = None
        crops = self._loaded_crops = self._read_crops("catalog")
        if crops is None:
            self._catalog_status = "error"
            self.crops_layout.addWidget(EmptyStateCard(
                "No se pudo cargar el catálogo",
                "Vuelve a abrir la aplicación para reintentar.",
            ))
            return
        if not crops:
            self.crops_layout.addWidget(EmptyStateCard(
                "No hay cultivos disponibles", "El catálogo no contiene cultivos.",
            ))
            return
        for crop in crops:
            self.add_crop_card(crop['id'], crop['name'], crop['selected'])

    def _read_crops(self, operation):
        if self._api_source is not None:
            raise RuntimeError("La ruta API no utiliza catálogos Core.")
        try:
            return get_crops(strict=True)
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crop.catalog.failed",
                      component="crop_management_view", operation=operation,
                      exception_type=type(error).__name__, outcome="failed")
            return None

    def _current_user_id(self):
        if self._api_source is not None:
            return self._api_source.context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _read_owner_matches(self, user_id):
        try:
            return self._accept_reads and user_id == self._current_user_id()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crop.identity.failed",
                      component="crop_management_view", operation="delivery",
                      exception_type=type(error).__name__, outcome="failed")
            return False

    def _clear_catalog(self):
        self.clear_layout(self.crops_layout)
        self.arrow_buttons.clear()
        self.details_frames.clear()
        self.current_expanded = None

    def _can_poll_crops(self):
        return (self._accept_reads and self.isVisible() and not self._selection_pending
                and not self._selection_writer.running
                and (self._api_selection is None or not self._api_selection.busy)
                and (self.dialog is None or not self.dialog.isVisible()))

    def _poll_crops(self):
        if self._can_poll_crops() and not self._reader.running:
            self.load_crops_async(background=True)

    def load_crops_async(self, *, background=False):
        if self._api_source is not None:
            return self._load_api_crops(background=background)
        if not self._accept_reads:
            self._catalog_again = True
            return False
        if self._selection_writer.running:
            self._catalog_again = True
            self.refresh_button.setEnabled(False)
            self.select_crop_button.setEnabled(False)
            self.update_button_text()
            return False
        if not background:
            self._catalog_status = "loading"
            self._loaded_crops = None
            self._clear_catalog()
            self.crops_layout.addWidget(EmptyStateCard("Cargando cultivos", "Espera mientras se consultan el catálogo y los rangos."))
            self.refresh_button.setEnabled(False)
            self.select_crop_button.setEnabled(False)
            self.update_button_text()
        if self._reader.running:
            self._catalog_again = True
            self._reader.cancel_delivery()
            return False
        try:
            user_id = self._current_user_id()
            query, range_query = get_crops, get_sensors_data
            self._catalog_again = False
            def snapshot():
                crops = query(strict=True)
                ranges = {}
                for crop in crops:
                    try:
                        ranges[crop["id"]] = range_query(crop["id"], strict=True) or []
                    except Exception as error:
                        log_event(LOGGER, logging.ERROR, "desktop.crops.ranges.failed",
                                  component="crop_management", operation="load_ranges",
                                  exception_type=type(error).__name__, outcome="failed")
                        ranges[crop["id"]] = None
                return crops, ranges
            def failed(error):
                if background and not self._can_poll_crops():
                    return
                if self._read_owner_matches(user_id):
                    self._catalog_unavailable(error)
                else:
                    self._clear_catalog()
                    self._loaded_crops = self._range_snapshots = None
                    self._catalog_status = "idle"
            return self._reader.start(snapshot, lambda value: self._catalog_loaded(value, user_id, background=background), failed)
        except Exception as error:
            self._catalog_unavailable(error)
            self._catalog_finished()
            return False

    def _catalog_loaded(self, snapshot, user_id, *, background=False):
        try:
            if background and not self._can_poll_crops():
                return
            if not self._read_owner_matches(user_id):
                self._clear_catalog()
                self._loaded_crops = self._range_snapshots = None
                self._catalog_status = "idle"
                return
            crops, ranges = snapshot
            if background and self._catalog_status == "ready" and (crops, ranges) == (self._loaded_crops, self._range_snapshots):
                return
            expanded = self.current_expanded
            scroll = self.list_scroll.verticalScrollBar().value()
            self._clear_catalog()
            self._loaded_crops, self._range_snapshots = crops, ranges
            self._catalog_status = "ready"
            if not crops:
                self.crops_layout.addWidget(EmptyStateCard("No hay cultivos disponibles", "El catálogo no contiene cultivos."))
            for crop in crops:
                self.add_crop_card(crop["key"] if self._api_source is not None else crop["id"], crop["name"], crop["selected"])
            if background:
                if expanded in self.details_frames:
                    self.toggle_details(expanded)
                self.list_scroll.widget().layout().activate()
                self.list_scroll.verticalScrollBar().setValue(scroll)
        except Exception as error:
            self._catalog_unavailable(error)

    def _catalog_unavailable(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.crop.catalog.failed",
                  component="crop_management_view", operation="catalog",
                  exception_type=type(error).__name__, outcome="failed")
        self._loaded_crops = self._range_snapshots = None
        self._catalog_status = "error"
        self._clear_catalog()
        self.crops_layout.addWidget(EmptyStateCard("No se pudo cargar el catálogo", "Se reintentará automáticamente mientras esta vista esté abierta."))

    def _catalog_finished(self):
        if self._api_source is not None:
            if self._reader.running:
                return
            if self._catalog_again and self._accept_reads and not (self._api_selection and self._api_selection.busy):
                self._catalog_again = False
                self.load_crops_async()
                return
            self._api_selection_changed()
            return
        if self._reader.running or self._selection_writer.running:
            return
        if self._selection_pending and self._selection_refresh is None:
            return  # A discarded old read cannot release a queued write's guard.
        if self._catalog_again and self._accept_reads:
            self._catalog_again = False
            self.load_crops_async()
            return
        pending, self._selection_refresh = self._selection_refresh, None
        self._selection_pending = False
        self.refresh_button.setEnabled(True)
        self.select_crop_button.setEnabled(True)
        self.update_button_text()
        if pending is not None:
            crop_id, success, user_id, epoch = pending
            if not self._read_owner_matches(user_id) or epoch != self._selection_epoch:
                return  # The write is not rolled back; this view no longer owns presentation.
            if success:
                self.selection_notice.setText("El cambio se guardó, pero no se pudo actualizar la vista." if self._loaded_crops is None else "")
                self.selection_notice.setVisible(self._loaded_crops is None)
                self.crop_changed.emit(crop_id)
            else:
                self.selection_notice.setText("No se pudo confirmar el cambio de cultivo. Revisa la selección actual antes de volver a intentarlo.")
                self.selection_notice.show()

    def stop_reads(self):
        """Detach even a page never shown; do not abort accepted writes."""
        self._api_write_context = None
        self._auto_refresh_timer.stop()
        self._selection_timer.stop()
        self._selection_callback = None
        self._selection_epoch += 1
        self._queued_selection_owner = None
        self._selection_refresh = None
        self._selection_pending = False
        self.selection_notice.hide()
        self._accept_reads = False
        self._catalog_again = False
        self._reader.cancel_delivery()
        self._selection_writer.cancel_delivery()  # Not an abort/rollback of accepted persistence.
        if self.dialog is not None:
            reader = getattr(self.dialog, "_crop_reader", None)
            if reader is not None:
                reader.cancel_delivery()
            self.dialog.close()
        self._loaded_crops = self._range_snapshots = None
        self._catalog_status = "idle"
        self._clear_catalog()

    def hideEvent(self, event):
        self.stop_reads()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._accept_reads = True
        if self._defer_load and self._catalog_status == "idle":
            self.load_crops_async()
        self._auto_refresh_timer.start()

    def add_crop_card(self, crop_id, name, selected, details_height=250):
        crop_icons = {
            "Lechuga": "assets/img/lettuce.png",
            "Espinaca": "assets/img/spinach.png",
            "Acelga": "assets/img/chard.png",
            "Rúcula": "assets/img/arugula.png",
            "Albahaca": "assets/img/basil.png",
            "Mostaza": "assets/img/mustard.png"
        }

        # --- Frame de tarjeta ---
        card_frame = QFrame()
        card_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 35px;
            }
        """)
        card_frame.setFixedHeight(74)
        card_layout = QVBoxLayout(card_frame)
        card_layout.setContentsMargins(2, 2, 2, 2)
        card_frame.crop_id = crop_id  # Guardar referencia

        # --- Interior de la tarjeta ---
        inner_frame = QFrame()
        header_name = f"CropHeader{crop_id}" if self._api_source is not None else f"CropHeader{int(crop_id)}"
        inner_frame.setObjectName(header_name)
        inner_frame.setStyleSheet(f"""
            QFrame#{header_name} {{
                background-color: #1f2232;
                border-radius: 35px;
            }}
            QFrame#{header_name}[selected="true"] {{
                background-color: #546A7B;
                border: 2px solid #60D4B8;
            }}
        """)
        inner_frame.setProperty("selected", "true" if selected else "false")
        inner_frame.setFixedHeight(70)

        inner_layout = QHBoxLayout(inner_frame)
        inner_layout.setContentsMargins(20, 10, 20, 10)

        # Icono
        icon_label = QLabel()
        icon_path = crop_icons.get(name, "assets/img/logo.png")
        icon_pixmap = QPixmap(icon_path)
        if not icon_pixmap.isNull():
            icon_label.setPixmap(icon_pixmap.scaledToHeight(32, Qt.SmoothTransformation))
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet("background: transparent;")

        name_label = QLabel(name)
        name_label.setTextFormat(Qt.PlainText)
        name_label.setStyleSheet("""
            QLabel {
                background: transparent;
                color: white;
                font-weight: bold;
                font-size: 16px;
            }
        """)

        arrow_button = QPushButton()
        arrow_button.setIcon(QIcon("assets/icons/arrow-down.svg"))
        arrow_button.setIconSize(QSize(16, 16))
        arrow_button.setFixedSize(30, 30)
        arrow_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                padding: 0;
                min-height: 30px;
                max-height: 30px;
            }
            QPushButton:hover {
                background-color: #444;
                border-radius: 15px;
            }
        """)

        inner_layout.addWidget(icon_label)
        inner_layout.addWidget(name_label)
        inner_layout.addStretch()
        selection_badge = QLabel("✓ Cultivo actual")
        selection_badge.setAlignment(Qt.AlignCenter)
        selection_badge.setStyleSheet("background: transparent; color: #60D4B8; border: 1px solid #60D4B8; border-radius: 8px; padding: 3px 10px; font-size: 13px; font-weight: bold;")
        selection_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        inner_layout.addWidget(selection_badge, alignment=Qt.AlignVCenter)
        selection_badge.setVisible(bool(selected))
        inner_layout.addWidget(arrow_button, alignment=Qt.AlignVCenter)
        card_layout.addWidget(inner_frame)
        card_frame.header_frame = inner_frame
        card_frame.selection_badge = selection_badge

        # --- Frame de detalles ---
        details_frame = QFrame()
        details_frame.setStyleSheet("background: transparent; border: none;")
        details_frame.setContentsMargins(10, 0, 10, 0)
        details_frame.setVisible(False)
        details_frame.setFixedHeight(250)

        details_layout = QVBoxLayout(details_frame)
        details_layout.setSpacing(15)

        try:
            if self._api_source is not None and self._range_snapshots is None:
                raise RuntimeError("Rangos API pendientes de consulta.")
            sensors_data = (get_sensors_data(crop_id, strict=True) or []) if self._range_snapshots is None else self._range_snapshots[crop_id]
            if sensors_data is None:
                raise RuntimeError("Rangos no disponibles.")
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crops.ranges.failed",
                      component="crop_management", operation="load_ranges",
                      exception_type=type(error).__name__, outcome="failed")
            sensors_data = []
            unavailable = QLabel("No se pudieron cargar los rangos. Se reintentará automáticamente mientras esta vista esté abierta.")
            unavailable.setWordWrap(True)
            unavailable.setAlignment(Qt.AlignCenter)
            details_layout.addWidget(unavailable)

        # Contenedor para sensores
        sensors_container = QWidget()
        sensors_layout = QHBoxLayout(sensors_container)
        sensors_layout.setContentsMargins(0, 0, 0, 0)
        sensors_layout.setSpacing(12)

        for sensor in sensors_data:
            sensor_card = QFrame()
            sensor_card.setStyleSheet("""
                QFrame {
                    background-color: #29253D;
                    border: 1px solid #403A59;
                    border-radius: 15px;
                    padding: 0;
                    min-width: 160px;
                }
                QLabel {
                    color: white;
                    background: transparent;
                    border: none;
                }
                QLabel#sensor_name {
                    font-weight: bold;
                    font-size: 18px;
                }
                QLabel#range_label {
                    font-size: 16px;
                }
                QLabel#range_values {
                    font-size: 16px;
                }
            """)
            sensor_card.setFixedHeight(210)

            card_layout = QVBoxLayout(sensor_card)
            card_layout.setContentsMargins(12, 12, 12, 12)
            card_layout.setSpacing(8)
            card_layout.addStretch(1)

            name_label = QLabel(sensor.get('name', 'Sensor'))
            name_label.setTextFormat(Qt.PlainText)
            name_label.setWordWrap(True)
            name_label.setObjectName("sensor_name")
            name_label.setAlignment(Qt.AlignCenter)
            card_layout.addWidget(name_label)

            range_label = QLabel("Rango óptimo")
            range_label.setObjectName("range_label")
            range_label.setAlignment(Qt.AlignCenter)
            card_layout.addWidget(range_label)

            unit = sensor.get("unit", "")
            unit_suffix = f" {unit}" if unit else ""

            values_label = QLabel(
                "Sin rango configurado" if sensor.get('min') is None or sensor.get('max') is None else
                f"{format_range_value(sensor['min'])}{unit_suffix} - "
                f"{format_range_value(sensor['max'])}{unit_suffix}"
            )
            values_label.setObjectName("range_values")
            values_label.setAlignment(Qt.AlignCenter)
            card_layout.addWidget(values_label)

            card_layout.addStretch(1)
            sensors_layout.addWidget(sensor_card)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(sensors_container)
        scroll_area.setStyleSheet("border: none; background: transparent;")
        scroll_area.setMinimumHeight(240)

        details_layout.addWidget(scroll_area)
        details_layout.addStretch()

        self.crops_layout.addWidget(card_frame)
        self.crops_layout.addWidget(details_frame)

        # Guardar referencias
        self.arrow_buttons[crop_id] = arrow_button
        self.details_frames[crop_id] = details_frame

        arrow_button.clicked.connect(lambda _, item_crop_id=crop_id: self.toggle_details(item_crop_id))

    @staticmethod
    def _api_crop_rows(snapshot):
        return [{"key": card.crop.crop_key, "name": card.crop.name, "selected": card.selected}
                for card in snapshot.cards]

    def _load_api_crops(self, *, background=False):
        if not self._accept_reads:
            return False
        if self._api_selection is not None and self._api_selection.busy:
            self._catalog_again = True
            return False
        if self._reader.running:
            if not background:
                self._catalog_again = True
                self._reader.cancel_delivery()
            return False
        self._catalog_again = False
        try:
            source, context = self._api_source, self._current_user_id()
            if not background:
                self._catalog_status = "loading"
                self.refresh_button.setEnabled(False)
                self.select_crop_button.setEnabled(False)
                self.update_button_text()
            def loaded(snapshot):
                try:
                    ranges = {card.crop.crop_key: [
                        {"key": item.sensor.sensor_key, "name": item.sensor.name, "unit": item.sensor.unit_symbol,
                         "min": item.minimum, "max": item.maximum} for item in card.ranges] for card in snapshot.cards}
                    self._catalog_loaded((self._api_crop_rows(snapshot), ranges), context, background=background)
                except Exception as error:
                    failed(error)
            def failed(error):
                if self._read_owner_matches(context):
                    self._catalog_unavailable(error)
                else:
                    self._clear_catalog()
                    self._loaded_crops = self._range_snapshots = None
                    self._catalog_status = "idle"
            return self._reader.start(lambda: source.crops(expected_generation=context[0]), loaded, failed)
        except Exception as error:
            self._catalog_unavailable(error)
            self._catalog_finished()
            return False

    def _select_api_crop(self, crop_key):
        controller = self._api_selection
        if not self._accept_reads or controller is None or controller.busy:
            return False
        try:
            context = self._current_user_id()
            # The selector may have newer catalog data than the main cards.
            # The API controller validates the canonical key; the server owns
            # current activation/permissions. Never reinterpret a numeric ID.
            if not isinstance(crop_key, str):
                return False
            self._api_write_context = context
            self._reader.cancel_delivery()
            if self.dialog is not None:
                self.dialog.close()
            return controller.submit(crop_key)
        except Exception as error:
            self._catalog_unavailable(error)
            return False

    def _api_selection_changed(self):
        if self._api_source is None:
            return
        busy = self._api_selection is not None and self._api_selection.busy
        principal = self._api_source.session.principal
        permitted = principal is not None and principal.role_key == "administrator" and "cycle:write" in principal.scopes
        self._selection_pending = busy
        self.refresh_button.setEnabled(not busy and not self._reader.running)
        self.select_crop_button.setEnabled(not busy and permitted and self._catalog_status == "ready" and self._api_selection is not None)
        self.update_button_text()
        if (not busy and self._api_write_context is None and self._catalog_again
                and self._accept_reads and not self._reader.running):
            self._catalog_again = False
            self.load_crops_async()

    def _api_selection_completed(self, result):
        context, self._api_write_context = self._api_write_context, None
        if context is None or not self._read_owner_matches(context):
            return
        self.selection_notice.setText(self._api_selection.message)
        self.selection_notice.show()
        self.load_crops_async()
        if result.reconciled and result.current_cycle is not None and self._read_owner_matches(context):
            self.api_crop_changed.emit(result.current_cycle.crop_key)

    def toggle_details(self, crop_id):
        for item_crop_id, frame in self.details_frames.items():
            button = self.arrow_buttons[item_crop_id]
            if item_crop_id == crop_id:
                if frame.isVisible():
                    frame.hide()
                    button.setIcon(QIcon("assets/icons/arrow-down.svg"))
                    self.current_expanded = None
                else:
                    frame.show()
                    button.setIcon(QIcon("assets/icons/arrow-up.svg"))
                    self.current_expanded = item_crop_id
            else:
                frame.hide()
                button.setIcon(QIcon("assets/icons/arrow-down.svg"))

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().hide()
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())
