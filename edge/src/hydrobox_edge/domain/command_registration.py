"""Explicit fact contract selection; every version keeps its closed shape."""
from collections.abc import Mapping
from . import local_command_registration as v1
from . import automation_registration as v2
from . import timed_automation_registration as v3

LOCAL_ORIGINS = v1.LOCAL_ORIGINS | {"automation"}
OUTBOX_TOPIC = v1.OUTBOX_TOPIC
registration_key = v1.registration_key


def contract_for(value: object):
    if isinstance(value, Mapping) and value.get("schema") == v3.SCHEMA:
        return v3
    # Unknown schemas take the strict v1 rejection path, never coercion/downgrade.
    return v2 if isinstance(value, Mapping) and value.get("schema") == v2.SCHEMA else v1


def intent_hash(value: object) -> str:
    return contract_for(value).intent_hash(value)


def validate_receipt(receipt: object, *, registration: object) -> None:
    contract_for(registration).validate_receipt(receipt, registration=registration)
