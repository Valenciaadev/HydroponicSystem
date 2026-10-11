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
from views.ui_components import EmptyStateCard, configure_modal_window

LOGGER = get_logger(__name__)


def format_range_value(value):
    """Present a sensor limit without leaking DB floating-point precision."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value or "0")
    return f"{number:.2f}".rstrip("0").rstrip(".")


class CropManagementView(QWidget):
    crop_changed = pyqtSignal(int)
    def __init__(self, parent_app, embed=None):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.current_expanded = None
        self.arrow_buttons = {}
        self.details_frames = {}
        self.dialog = None  # Referencia al diálogo de selección
        self._loaded_crops = None
        self._selection_pending = False
        self.init_ui()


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

        # Botón para seleccionar cultivo
        self.select_crop_frame = QFrame()
        self.select_crop_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 32px;
            }
        """)
        self.select_crop_frame.setFixedHeight(48)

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

        title_filter_layout.addWidget(self.select_crop_frame)
        frame_layout.addLayout(title_filter_layout)
        self.selection_notice = QLabel()
        self.selection_notice.setWordWrap(True)
        self.selection_notice.hide()
        frame_layout.addWidget(self.selection_notice)

        # --- Scroll Area para las hortalizas ---
        scroll_area = QScrollArea()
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
        self.load_crops()
        self.update_button_text()

    def show_crop_selection_dialog(self):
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

        self.load_crop_buttons()

        scroll_area.setWidget(self.scroll_content_dialog)
        body.addWidget(scroll_area)
        layout.addLayout(body)

        self.dialog.exec_()

    def load_crop_buttons(self):
        self.clear_layout(self.scroll_layout_dialog)
        crops = self._read_crops("selector")
        if crops is None:
            self.scroll_layout_dialog.addWidget(EmptyStateCard(
                "No se pudo cargar el catálogo",
                "Cierra y vuelve a abrir el selector para reintentar.",
            ))
            return
        if not crops:
            self.scroll_layout_dialog.addWidget(EmptyStateCard(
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
            btn.clicked.connect(lambda _, item_crop_id=crop['id']: self.handle_crop_selection(item_crop_id))
            self.scroll_layout_dialog.addWidget(btn)

        self.scroll_layout_dialog.addStretch()

    def handle_crop_selection(self, crop_id):
        if self._selection_pending:
            return
        self._selection_pending = True
        # Cerrar diálogo principal
        if self.dialog:
            self.dialog.close()

        # Do not present an unconfirmed selection as saved. QTimer defers the
        # synchronous write; moving persistence off-thread belongs to PERF-01.
        self.selection_notice.hide()
        self.select_crop_button.setText("Guardando…")
        self.select_crop_button.setEnabled(False)
        QTimer.singleShot(0, lambda: self.finalize_db_update(crop_id))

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

    def finalize_db_update(self, crop_id):
        try:
            try:
                success = update_crop_selection(crop_id)
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "desktop.crop.selection.failed",
                          component="crop_management_view", operation="selection",
                          exception_type=type(error).__name__, outcome="failed")
                success = False
            # Re-read instead of inventing rollback or success after an ambiguous
            # write failure. Never retry a mutation automatically.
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
        finally:
            self._selection_pending = False
            self.select_crop_button.setEnabled(True)
            self.update_button_text()


    def update_button_text(self):
        crops = self._loaded_crops
        if crops is None:
            self.select_crop_button.setText("Cultivos no disponibles")
            return
        selected = any(h['selected'] == 1 for h in crops)
        self.select_crop_button.setText("Cambiar de cultivo" if selected else "Selecciona tu cultivo")

    def load_crops(self):
        self.clear_layout(self.crops_layout)
        self.arrow_buttons.clear()
        self.details_frames.clear()
        self.current_expanded = None
        crops = self._loaded_crops = self._read_crops("catalog")
        if crops is None:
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
        try:
            return get_crops(strict=True)
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crop.catalog.failed",
                      component="crop_management_view", operation=operation,
                      exception_type=type(error).__name__, outcome="failed")
            return None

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
        header_name = f"CropHeader{int(crop_id)}"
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
        selection_badge.setStyleSheet("background: #60D4B8; color: #111018; border: none; border-radius: 10px; padding: 4px 10px; font-size: 13px; font-weight: bold;")
        inner_layout.addWidget(selection_badge)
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
            sensors_data = get_sensors_data(crop_id, strict=True) or []
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.crops.ranges.failed",
                      component="crop_management", operation="load_ranges",
                      exception_type=type(error).__name__, outcome="failed")
            sensors_data = []
            unavailable = QLabel("No se pudieron cargar los rangos. Vuelve a abrir la aplicación para reintentar.")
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
                f"{format_range_value(sensor.get('min', 0))}{unit_suffix} - "
                f"{format_range_value(sensor.get('max', 0))}{unit_suffix}"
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
