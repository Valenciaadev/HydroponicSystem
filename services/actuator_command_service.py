import logging

from config.logging_config import get_logger, log_event
from models.repositories.actuator_repository import ActuatorRepository
from services.dispatch_error import DispatchError


LOGGER = get_logger(__name__)


class ActuatorCommandService:
    """Persist and hand logical actuator commands to the Edge boundary."""

    def __init__(self, actuator_repository=None):
        self.actuator_repository = (
            actuator_repository or ActuatorRepository()
        )

    @staticmethod
    def _edge_submitter(command_gateway):
        if command_gateway is None:
            raise RuntimeError("El gateway Edge no está disponible.")
        availability = getattr(command_gateway, "is_available", None)
        if not callable(availability) or not availability():
            raise RuntimeError("El gateway Edge no está listo.")
        submitter = getattr(command_gateway, "submit_command", None)
        if not callable(submitter):
            raise RuntimeError("El gateway Edge no implementa submit_command.")
        return submitter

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
        except Exception as error:
            log_event(
                LOGGER,
                logging.ERROR,
                "command.failure_persistence.failed",
                component="actuator_command",
                command_uuid=command.get("command_uuid"),
                outcome="failed",
                exception_type=type(error).__name__,
            )
            return command

    def request_set_state(
        self,
        actuator_key,
        target_state,
        command_gateway,
        *,
        requested_by_user_id=None,
        restore_desired_state_on_failure=True,
    ):
        submitter = self._edge_submitter(command_gateway)
        actuator = self.actuator_repository.get_by_key(actuator_key)
        if actuator is None:
            raise ValueError("El actuador no existe o está inactivo.")
        previous_state = actuator["desired_state"]
        command = self.actuator_repository.create_set_state_command(
            actuator_key,
            target_state,
            requested_by_user_id=requested_by_user_id,
        )
        self._log_created(command)
        return self._dispatch(
            command,
            lambda: submitter(command),
            restore_state=(
                previous_state
                if restore_desired_state_on_failure
                else None
            ),
        )

    def request_run_for(
        self,
        actuator_key,
        duration_seconds,
        command_gateway,
        *,
        requested_by_user_id=None,
    ):
        try:
            duration_ms = int(duration_seconds) * 1000
        except (TypeError, ValueError) as error:
            raise ValueError("duration_seconds debe ser un entero válido.") from error
        if not 1 <= duration_ms <= 4294967295:
            raise ValueError("duration_seconds está fuera del rango soportado.")
        submitter = self._edge_submitter(command_gateway)
        command = self.actuator_repository.create_run_for_command(
            actuator_key,
            duration_ms,
            requested_by_user_id=requested_by_user_id,
        )
        self._log_created(command)
        return self._dispatch(
            command,
            lambda: submitter(command),
        )

    def _dispatch(self, command, adapter_call, *, restore_state=None):
        try:
            accepted = adapter_call()
        except Exception as error:
            log_event(
                LOGGER,
                logging.WARNING,
                "command.dispatch.failed",
                component="actuator_command",
                operation=command.get("command_key"),
                command_uuid=command.get("command_uuid"),
                outcome="adapter_exception",
                exception_type=type(error).__name__,
            )
            message = "El adaptador produjo una excepción al recibir el comando."
            failed_command = self._mark_failed(
                command,
                message,
                restore_state=restore_state,
            )
            raise DispatchError(
                "No fue posible entregar el comando al gateway Edge.",
                command=failed_command,
            ) from error

        if accepted is not True:
            log_event(
                LOGGER,
                logging.WARNING,
                "command.dispatch.rejected",
                component="actuator_command",
                operation=command.get("command_key"),
                command_uuid=command.get("command_uuid"),
                outcome="rejected",
            )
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
            tracking_error = "No fue posible actualizar el seguimiento del comando."
            log_event(
                LOGGER,
                logging.ERROR,
                "command.tracking.failed",
                component="actuator_command",
                command_uuid=command["command_uuid"],
                outcome="failed",
                exception_type=type(error).__name__,
            )

        log_event(
            LOGGER,
            logging.INFO,
            "command.dispatch.accepted",
            component="actuator_command",
            operation=command.get("command_key"),
            command_uuid=command["command_uuid"],
            outcome="accepted",
        )

        return {
            "accepted": True,
            "command": command,
            "command_uuid": command["command_uuid"],
            "actuator_command_id": command["actuator_command_id"],
            "tracking_error": tracking_error,
        }

    @staticmethod
    def _log_created(command):
        log_event(
            LOGGER,
            logging.INFO,
            "command.created",
            component="actuator_command",
            operation=command.get("command_key"),
            command_uuid=command.get("command_uuid"),
            outcome="pending",
        )
