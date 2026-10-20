from dataclasses import asdict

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

from models.repositories.actuator_repository import ActuatorRepository
from views.title_bar import TitleBar
from views.background import BackgroundCall
from views.control_errors import report_control_failure
from views.display import (
    available_screen_size,
    responsive_form_columns,
    responsive_form_dialog_size,
)


ACTUATOR_TYPE_LABELS = {
    "pump": "Bomba",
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


def api_actuator_fields(item):
    """Presentation only: preserve API state evidence, never invent a Core ID."""
    return {"actuator_key": item.actuator_key, "name": item.name,
            "actuator_type": item.actuator_type, "safe_state": item.safe_state,
            **asdict(item.state)}


class ActuatorInfoDialog(QDialog):
    def __init__(
        self,
        parent_app,
        actuator_key=None,
        *, defer_load=False, api_source=None,
    ):
        super().__init__(parent_app)
        self.setObjectName("ActuatorInfoDialog")

        self.actuator_key = actuator_key
        self.parent_app = parent_app
        self._api_source = api_source
        self._accept_results = True
        self._api_revision = 0
        self._api_context = None
        self._reader = BackgroundCall(self)

        self.actuator_repository = (
            ActuatorRepository() if api_source is None else None
        )

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(Qt.WindowModal)

        screen_size = available_screen_size(self)
        self.form_columns = responsive_form_columns(7, screen_size)
        dialog_size = responsive_form_dialog_size(
            7,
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
            "QDialog#ActuatorInfoDialog { background-color: #1E1B2E; }"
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


        self.form_layout = QGridLayout()
        self.form_layout.setContentsMargins(28, 12, 28, 16)
        self.form_layout.setSpacing(14)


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


        fields = (
            self.name_input,
            self.key_input,
            self.type_input,
            self.safe_state_input,
            self.desired_state_input,
            self.reported_state_input,
            self.availability_input,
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
            if api_source is not None:
                self.load_actuator_data_async()
            elif defer_load:
                self.name_input.input_field.setPlaceholderText("Cargando…")
                query = self.actuator_repository.get_by_key
                key = self.actuator_key
                self._reader.start(lambda: query(key), self._apply_actuator_data,
                                   self._actuator_unavailable)
            else:
                self.load_actuator_data()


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
        # 40 px clips the lower border on the Windows Qt backend once the
        # 10 px padding and 2 px border are applied.
        input_field.setFixedHeight(48)

        container_layout.addWidget(
            input_field
        )

        container.input_field = (
            input_field
        )
        container.label = label

        return container


    def load_actuator_data(self):
        if self._api_source is not None:
            return self.load_actuator_data_async()
        try:
            row = (
                self.actuator_repository
                .get_by_key(
                    self.actuator_key
                )
            )

        except Exception as error:
            self._actuator_unavailable(error)
            return


        self._apply_actuator_data(row)

    def _owns_api_result(self, revision, key, context):
        if not self._accept_results or revision != self._api_revision or key != self.actuator_key:
            return False
        try:
            return context == self._api_source.context()
        except Exception:
            return False

    def load_actuator_data_async(self):
        """Parent view's existing timer refreshes this optional API dialog too."""
        if self._api_source is None or not self._accept_results or self._reader.running:
            return False
        try:
            context = self._api_source.context()
            if self._api_context != context:
                self._clear_actuator_fields()
            self._api_context = context
            revision, key, source = self._api_revision, self.actuator_key, self._api_source
            def loaded(item):
                if not self._owns_api_result(revision, key, context):
                    self._clear_actuator_fields()
                    return
                self._apply_actuator_data(None if item is None else api_actuator_fields(item))
            def failed(error):
                if self._owns_api_result(revision, key, context):
                    self._actuator_unavailable(error)
                else:
                    self._clear_actuator_fields()
            return self._reader.start(
                lambda: source.actuator_info(key, expected_generation=context[0]), loaded, failed)
        except Exception as error:
            self._actuator_unavailable(error)
            return False

    def hideEvent(self, event):
        if self._api_source is not None:
            self._accept_results = False
            self._api_revision += 1
            self._reader.cancel_delivery()
            self._clear_actuator_fields()
        super().hideEvent(event)

    def done(self, result):
        if self._api_source is not None:
            self._accept_results = False
            self._api_revision += 1
            self._reader.cancel_delivery()
            self._clear_actuator_fields()
        super().done(result)

    def showEvent(self, event):
        super().showEvent(event)
        if self._api_source is not None:
            self._accept_results = True
            self.load_actuator_data_async()

    def _clear_actuator_fields(self):
        for name in (
            "name", "key", "type", "safe_state", "desired_state", "reported_state", "availability",
        ):
            field = getattr(self, name + "_input").input_field
            field.clear()
            field.setPlaceholderText("")

    def _actuator_unavailable(self, error):
        report_control_failure(error, "actuator_metadata")
        self._clear_actuator_fields()
        self.name_input.input_field.setPlaceholderText("No fue posible cargar los datos")

    def _apply_actuator_data(self, row):
        try:
            self._clear_actuator_fields()
            self._set_actuator_data(row)
        except Exception as error:
            self._actuator_unavailable(error)

    def _set_actuator_data(self, row):
        if row is None:
            self.name_input.input_field.setPlaceholderText("Actuador no disponible")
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
