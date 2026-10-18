from PyQt5 import sip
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
from PyQt5.QtCore import QTimer, Qt, pyqtSlot
from decimal import Decimal, InvalidOperation
from controllers.control_controller import ControlController
from PyQt5.QtGui import QFont

from controllers.auth_controller import show_message
from services.dosing_service import DosingService
from views.title_bar import TitleBar
from views.background import BackgroundCall
from views.control_errors import control_result_failure_message, dosing_failure_message, report_control_failure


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
        *, defer_load=False, control_owner=None, can_control=True,
    ):
        super().__init__(parent_app)

        self.actuator_key = str(
            actuator_key or ""
        ).strip()

        self.parent_app = parent_app
        # The Qt/modal owner may be an ActuatorView, not the application that
        # owns the gateway and authenticated identity. Keep them separate.
        self.control_owner = parent_app if control_owner is None else control_owner
        self.can_control = bool(can_control)
        controller = getattr(self.control_owner, "control_controller", None)
        self.control_controller = controller if isinstance(controller, ControlController) else None
        self._control_session = controller.state.session if self.control_controller else None
        self._async_request_id = None
        self._control_user_id = self._capture_control_user_id()
        self._interaction_expired = False
        self._submitting = False
        self.dosing_service = DosingService()
        self._defer_load = defer_load
        self._context_loaded = False
        self._nutrient_context = None
        self._context_failed = False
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
        if self.control_controller is not None:
            self.control_controller.state_changed.connect(self._control_state_changed)
            self.control_controller.write_finished.connect(self._control_write_finished)

    def _edge_available(self):
        if not self.can_control:
            return False
        checker = getattr(
            self.control_owner,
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
        if not self._interaction_expired and not self._control_context_current(require_actor=False):
            self._expire_control_context()
            return
        available = (self._edge_available() and self._context_loaded
                     and self._nutrient_context is not None and not self._submitting
                     and self._control_context_current())
        if self.control_controller is not None:
            state = self.control_controller.state
            available = (available and not state.busy and not state.executor.barrier
                         and not state.closing and self._control_session.role_key == "administrator")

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

        if not self._control_context_current(require_actor=False):
            self._expire_control_context()
            return

        if self._defer_load and not self._context_loaded:
            query = self.dosing_service.get_nutrient_for_actuator
            key = self.actuator_key
            self._reader.start(lambda: query(key), self._context_ready, self._context_unavailable)
        else:
            self._refresh_nutrient_context()
        self._refresh_edge_controls()

    def _capture_control_user_id(self):
        try:
            getter = getattr(self.control_owner, "get_authenticated_user_id", None)
            user_id = getter() if callable(getter) else None
            return user_id if type(user_id) is int and user_id > 0 else None
        except Exception:
            return None

    def _control_context_current(self, *, require_actor=True):
        return (not sip.isdeleted(self) and not self._interaction_expired
                and (not require_actor or self._control_user_id is not None)
                and self._capture_control_user_id() == self._control_user_id
                and (self.control_controller is None or (
                    self._control_session is not None
                    and self._control_session is self.control_controller.state.session
                    and not self.control_controller.state.closing)))

    def _expire_control_context(self):
        if sip.isdeleted(self):
            return
        self._interaction_expired = True
        self._reader.cancel_delivery()  # Discard READ delivery, not its SQL slot.
        self._context_loaded = False
        self._nutrient_context = None
        self.nutrient_name_label.setText("La sesión o la ventana cambió")
        self.dose_hint_label.setText("No se enviarán más dosis desde esta ventana. Cierra y vuelve a abrirla tras iniciar sesión.")
        self._refresh_edge_controls()

    def hideEvent(self, event):
        self._expire_control_context()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._expire_control_context()
        super().closeEvent(event)

    def done(self, result):
        self._expire_control_context()
        super().done(result)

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
        if self._context_failed:
            return

        try:
            self._apply_nutrient_context(nutrient)
        except Exception as error:
            self._context_unavailable(error)

    def _apply_nutrient_context(self, nutrient):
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
        if self._submitting:
            return
        self._submitting = True
        self._refresh_edge_controls()
        try:
            if self.control_controller is not None:
                self._supply_control_dose()
            else:
                self._supply_doses()  # explicit standalone synchronous compatibility
        finally:
            self._submitting = False
            if not sip.isdeleted(self):
                self._refresh_edge_controls()

    def _supply_control_dose(self):
        if (not self.can_control or not self._control_context_current()
                or not self._edge_available() or not self._context_loaded
                or self._nutrient_context is None):
            return
        try:
            amount = Decimal(self.dose_input.input_field.text().strip())
            if not amount.is_finite() or amount <= 0:
                raise ValueError("Invalid amount")
        except (InvalidOperation, ValueError):
            self.dose_hint_label.setText("La dosis debe ser un número finito mayor a 0.")
            return
        admission = self.control_controller.dose(self._control_session, self.actuator_key, amount)
        if admission.admitted:
            self._async_request_id = admission.request_id
            self.dose_hint_label.setText("Solicitud en curso. Espera la consulta de su estado antes de repetirla.")
        else:
            self.dose_hint_label.setText("No se admitió otra solicitud. Revisa el estado del control en el panel principal.")

    @pyqtSlot(object)
    def _control_state_changed(self, state):
        self._refresh_edge_controls()

    @pyqtSlot(object)
    def _control_write_finished(self, value):
        if (not self._control_context_current() or value.session is not self._control_session
                or value.control.result.request_id != self._async_request_id
                or value.control.result.request_id != self.control_controller.bridge.state.manual_request_id):
            return
        result = value.control.result
        if result.outcome != "accepted":
            message = control_result_failure_message(result.code)
        elif result.tracking_warning:
            message = "Dosis aceptada con seguimiento no confirmado. Su aplicación física no está confirmada."
        else:
            message = "Dosis solicitada. Su aplicación física no está confirmada; espera la consulta del estado."
        self.dose_hint_label.setText(message)

    def _supply_doses(self):
        if not self._control_context_current():
            self._expire_control_context()
            return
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
            self.control_owner,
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
                "Datos no disponibles" if self._context_failed else "Nutriente desconocido",
                ("No fue posible consultar el nutriente. No se enviará una dosis."
                 if self._context_failed else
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

        if not self._control_context_current():
            self._expire_control_context()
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
            report_control_failure(error, "dose_request")
            if not self._control_context_current():
                self._expire_control_context()
                return
            show_message(
                "Resultado no confirmado",
                dosing_failure_message(error),
                message_type="error",
                parent=self,
            )
            return

        if not self._control_context_current():
            self._expire_control_context()
            return

        tracking_error = result[
            "tracking_error"
        ]

        if tracking_error:
            report_control_failure(tracking_error, "dose_tracking")
            show_message(
                "Dosis aceptada con advertencia",
                (
                    f"La solicitud de {ml:.2f} ml de "
                    f"{result['nutrient_name']} fue "
                    "registrada en el sistema, "
                    "pero no fue posible actualizar "
                    "correctamente su seguimiento. La aplicación física no está "
                    "confirmada. Revisa su estado antes de repetirla."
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
        """Keep the original authenticated requester; never adopt a new session."""
        if not self._control_context_current():
            raise RuntimeError("La sesión de dosificación cambió.")
        return self._control_user_id

    def _current_nutrient(self):
        if self._interaction_expired:
            return None
        if self._context_loaded:
            return self._nutrient_context
        try:
            self._nutrient_context = (
                self.dosing_service
                .get_nutrient_for_actuator(
                    self.actuator_key
                )
            )
            self._context_loaded = True
            self._context_failed = False
        except Exception as error:
            self._context_unavailable(error)
        return self._nutrient_context

    def _context_unavailable(self, error):
        if not self._control_context_current(require_actor=False):
            self._expire_control_context()
            return
        report_control_failure(error, "nutrient_context")
        self._context_loaded = False
        self._context_failed = True
        self._nutrient_context = None
        self.nutrient_name_label.setText("No fue posible cargar el nutriente")
        self.dose_hint_label.setText("Cierra y vuelve a abrir la ventana para intentarlo de nuevo.")
        self._refresh_edge_controls()

    def _context_ready(self, nutrient):
        if not self._control_context_current(require_actor=False):
            self._expire_control_context()
            return
        self._context_failed = False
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
