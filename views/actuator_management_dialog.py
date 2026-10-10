from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QFont

from controllers.auth_controller import show_message
from services.dosing_service import DosingService
from views.title_bar import TitleBar
from views.background import BackgroundCall


RECOMMENDED_DOSE_BY_NUTRIENT_KEY = {
    "flora_micro": ("FloraMicro", 8.3),
    "flora_grow": ("FloraGro", 8.3),
    "flora_bloom": ("FloraBloom", 4.1),
}


class ActuatorManagementDialog(QDialog):
    """
    Immediate manual nutrient-dosing dialog.

    Scheduled/automatic execution deliberately does not belong
    here. HydroBox automation management will be implemented by
    the dedicated Automation & Scheduling domain.
    """

    def __init__(
        self,
        parent_app,
        actuator_key=None,
        *, defer_load=False,
    ):
        super().__init__(parent_app)

        self.actuator_key = str(
            actuator_key or ""
        ).strip()

        self.parent_app = parent_app
        self.dosing_service = DosingService()
        self._defer_load = defer_load
        self._context_loaded = False
        self._nutrient_context = None
        self._reader = BackgroundCall(self)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setWindowModality(Qt.WindowModal)
        self.setFixedSize(500, 320)

        self.setStyleSheet(
            "background-color: #1E1B2E;"
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(
            0,
            0,
            0,
            15,
        )
        layout.setSpacing(
            8
        )
        layout.setAlignment(Qt.AlignTop)

        self.title_bar = TitleBar(
            self
        )
        layout.addWidget(
            self.title_bar
        )

        title_label = QLabel(
            "Gestionar dosis"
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
        title_label.setFixedHeight(28)

        layout.addWidget(
            title_label
        )

        self.nutrient_name_label = QLabel(
            ""
        )
        self.nutrient_name_label.setAlignment(
            Qt.AlignCenter
        )
        self.nutrient_name_label.setFont(
            QFont(
                "Candara",
                12,
            )
        )
        self.nutrient_name_label.setStyleSheet(
            "color: white; "
            "font-weight: bold;"
        )
        self.nutrient_name_label.setFixedHeight(24)

        layout.addWidget(
            self.nutrient_name_label
        )

        form_layout = QFormLayout()
        form_layout.setContentsMargins(
            20,
            0,
            20,
            0,
        )
        form_layout.setVerticalSpacing(12)

        self.dose_input = (
            self.create_labeled_input(
                "Dosis (ml)",
                enabled=True,
            )
        )

        self.dose_input.input_field.setPlaceholderText(
            "Ingresa la dosis en ml"
        )

        self.dose_hint_label = QLabel(
            ""
        )
        self.dose_hint_label.setStyleSheet(
            "color: #A0F0E5; "
            "font-size: 12px; "
            "margin-left: 16px;"
        )
        self.dose_hint_label.setWordWrap(
            True
        )

        self.dose_input.layout().addWidget(
            self.dose_hint_label
        )

        form_layout.addRow(
            "",
            self.dose_input,
        )

        form_widget = QWidget()
        form_widget.setLayout(
            form_layout
        )
        form_widget.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )

        layout.addWidget(
            form_widget
        )

        self.button_layout = QHBoxLayout()
        self.button_layout.setContentsMargins(
            20,
            0,
            20,
            0,
        )
        self.button_layout.setSpacing(
            10
        )

        self.supply_button = QPushButton(
            "Suministrar ahora"
        )
        self.close_button = QPushButton(
            "Cerrar"
        )

        for button in (
            self.supply_button,
            self.close_button,
        ):
            button.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: white;
                    border: 2px solid #444;
                    border-radius: 22px;
                    padding: 8px 18px;
                    font-size: 14px;
                    font-weight: bold;
                }

                QPushButton:hover {
                    background-color: #444;
                }

                QPushButton:disabled {
                    color: #777;
                    border-color: #333;
                }
            """)

            button.setCursor(
                Qt.PointingHandCursor
            )

        self.supply_button.clicked.connect(
            self.supply_doses
        )
        self.close_button.clicked.connect(
            self.reject
        )

        self.button_layout.addWidget(
            self.supply_button
        )
        self.button_layout.addWidget(
            self.close_button
        )

        layout.addLayout(
            self.button_layout
        )

        self.setLayout(
            layout
        )

        # Edge availability may change while the dialog is open.
        self._edge_refresh_timer = QTimer(
            self
        )
        self._edge_refresh_timer.setInterval(
            1000
        )
        self._edge_refresh_timer.timeout.connect(
            self._refresh_edge_controls
        )
        self._edge_refresh_timer.start()

        if not defer_load:
            self._refresh_nutrient_context()
        else:
            self.nutrient_name_label.setText("Cargando nutriente…")
        self._refresh_edge_controls()

    def _edge_available(self):
        checker = getattr(
            self.parent_app,
            "edge_available",
            None,
        )

        try:
            return bool(
                checker
                and checker()
            )

        except Exception:
            return False

    def _refresh_edge_controls(self):
        available = self._edge_available() and self._context_loaded and self._nutrient_context is not None

        self.supply_button.setEnabled(
            available
        )

        self.supply_button.setCursor(
            Qt.PointingHandCursor
            if available
            else Qt.ForbiddenCursor
        )

        self.supply_button.setToolTip(
            ""
            if available
            else (
                "Sin conexión con el equipo. "
                "Dosificación bloqueada."
            )
        )

    def showEvent(
        self,
        event,
    ):
        super().showEvent(
            event
        )

        if self._defer_load and not self._context_loaded:
            query = self.dosing_service.get_nutrient_for_actuator
            key = self.actuator_key
            self._reader.start(lambda: query(key), self._context_ready, lambda error: self._context_ready(None))
        else:
            self._refresh_nutrient_context()
        self._refresh_edge_controls()

    def create_labeled_input(
        self,
        label_text,
        enabled=True,
    ):
        container = QWidget()
        container.setMinimumHeight(82)

        layout = QVBoxLayout(
            container
        )
        layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )
        layout.setSpacing(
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
        label.setStyleSheet(
            "color: white; "
            "font-size: 15px; "
            "font-weight: bold; "
            "margin-left: 12px;"
        )

        layout.addWidget(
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
            not enabled
        )
        input_field.setStyleSheet("""
            QLineEdit {
                font-weight: bold;
                color: white;
                background-color: #1E1B2E;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }

            QLineEdit:focus {
                border: 2px solid #60D4B8;
            }
        """)

        layout.addWidget(
            input_field
        )

        container.input_field = (
            input_field
        )

        return container

    def _refresh_nutrient_context(self):
        nutrient = (
            self._current_nutrient()
        )

        if nutrient is None:
            self.nutrient_name_label.setText(
                "Nutriente no disponible"
            )

            self.dose_hint_label.setText(
                "No fue posible resolver "
                "el nutriente asociado."
            )

            return

        self.nutrient_name_label.setText(
            nutrient["name"]
        )

        self.dose_hint_label.setText(
            self._recommended_ml_text(
                nutrient[
                    "nutrient_key"
                ]
            )
        )

    def supply_doses(self):
        if not self._edge_available():
            show_message(
                "Sin conexión con el equipo",
                (
                    "El sistema de control no está disponible. "
                    "No se enviará ninguna dosis."
                ),
                message_type="error",
                parent=self,
            )
            return

        edge_gateway = getattr(
            self.parent_app,
            "edge_gateway",
            None,
        )

        if edge_gateway is None:
            show_message(
                "Dosificador no disponible",
                "No hay una conexión de control configurada.",
                message_type="error",
                parent=self,
            )
            return

        nutrient = (
            self._current_nutrient()
        )

        if nutrient is None:
            show_message(
                "Nutriente desconocido",
                (
                    "No existe un nutriente activo "
                    "asociado a este actuador."
                ),
                message_type="error",
                parent=self,
            )
            return

        dose_text = (
            self.dose_input
            .input_field
            .text()
            .strip()
        )

        if not dose_text:
            show_message(
                "Dato faltante",
                "Ingresa la dosis en ml.",
                message_type="warning",
                parent=self,
            )
            return

        try:
            ml = float(
                dose_text
            )

            if ml <= 0:
                raise ValueError(
                    "ml <= 0"
                )

        except Exception:
            show_message(
                "Valor inválido",
                (
                    "La dosis debe ser un número "
                    "mayor a 0."
                ),
                message_type="error",
                parent=self,
            )
            return

        try:
            result = (
                self.dosing_service
                .request_manual_dose(
                    self.actuator_key,
                    ml,
                    edge_gateway,
                    requested_by_user_id=(
                        self._requested_by_user_id()
                    ),
                )
            )

        except Exception as error:
            show_message(
                "Dosificación no aceptada",
                str(
                    error
                ),
                message_type="error",
                parent=self,
            )
            return

        tracking_error = result[
            "tracking_error"
        ]

        if tracking_error:
            show_message(
                "Dosis aceptada con advertencia",
                (
                    f"La solicitud de {ml:.2f} ml de "
                    f"{result['nutrient_name']} fue "
                    "registrada en el sistema, "
                    "pero no fue posible actualizar "
                    "correctamente su seguimiento en DB v2.\n\n"
                    f"Detalle: {tracking_error}"
                ),
                message_type="warning",
                parent=self,
            )

            return

        show_message(
            "Dosis solicitada",
            (
                f"Se solicitó {ml:.2f} ml de "
                f"{result['nutrient_name']}.\n\n"
                "La solicitud fue aceptada por el "
                "sistema de control. La aplicación "
                "física todavía no se considera "
                "confirmada hasta que el equipo la confirme."
            ),
            message_type="success",
            parent=self,
        )

    def _requested_by_user_id(self):
        """
        Resolve the authenticated Desktop user for a manual dose.

        Manual dosing is user-originated and therefore requires
        a valid authenticated requester.
        """
        getter = getattr(
            self.parent_app,
            "get_authenticated_user_id",
            None,
        )

        if not callable(
            getter
        ):
            raise RuntimeError(
                "La aplicación no expone "
                "una sesión autenticada."
            )

        user_id = getter()

        if user_id is None:
            raise RuntimeError(
                "No existe una sesión "
                "de usuario autenticada."
            )

        return user_id

    def _current_nutrient(self):
        if self._context_loaded:
            return self._nutrient_context
        self._context_loaded = True
        try:
            self._nutrient_context = (
                self.dosing_service
                .get_nutrient_for_actuator(
                    self.actuator_key
                )
            )
        except Exception:
            self._nutrient_context = None
        return self._nutrient_context

    def _context_ready(self, nutrient):
        self._context_loaded = True
        self._nutrient_context = nutrient
        self._refresh_nutrient_context()
        self._refresh_edge_controls()

    @staticmethod
    def _recommended_ml_text(
        nutrient_key,
    ) -> str:
        recommendation = (
            RECOMMENDED_DOSE_BY_NUTRIENT_KEY
            .get(
                nutrient_key
            )
        )

        if recommendation is None:
            return (
                "Selecciona una dosis adecuada "
                "para el cultivo."
            )

        product_name, amount_ml = (
            recommendation
        )

        return (
            f"Recomendado para {product_name}: "
            f"{amount_ml:g} ml."
        )
