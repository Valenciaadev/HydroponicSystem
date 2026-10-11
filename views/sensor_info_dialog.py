import logging

from PyQt5.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from models.database import get_sensor_info
from config.logging_config import get_logger, log_event
from views.title_bar import TitleBar
from views.background import BackgroundCall
from views.display import (
    available_screen_size,
    responsive_form_columns,
    responsive_form_dialog_size,
)

LOGGER = get_logger(__name__)


class SensorInfoDialog(QDialog):
    """
    Display logical DB v2 sensor metadata.

    Physical connection information belongs to the Edge/Jetson
    layer and is intentionally not presented as sensor metadata.
    """

    def __init__(
        self,
        parent_app,
        sensor_key=None,
        *, defer_load=False,
    ):
        super().__init__(parent_app)
        self.setObjectName("SensorInfoDialog")

        self.sensor_key = sensor_key
        self.parent_app = parent_app

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(Qt.WindowModal)

        screen_size = available_screen_size(self)
        self.form_columns = responsive_form_columns(5, screen_size)
        dialog_size = responsive_form_dialog_size(
            5,
            self.form_columns,
            screen_size,
        )
        self.setFixedSize(dialog_size)

        layout = QVBoxLayout()

        layout.setContentsMargins(
            0,
            0,
            0,
            10,
        )

        self.setStyleSheet(
            "QDialog#SensorInfoDialog { background-color: #1E1B2E; }"
        )

        self.title_bar = TitleBar(self)
        layout.addWidget(
            self.title_bar
        )

        title_label = QLabel(
            "Características del sensor"
        )

        title_label.setAlignment(
            Qt.AlignCenter
        )

        title_label.setFont(
            QFont(
                "Candara",
                14,
            )
        )

        title_label.setStyleSheet(
            "color: #60D4B8; "
            "font-weight: bold;"
        )

        layout.addWidget(
            title_label
        )

        self.form_layout = QGridLayout()
        self.form_layout.setContentsMargins(28, 12, 28, 16)
        self.form_layout.setSpacing(14)

        self.name_input = (
            self.create_labeled_input(
                "Nombre del sensor"
            )
        )

        self.key_input = (
            self.create_labeled_input(
                "Clave lógica"
            )
        )

        self.unit_input = (
            self.create_labeled_input(
                "Unidad"
            )
        )

        self.description_input = (
            self.create_labeled_input(
                "Descripción"
            )
        )

        self.status_input = (
            self.create_labeled_input(
                "Estado"
            )
        )

        fields = (
            self.name_input,
            self.key_input,
            self.unit_input,
            self.description_input,
            self.status_input,
        )
        for index, widget in enumerate(fields):
            self.form_layout.addWidget(
                widget,
                index // self.form_columns,
                index % self.form_columns,
            )

        form_widget = QWidget()
        form_widget.setLayout(
            self.form_layout
        )
        form_widget.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )
        layout.addWidget(form_widget)

        back_button = QPushButton(
            "Volver"
        )

        back_button.setIcon(
            QIcon(
                "assets/icons/cancel-white.svg"
            )
        )

        back_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: white;
                border: 2px solid #444;
                border-radius: 30px;
                padding: 6px 20px;
                font-size: 14px;
                font-weight: bold;
                font-family: Candara;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)

        back_button.clicked.connect(
            self.reject
        )

        back_button.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch(1)
        button_layout.setSpacing(10)

        button_layout.addWidget(
            back_button
        )

        button_layout.addSpacerItem(
            QSpacerItem(
                15,
                20,
                QSizePolicy.Fixed,
                QSizePolicy.Minimum,
            )
        )

        layout.addSpacerItem(
            QSpacerItem(
                20,
                20,
                QSizePolicy.Minimum,
                QSizePolicy.Fixed,
            )
        )

        layout.addLayout(
            button_layout
        )

        self.setLayout(
            layout
        )

        if self.sensor_key is not None:
            if defer_load:
                self.name_input.input_field.setPlaceholderText("Cargando…")
                self._reader = BackgroundCall(self)
                query = get_sensor_info
                key = self.sensor_key
                self._reader.start(lambda: query(key, strict=True), self._apply_sensor_data,
                                   self._sensor_unavailable)
            else:
                self.load_sensor_data()

    def create_labeled_input(
        self,
        label_text,
    ):
        container = QWidget()
        container.setFixedHeight(76)

        container_layout = QVBoxLayout(
            container
        )

        container_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        container_layout.setSpacing(
            8
        )

        label = QLabel(
            label_text
        )

        label.setFont(
            QFont(
                "Candara",
                12,
            )
        )

        label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 15px;
                font-weight: bold;
                margin-left: 12px;
                margin-bottom: 2px;
            }
        """)
        label.setFixedHeight(20)

        container_layout.addWidget(
            label
        )

        input_field = QLineEdit()

        input_field.setFont(
            QFont(
                "Candara",
                10,
            )
        )

        input_field.setReadOnly(
            True
        )

        input_field.setStyleSheet("""
            QLineEdit {
                min-height: 0px;
                max-height: 48px;
                font: bold;
                color: #AAAAAA;
                background-color: #1E1B2E;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }
        """)

        input_field.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )
        # Leave enough painted height for both rounded borders on Windows.
        input_field.setFixedHeight(48)

        container_layout.addWidget(
            input_field
        )

        container.input_field = (
            input_field
        )
        container.label = label

        return container

    def load_sensor_data(self):
        try:
            sensor = get_sensor_info(
                self.sensor_key, strict=True
            )
        except Exception as error:
            self._sensor_unavailable(error)
            return

        self._apply_sensor_data(sensor)

    def _apply_sensor_data(self, sensor):
        if sensor is None:
            self._sensor_unavailable()
            return
        try:
            self._clear_sensor_fields()
            self._set_sensor_fields(sensor)
        except Exception as error:
            self._sensor_unavailable(error)

    def _clear_sensor_fields(self):
        for container in (self.name_input, self.key_input, self.unit_input,
                          self.description_input, self.status_input):
            container.input_field.clear()
            container.input_field.setPlaceholderText("")

    def _sensor_unavailable(self, error=None):
        self._clear_sensor_fields()
        self.name_input.input_field.setPlaceholderText(
            "No fue posible cargar los datos" if error is not None else "Sensor no disponible"
        )
        if error is not None:
            log_event(LOGGER, logging.ERROR, "desktop.sensor.info.failed",
                      component="sensor_info_dialog", operation="metadata",
                      exception_type=type(error).__name__, outcome="failed")

    def _set_sensor_fields(self, sensor):
        self.name_input.input_field.setText(
            sensor.get(
                "name",
                "",
            )
            or ""
        )

        self.key_input.input_field.setText(
            sensor.get(
                "key",
                "",
            )
            or ""
        )

        self.unit_input.input_field.setText(
            sensor.get(
                "unit",
                "",
            )
            or ""
        )

        self.description_input.input_field.setText(
            sensor.get(
                "description",
                "",
            )
            or ""
        )

        self.status_input.input_field.setText(
            "Activo"
            if sensor.get("active")
            else "Inactivo"
        )
