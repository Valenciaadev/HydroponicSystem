"""Accepted rule writes; services retain persistence/domain rules."""
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from views.background import BackgroundCall
from views.rule_errors import RuleInteractionExpired, public_rule_error, report_rule_failure


UNCONFIRMED = (
    "No se pudo confirmar la copia. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
CREATE_UNCONFIRMED = (
    "No se pudo confirmar la creación. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
EDIT_UNCONFIRMED = (
    "No se pudo confirmar la edición. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
TOGGLE_UNCONFIRMED = (
    "No se pudo confirmar el cambio de habilitación. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
TOGGLE_CONFIRMED = "Estado de habilitación confirmado. No confirma la ejecución del equipo."
DELETE_UNCONFIRMED = (
    "No se pudo confirmar la eliminación. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
DELETE_CONFIRMED = (
    "Eliminación de la regla confirmada. El historial se conserva; "
    "no confirma una detención del equipo."
)


def _plain_value(value):
    if value is None or type(value) in (str, int, bool, float, Decimal, date, datetime, time):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_plain_value(item) for item in value)
    raise TypeError("Unsupported rule snapshot value")


@dataclass(frozen=True)
class AutomationCreateSnapshot:
    fields: tuple = field(repr=False)

    @classmethod
    def capture(cls, definition):
        if not all(type(key) is str for key in definition):
            raise TypeError("Unsupported rule snapshot key")
        # This worker slice is only the new editor's already-paused creation.
        if definition.get("enabled", False) is not False:
            raise ValueError("Unsupported enabled creation snapshot")
        return cls(tuple((key, _plain_value(value)) for key, value in definition.items()))


@dataclass(frozen=True)
class SmartRuleCreateSnapshot:
    fields: tuple = field(repr=False)

    @classmethod
    def capture(cls, definition):
        if not all(type(key) is str for key in definition):
            raise TypeError("Unsupported rule snapshot key")
        if definition.get("is_enabled", False) is not False:
            raise ValueError("Unsupported enabled creation snapshot")
        return cls(tuple((key, _plain_value(value)) for key, value in definition.items()))


def create_smart_rule(operation, snapshot):
    try:
        result = operation(**dict(snapshot.fields))
        confirmed = False
        if isinstance(result, dict):
            rule_uuid, enabled, version = result.get("rule_uuid"), result.get("is_enabled"), result.get("version")
            # Smart Rules have versions, not Automation's next_run_at schedule.
            confirmed = (isinstance(rule_uuid, str) and str(UUID(rule_uuid)) == rule_uuid.lower()
                         and (enabled is False or type(enabled) is int and enabled == 0)
                         and type(version) is int and version > 0)
        return confirmed, CREATE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "smart_rules", "create")
        return False, public_rule_error(error, "smart_rules", "create")


@dataclass(frozen=True)
class SmartRuleEditSnapshot:
    rule_uuid: str
    expected_version: int
    enabled: bool
    fields: tuple = field(repr=False)

    @classmethod
    def capture(cls, rule, definition):
        rule_uuid, version = rule["rule_uuid"], rule["version"]
        if (type(rule_uuid) is not str or str(UUID(rule_uuid)) != rule_uuid
                or type(version) is not int or version <= 0):
            raise ValueError("Unsupported rule edit target")
        state = rule["is_enabled"]
        if not (type(state) is bool or type(state) is int and state in (0, 1)):
            raise ValueError("Unsupported rule edit state")
        enabled = bool(state)
        if definition.get("is_enabled") is not enabled:
            raise ValueError("Unsupported edit state change")
        if not all(type(key) is str for key in definition):
            raise TypeError("Unsupported rule snapshot key")
        fields = tuple((key, _plain_value(value)) for key, value in definition.items())
        return cls(rule_uuid, version, enabled, fields)


def edit_smart_rule(operation, snapshot):
    try:
        result = operation(snapshot.rule_uuid, expected_version=snapshot.expected_version, **dict(snapshot.fields))
        confirmed = False
        if isinstance(result, dict):
            enabled, version = result.get("is_enabled"), result.get("version")
            confirmed = (result.get("rule_uuid") == snapshot.rule_uuid
                         and (type(enabled) is bool or type(enabled) is int and enabled in (0, 1))
                         and bool(enabled) == snapshot.enabled
                         and type(version) is int and version == snapshot.expected_version + 1)
        return confirmed, EDIT_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "smart_rules", "edit")
        return False, public_rule_error(error, "smart_rules", "edit")


@dataclass(frozen=True)
class AutomationEditSnapshot:
    rule_uuid: str
    enabled: bool
    fields: tuple = field(repr=False)

    @classmethod
    def capture(cls, rule, definition):
        rule_uuid, state = rule["rule_uuid"], rule["is_enabled"]
        if type(rule_uuid) is not str or str(UUID(rule_uuid)) != rule_uuid:
            raise ValueError("Unsupported automation edit target")
        if not (type(state) is bool or type(state) is int and state in (0, 1)):
            raise ValueError("Unsupported automation edit state")
        enabled = bool(state)
        if definition.get("enabled") is not enabled:
            raise ValueError("Unsupported edit state change")
        if not all(type(key) is str for key in definition):
            raise TypeError("Unsupported rule snapshot key")
        fields = tuple((key, _plain_value(value)) for key, value in definition.items())
        return cls(rule_uuid, enabled, fields)


def edit_automation(operation, snapshot):
    try:
        # Automation has no expected_version argument. Domain owns time/calendar.
        result = operation(snapshot.rule_uuid, **dict(snapshot.fields))
        confirmed = False
        if isinstance(result, dict):
            enabled, version = result.get("is_enabled"), result.get("version")
            next_run = result.get("next_run_at")
            scheduled = (type(next_run) is datetime and next_run.tzinfo is None) if snapshot.enabled else next_run is None
            confirmed = (result.get("rule_uuid") == snapshot.rule_uuid
                         and (type(enabled) is bool or type(enabled) is int and enabled in (0, 1))
                         and bool(enabled) == snapshot.enabled
                         and type(version) is int and version > 0
                         and "next_run_at" in result and scheduled)
        return confirmed, EDIT_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "edit")
        return False, public_rule_error(error, "automation", "edit")


def _toggle_target(rule):
    rule_uuid, state = rule["rule_uuid"], rule["is_enabled"]
    if type(rule_uuid) is not str or str(UUID(rule_uuid)) != rule_uuid:
        raise ValueError("Unsupported rule toggle target")
    if not (type(state) is bool or type(state) is int and state in (0, 1)):
        raise ValueError("Unsupported rule toggle state")
    return rule_uuid, not bool(state)


@dataclass(frozen=True)
class AutomationToggleSnapshot:
    rule_uuid: str
    enabled: bool

    @classmethod
    def capture(cls, rule):
        return cls(*_toggle_target(rule))


@dataclass(frozen=True)
class SmartRuleToggleSnapshot:
    rule_uuid: str
    enabled: bool
    expected_version: int

    @classmethod
    def capture(cls, rule):
        rule_uuid, enabled = _toggle_target(rule)
        version = rule["version"]
        if type(version) is not int or version <= 0:
            raise ValueError("Unsupported rule toggle version")
        return cls(rule_uuid, enabled, version)


def _toggle_result(result, snapshot):
    if not isinstance(result, dict):
        return False
    enabled = result.get("is_enabled")
    return (result.get("rule_uuid") == snapshot.rule_uuid
            and (type(enabled) is bool or type(enabled) is int and enabled in (0, 1))
            and bool(enabled) == snapshot.enabled)


def toggle_automation(operation, snapshot):
    try:
        result = operation(snapshot.rule_uuid, snapshot.enabled)
        confirmed = False
        if _toggle_result(result, snapshot):
            version, next_run = result.get("version"), result.get("next_run_at")
            scheduled = (type(next_run) is datetime and next_run.tzinfo is None) if snapshot.enabled else next_run is None
            confirmed = (type(version) is int and version > 0
                         and "next_run_at" in result and scheduled)
        return confirmed, TOGGLE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "toggle")
        return False, public_rule_error(error, "automation", "toggle")


def toggle_smart_rule(operation, snapshot):
    try:
        result = operation(snapshot.rule_uuid, snapshot.enabled, expected_version=snapshot.expected_version)
        confirmed = False
        if _toggle_result(result, snapshot):
            version = result.get("version")
            # Service permits an idempotent no-op: version need not increase.
            confirmed = (type(version) is int
                         and version in (snapshot.expected_version, snapshot.expected_version + 1))
        return confirmed, TOGGLE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "smart_rules", "toggle")
        return False, public_rule_error(error, "smart_rules", "toggle")


@dataclass(frozen=True)
class AutomationDeleteSnapshot:
    rule_uuid: str

    @classmethod
    def capture(cls, rule):
        rule_uuid = rule["rule_uuid"]
        if type(rule_uuid) is not str or str(UUID(rule_uuid)) != rule_uuid:
            raise ValueError("Unsupported rule delete target")
        return cls(rule_uuid)


@dataclass(frozen=True)
class SmartRuleDeleteSnapshot:
    rule_uuid: str
    expected_version: int

    @classmethod
    def capture(cls, rule):
        rule_uuid = AutomationDeleteSnapshot.capture(rule).rule_uuid
        version = rule["version"]
        if type(version) is not int or version <= 0:
            raise ValueError("Unsupported rule delete version")
        return cls(rule_uuid, version)


def _deleted_result(result, snapshot):
    if not isinstance(result, dict):
        return False
    enabled, deleted_at = result.get("is_enabled"), result.get("deleted_at")
    return (result.get("rule_uuid") == snapshot.rule_uuid
            and (enabled is False or type(enabled) is int and enabled == 0)
            and type(deleted_at) is datetime and deleted_at.tzinfo is None)


def delete_automation(operation, snapshot):
    try:
        result = operation(snapshot.rule_uuid)
        confirmed = False
        if _deleted_result(result, snapshot):
            version = result.get("version")
            confirmed = (type(version) is int and version > 0
                         and "next_run_at" in result and result["next_run_at"] is None)
        return confirmed, DELETE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "delete")
        return False, public_rule_error(error, "automation", "delete")


def delete_smart_rule(operation, snapshot):
    try:
        result = operation(snapshot.rule_uuid, expected_version=snapshot.expected_version)
        confirmed = False
        if _deleted_result(result, snapshot):
            version = result.get("version")
            confirmed = type(version) is int and version == snapshot.expected_version + 1
        return confirmed, DELETE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "smart_rules", "delete")
        return False, public_rule_error(error, "smart_rules", "delete")


def _paused_automation(result):
    if not isinstance(result, dict):
        return False
    rule_uuid, enabled = result.get("rule_uuid"), result.get("is_enabled")
    return (isinstance(rule_uuid, str) and str(UUID(rule_uuid)) == rule_uuid.lower()
            and (enabled is False or type(enabled) is int and enabled == 0)
            and "next_run_at" in result and result["next_run_at"] is None)


def create_automation(operation, snapshot):
    try:
        result = operation(**dict(snapshot.fields))
        return _paused_automation(result), CREATE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "create")
        return False, public_rule_error(error, "automation", "create")


def duplicate_automation(operation, source_uuid):
    try:
        result = operation(source_uuid)
        confirmed = False
        if isinstance(result, dict):
            copied_uuid = result.get("rule_uuid")
            confirmed = (_paused_automation(result)
                         and UUID(copied_uuid) != UUID(source_uuid))
        return confirmed, UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "duplicate")
        return False, public_rule_error(error, "automation", "duplicate")


class RuleWriteLifecycle:
    def _init_rule_writes(self):
        self._rule_writer = BackgroundCall(self)
        self._rule_writer.finished.connect(self._rule_write_finished)
        self._rule_write_request = None
        self._rule_write_result = None
        self._rule_write_pending = False

    def _pending_rule_write(self):
        self._pending_rules(loading=True)
        verb = "Creando" if self._rule_write_request[1] in ("create", "smart_create") else "Duplicando"
        if self._rule_write_request[1] in ("smart_edit", "edit", "smart_toggle", "toggle"):
            verb = "Actualizando"
        if self._rule_write_request[1] in ("smart_delete", "delete"):
            verb = "Eliminando"
        noun = "regla inteligente" if self._rule_component == "smart_rules" else "automatización"
        self.refresh_button.setText(f"{verb}…")
        self._show_notice(f"{verb} {noun}… Cerrar la vista no cancela una operación aceptada.")

    def _start_rule_duplicate(self, operation, source_uuid):
        return self._start_rule_write("duplicate", lambda: duplicate_automation(operation, source_uuid))

    def _start_rule_creation(self, operation, snapshot):
        return self._start_rule_write("create", lambda: create_automation(operation, snapshot))

    def _start_smart_rule_creation(self, operation, snapshot):
        return self._start_rule_write("smart_create", lambda: create_smart_rule(operation, snapshot))

    def _start_smart_rule_edit(self, operation, snapshot):
        return self._start_rule_write("smart_edit", lambda: edit_smart_rule(operation, snapshot))

    def _start_rule_edit(self, operation, snapshot):
        return self._start_rule_write("edit", lambda: edit_automation(operation, snapshot))

    def _start_rule_toggle(self, operation, snapshot):
        return self._start_rule_write("toggle", lambda: toggle_automation(operation, snapshot))

    def _start_smart_rule_toggle(self, operation, snapshot):
        return self._start_rule_write("smart_toggle", lambda: toggle_smart_rule(operation, snapshot))

    def _start_rule_delete(self, operation, snapshot):
        return self._start_rule_write("delete", lambda: delete_automation(operation, snapshot))

    def _start_smart_rule_delete(self, operation, snapshot):
        return self._start_rule_write("smart_delete", lambda: delete_smart_rule(operation, snapshot))

    def _start_rule_write(self, kind, operation):
        if self._rule_write_pending or self._rule_writer.running:
            return False
        self._require_rule_context()
        request = (self._interaction_context, kind)
        self._rule_write_request = request
        self._rule_write_pending = True
        self._rule_write_result = None
        self._invalidate_rule_reads()
        self._pending_rule_write()
        try:
            accepted = self._rule_writer.start(
                operation,
                lambda result: self._rule_write_completed(request, result),
                lambda error: self._rule_write_failed(request, error),
            )
            if not accepted:
                self._rule_write_completed(request, (False, self._unconfirmed(kind)))
                self._rule_write_finished()
            return accepted
        except Exception as error:
            self._rule_write_failed(request, error)
            self._rule_write_finished()
            return False

    def _rule_write_context_current(self, context):
        try:
            self._require_rule_context(context)
            return True
        except RuleInteractionExpired:
            return False

    def _rule_write_completed(self, request, result):
        if self._rule_write_request is request and self._rule_write_context_current(request[0]):
            self._rule_write_result = (request[0], request[1], result)

    def _rule_write_failed(self, request, error):
        report_rule_failure(error, self._rule_component, request[1] + "_delivery")
        self._rule_write_completed(request, (False, self._unconfirmed(request[1])))

    @staticmethod
    def _unconfirmed(kind):
        if kind in ("smart_delete", "delete"):
            return DELETE_UNCONFIRMED
        if kind in ("smart_toggle", "toggle"):
            return TOGGLE_UNCONFIRMED
        if kind in ("smart_edit", "edit"):
            return EDIT_UNCONFIRMED
        return CREATE_UNCONFIRMED if kind in ("create", "smart_create") else UNCONFIRMED

    def _rule_write_finished(self):
        if self._rule_writer.running:
            return
        self._rule_write_request = None
        self._read_again = False
        if self._accept_reads:
            try:
                self.refresh_async()  # READ reconciliation, never replay the WRITE.
            except Exception as error:
                self._failed_rules(error)
                self._rule_write_read_completed(failed=True)
        else:
            self._rule_write_pending = False
            self._rule_write_result = None

    def _rule_write_read_completed(self, *, failed=False):
        if not self._rule_write_pending or self._rule_write_request is not None:
            return
        pending = self._rule_write_result
        self._rule_write_result = None
        self._rule_write_pending = False
        if pending is None or not self._rule_write_context_current(pending[0]):
            return
        confirmed, message = pending[2]
        if confirmed:
            message = "Creación confirmada como pausada." if pending[1] in ("create", "smart_create") else "Copia confirmada como pausada."
            if pending[1] in ("smart_edit", "edit"):
                message = "Edición confirmada."
            if pending[1] in ("smart_toggle", "toggle"):
                message = TOGGLE_CONFIRMED
            if pending[1] in ("smart_delete", "delete"):
                message = DELETE_CONFIRMED
        if failed:
            message += " No se pudo actualizar la lista. Pulsa Actualizar para consultar su estado."
        self._show_notice(message, error=not confirmed or failed)
