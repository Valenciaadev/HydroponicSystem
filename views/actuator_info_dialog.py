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

from models.repositories.actuator_repository import ActuatorRepository
from views.title_bar import TitleBar


ACTUATOR_TYPE_LABELS = {
    "dosing_pump": "Bomba dosificadora",
    "water_pump": "Bomba de agua",
    "light": "Iluminación",
    "fan": "Ventilación",
}


AVAILABILITY_LABELS = {
    "unknown": "Desconocida",
    "online": "En línea",
    "offline": "Fuera de línea",
}


def _state_label(state):
    if state is None:
        return "Sin confirmar"

    return (
        "Encendido"
        if int(state) == 1
        else "Apagado"
    )


class ActuatorInfoDialog(QDialog):
    def __init__(
        self,
        parent_app,
        actuator_key=None,
    ):
        super().__init__(parent_app)

        self.actuator_key = actuator_key
        self.parent_app = parent_app

        self.actuator_repository = (
            ActuatorRepository()
        )

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(Qt.WindowModal)

        self.setMinimumSize(500, 560)
        self.resize(560, 700)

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

        self.title_bar = TitleBar(
            self
        )

        layout.addWidget(
            self.title_bar
        )

        title_label = QLabel(
            "Características del actuador"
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
                "Nombre del actuador"
            )
        )

        self.key_input = (
            self.create_labeled_input(
                "Clave lógica"
            )
        )

        self.type_input = (
            self.create_labeled_input(
                "Tipo"
            )
        )

        self.safe_state_input = (
            self.create_labeled_input(
                "Estado seguro"
            )
        )

        self.desired_state_input = (
            self.create_labeled_input(
                "Estado solicitado"
            )
        )

        self.reported_state_input = (
            self.create_labeled_input(
                "Estado reportado"
            )
        )

        self.availability_input = (
            self.create_labeled_input(
                "Disponibilidad"
            )
        )


        for widget in (
            self.name_input,
            self.key_input,
            self.type_input,
            self.safe_state_input,
            self.desired_state_input,
            self.reported_state_input,
            self.availability_input,
        ):
            form_layout.addRow(
                "",
                widget,
            )


        form_widget = QWidget()

        form_widget.setLayout(
            form_layout
        )
        form_widget.setMinimumHeight(700)

        self.form_scroll = QScrollArea()
        self.form_scroll.setObjectName("ActuatorInfoScroll")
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

        button_layout.addStretch(
            1
        )

        button_layout.setSpacing(
            10
        )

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
                10,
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


        if self.actuator_key is not None:
            self.load_actuator_data()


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


    def load_actuator_data(self):
        try:
            row = (
                self.actuator_repository
                .get_by_key(
                    self.actuator_key
                )
            )

        except Exception as error:
            print(
                "No se pudo cargar "
                "el actuador DB v2: "
                f"{error}"
            )

            return


        if row is None:
            print(
                "No se encontró el actuador: "
                f"{self.actuator_key}"
            )

            return


        actuator_type = (
            ACTUATOR_TYPE_LABELS.get(
                row["actuator_type"],
                row["actuator_type"],
            )
        )


        availability = (
            AVAILABILITY_LABELS.get(
                row["availability_key"],
                row["availability_key"],
            )
        )


        self.name_input.input_field.setText(
            row["name"] or ""
        )

        self.key_input.input_field.setText(
            row["actuator_key"] or ""
        )

        self.type_input.input_field.setText(
            actuator_type
        )

        self.safe_state_input.input_field.setText(
            _state_label(
                row["safe_state"]
            )
        )

        self.desired_state_input.input_field.setText(
            _state_label(
                row["desired_state"]
            )
        )

        self.reported_state_input.input_field.setText(
            _state_label(
                row["reported_state"]
            )
        )

        self.availability_input.input_field.setText(
            availability
        )
