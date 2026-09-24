from datetime import datetime, timedelta, timezone
import logging
from threading import Lock

from config.logging_config import get_logger, log_event
from models.repositories.automation_repository import AutomationRepository
from services.actuator_command_service import ActuatorCommandService
from services.automation_service import AutomationService
from services.dispatch_error import DispatchError
from services.dosing_service import DosingService


LOGGER = get_logger(__name__)


class AutomationEngine:
    """Poll, claim and dispatch due rules without knowing physical protocol."""

    def __init__(
        self,
        command_gateway_provider,
        *,
        automation_repository=None,
        automation_service=None,
        actuator_command_service=None,
        dosing_service=None,
    ):
        self.command_gateway_provider = command_gateway_provider
        self.automation_repository = (
            automation_repository or AutomationRepository()
        )
        self.automation_service = (
            automation_service
            or AutomationService(
                automation_repository=self.automation_repository
            )
        )
        self.actuator_command_service = (
            actuator_command_service or ActuatorCommandService()
        )
        self.dosing_service = dosing_service or DosingService()
        self._tick_lock = Lock()

    @staticmethod
    def _utc_now_naive():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def recover_abandoned(self, *, now=None, age_seconds=0):
        now = now or self._utc_now_naive()
        return self.automation_repository.fail_abandoned_running(
            now - timedelta(seconds=age_seconds),
            failed_at=now,
        )

    def tick(self, *, now=None, limit=100):
        if not self._tick_lock.acquire(blocking=False):
            return {"busy": True, "claimed": 0, "dispatched": 0, "skipped": 0, "failed": 0}

        try:
            now = now or self._utc_now_naive()
            summary = {
                "busy": False,
                "claimed": 0,
                "dispatched": 0,
                "skipped": 0,
                "failed": 0,
            }

            for rule in self.automation_repository.list_due(now, limit=limit):
                scheduled_for = rule["next_run_at"]
                overdue_seconds = max(
                    0,
                    (now - scheduled_for).total_seconds(),
                )
                is_misfire = overdue_seconds > rule["misfire_grace_seconds"]
                cursor_base = now if is_misfire else scheduled_for
                next_run_at = self.automation_service.next_after(
                    rule,
                    after_utc=cursor_base,
                )
                skipped_reason = None
                if is_misfire:
                    skipped_reason = (
                        "Ocurrencia omitida por exceder la ventana de "
                        f"misfire ({int(overdue_seconds)} s)."
                    )

                execution = self.automation_repository.claim_occurrence(
                    rule["automation_rule_id"],
                    scheduled_for,
                    next_run_at=next_run_at,
                    now=now,
                    skipped_reason=skipped_reason,
                )
                if execution is None:
                    continue

                summary["claimed"] += 1
                if execution["status_key"] == "skipped":
                    summary["skipped"] += 1
                    log_event(
                        LOGGER,
                        logging.INFO,
                        "automation.execution.skipped",
                        component="automation",
                        execution_uuid=execution["execution_uuid"],
                        action_key=rule["action_key"],
                        outcome="misfire",
                    )
                    continue

                try:
                    result = self._dispatch(rule)
                    self.automation_repository.mark_dispatched(
                        execution["execution_uuid"],
                        result["actuator_command_id"],
                        finished_at=now,
                    )
                    summary["dispatched"] += 1
                    log_event(
                        LOGGER,
                        logging.INFO,
                        "automation.execution.dispatched",
                        component="automation",
                        execution_uuid=execution["execution_uuid"],
                        command_uuid=result.get("command_uuid"),
                        action_key=rule["action_key"],
                        outcome="dispatched",
                    )
                except Exception as error:
                    command_id = getattr(error, "actuator_command_id", None)
                    log_event(
                        LOGGER,
                        logging.WARNING,
                        "automation.execution.failed",
                        component="automation",
                        execution_uuid=execution["execution_uuid"],
                        action_key=rule["action_key"],
                        outcome="failed",
                        exception_type=type(error).__name__,
                    )
                    try:
                        self.automation_repository.mark_failed(
                            execution["execution_uuid"],
                            str(error),
                            actuator_command_id=command_id,
                            finished_at=now,
                        )
                    except Exception:
                        log_event(
                            LOGGER,
                            logging.ERROR,
                            "automation.failure_persistence.failed",
                            component="automation",
                            execution_uuid=execution["execution_uuid"],
                            outcome="failed",
                            exc_info=True,
                        )
                        raise
                    finally:
                        summary["failed"] += 1

            if summary["claimed"]:
                log_event(
                    LOGGER,
                    logging.INFO,
                    "automation.tick.completed",
                    component="automation",
                    outcome="completed",
                    claimed=summary["claimed"],
                    dispatched=summary["dispatched"],
                    skipped=summary["skipped"],
                    failed=summary["failed"],
                )
            return summary
        finally:
            self._tick_lock.release()

    def _dispatch(self, rule):
        command_gateway = self.command_gateway_provider()
        action_key = rule["action_key"]

        if action_key == "set_state":
            return self.actuator_command_service.request_set_state(
                rule["actuator_key"],
                rule["target_state"],
                command_gateway,
                requested_by_user_id=None,
            )
        if action_key == "run_for":
            return self.actuator_command_service.request_run_for(
                rule["actuator_key"],
                rule["duration_seconds"],
                command_gateway,
                requested_by_user_id=None,
            )
        if action_key == "nutrient_dose":
            result = self.dosing_service.request_dose(
                rule["actuator_key"],
                rule["amount_ml"],
                command_gateway,
                requested_by_user_id=None,
            )
            result["actuator_command_id"] = result["command"][
                "actuator_command_id"
            ]
            return result

        raise DispatchError(f"Acción Automation no soportada: {action_key}")
