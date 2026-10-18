"""Fresh Core resources constructed only by the application's control owner."""
from dataclasses import dataclass
import logging

from config.logging_config import get_logger, log_event
from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.automation_repository import AutomationRepository
from models.repositories.nutrient_repository import NutrientRepository
from models.repositories.measurement_repository import MeasurementRepository
from services.actuator_command_service import ActuatorCommandService
from services.automation_engine import AutomationEngine
from services.automation_service import AutomationService
from services.control_executor import ControlPorts
from services.dosing_service import DosingService
from services.edge_command_gateway import DisabledEdgeCommandGateway, SimulatedEdgeCommandGateway
from services.edge_telemetry_ingestion_service import EdgeTelemetryIngestionService


LOGGER = get_logger(__name__)


@dataclass(frozen=True)
class CoreControlPortsFactory:
    """Pass this inert factory to ControlExecutor; build only in that owner.

    Explicit development flag, not environment/credentials/UI or an existing
    gateway. Repositories open/close connections per operation as before.
    Main supplies the explicit runtime mode; no real transport selection.
    """
    development: bool

    def __post_init__(self):
        if type(self.development) is not bool:
            raise ValueError("An explicit development boolean is required")

    def __call__(self):
        gateway = SimulatedEdgeCommandGateway() if self.development else DisabledEdgeCommandGateway()
        try:
            actuators = ActuatorRepository()
            nutrients = NutrientRepository()
            automations = AutomationRepository()
            measurements = MeasurementRepository()
            commands = ActuatorCommandService(actuators)
            dosing = DosingService(nutrient_repository=nutrients, actuator_repository=actuators)
            rules = AutomationService(automation_repository=automations,
                                      actuator_repository=actuators, nutrient_repository=nutrients)
            engine = AutomationEngine(lambda: gateway, automation_repository=automations,
                                      automation_service=rules, actuator_command_service=commands,
                                      dosing_service=dosing)
            telemetry = EdgeTelemetryIngestionService(measurements)
            return ControlPorts(gateway, commands, dosing, engine, telemetry)
        except Exception:
            try:
                gateway.close()
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "control.factory.cleanup.failed",
                          component="control_factory", operation="close_partial",
                          exception_type=type(error).__name__, outcome="unconfirmed")
            raise
