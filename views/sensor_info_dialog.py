from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from models.database import get_sensor_info
from views.title_bar import TitleBar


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
    ):
        super().__init__(parent_app)

        self.sensor_key = sensor_key
        self.parent_app = parent_app

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(Qt.WindowModal)

        self.setMinimumSize(500, 520)
        self.resize(560, 660)

        layout = QVBoxLayout()

        layout.setContentsMargins(
            0,
            0,
            0,
            10,
        )

        self.setStyleSheet(
            "background-color: #1E1B2E;"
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

        form_layout = QFormLayout()
        form_layout.setContentsMargins(28, 12, 28, 16)

        form_layout.setFieldGrowthPolicy(
            QFormLayout.AllNonFixedFieldsGrow
        )

        form_layout.setVerticalSpacing(
            12
        )

        self.name_input = (
            self.create_labeled_input(
                "Nombre del sensor"
            )
        )

        form_layout.addRow(
            "",
            self.name_input,
        )

        self.key_input = (
            self.create_labeled_input(
                "Clave lógica"
            )
        )

        form_layout.addRow(
            "",
            self.key_input,
        )

        self.unit_input = (
            self.create_labeled_input(
                "Unidad"
            )
        )

        form_layout.addRow(
            "",
            self.unit_input,
        )

        self.description_input = (
            self.create_labeled_input(
                "Descripción"
            )
        )

        form_layout.addRow(
            "",
            self.description_input,
        )

        self.status_input = (
            self.create_labeled_input(
                "Estado"
            )
        )

        form_layout.addRow(
            "",
            self.status_input,
        )

        form_widget = QWidget()
        form_widget.setLayout(
            form_layout
        )
        form_widget.setMinimumHeight(510)

        self.form_scroll = QScrollArea()
        self.form_scroll.setObjectName("SensorInfoScroll")
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.form_scroll.setWidget(form_widget)
        layout.addWidget(self.form_scroll, 1)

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
            self.load_sensor_data()

    def create_labeled_input(
        self,
        label_text,
    ):
        container = QWidget()
        container.setMinimumHeight(84)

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
        input_field.setMinimumHeight(44)

        container_layout.addWidget(
            input_field
        )

        container.input_field = (
            input_field
        )

        return container

    def load_sensor_data(self):
        try:
            sensor = get_sensor_info(
                self.sensor_key
            )
        except Exception as error:
            print(
                "No se pudo cargar el sensor DB v2: "
                f"{error}"
            )
            return

        if sensor is None:
            print(
                "No se encontró información "
                f"del sensor '{self.sensor_key}'."
            )
            return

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
