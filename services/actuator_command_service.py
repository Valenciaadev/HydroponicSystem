from config.logging_config import get_logger
from models.repositories.actuator_repository import ActuatorRepository
from services.dispatch_error import DispatchError


LOGGER = get_logger(__name__)


class ActuatorCommandService:
    """Persist and hand logical actuator commands to the hardware adapter."""

    def __init__(self, actuator_repository=None):
        self.actuator_repository = (
            actuator_repository or ActuatorRepository()
        )

    @staticmethod
    def _hardware_method(hardware_thread, method_name):
        if hardware_thread is None:
            raise RuntimeError("El hilo de hardware no está disponible.")

        running_checker = getattr(hardware_thread, "isRunning", None)
        if callable(running_checker) and not running_checker():
            raise RuntimeError("El hilo de hardware no está ejecutándose.")

        method = getattr(hardware_thread, method_name, None)
        if not callable(method):
            raise RuntimeError(
                f"El adaptador no implementa {method_name}."
            )
        return method

    def _mark_failed(self, command, message, *, restore_state=None):
        try:
            kwargs = {}
            if restore_state is not None:
                kwargs["restore_desired_state_to"] = restore_state
            return self.actuator_repository.mark_failed(
                command["command_uuid"],
                message,
                **kwargs,
            )
        except Exception:
            LOGGER.exception(
                "No se pudo persistir el fallo del comando actuator=%s",
                command.get("command_uuid"),
            )
            return command

    def request_set_state(
        self,
        actuator_key,
        target_state,
        hardware_thread,
        *,
        requested_by_user_id=None,
    ):
        method = self._hardware_method(
            hardware_thread,
            "set_actuator_state",
        )
        actuator = self.actuator_repository.get_by_key(actuator_key)
        if actuator is None:
            raise ValueError("El actuador no existe o está inactivo.")
        previous_state = actuator["desired_state"]
        command = self.actuator_repository.create_set_state_command(
            actuator_key,
            target_state,
            requested_by_user_id=requested_by_user_id,
        )
        return self._dispatch(
            command,
            lambda: method(actuator_key, target_state),
            restore_state=previous_state,
        )

    def request_run_for(
        self,
        actuator_key,
        duration_seconds,
        hardware_thread,
        *,
        requested_by_user_id=None,
    ):
        try:
            duration_ms = int(duration_seconds) * 1000
        except (TypeError, ValueError) as error:
            raise ValueError("duration_seconds debe ser un entero válido.") from error
        if not 1 <= duration_ms <= 4294967295:
            raise ValueError("duration_seconds está fuera del rango soportado.")
        method = self._hardware_method(
            hardware_thread,
            "run_actuator_for",
        )
        command = self.actuator_repository.create_run_for_command(
            actuator_key,
            duration_ms,
            requested_by_user_id=requested_by_user_id,
        )
        return self._dispatch(
            command,
            lambda: method(actuator_key, duration_ms),
        )

    def _dispatch(self, command, adapter_call, *, restore_state=None):
        try:
            accepted = adapter_call()
        except Exception as error:
            message = f"El adaptador produjo una excepción: {error}"
            failed_command = self._mark_failed(
                command,
                message,
                restore_state=restore_state,
            )
            raise DispatchError(
                "No fue posible entregar el comando al hardware.",
                command=failed_command,
            ) from error

        if accepted is not True:
            message = "El adaptador rechazó el comando de actuador."
            failed_command = self._mark_failed(
                command,
                message,
                restore_state=restore_state,
            )
            raise DispatchError(message, command=failed_command)

        tracking_error = None
        try:
            command = self.actuator_repository.mark_sent(
                command["command_uuid"]
            )
        except Exception as error:
            tracking_error = str(error)
            LOGGER.exception(
                "Hardware aceptó el comando, pero mark_sent falló command=%s",
                command["command_uuid"],
            )

        return {
            "accepted": True,
            "command": command,
            "command_uuid": command["command_uuid"],
            "actuator_command_id": command["actuator_command_id"],
            "tracking_error": tracking_error,
        }
