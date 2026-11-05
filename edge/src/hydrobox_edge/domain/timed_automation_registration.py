"""Explicit v3 fact adapter; shared validation never changes v1/v2 shapes."""
from .automation_registration import (
    TIMED_SCHEMA as SCHEMA,
    validate_timed_registration as validate_registration,
    timed_intent_hash as intent_hash,
    validate_timed_receipt as validate_receipt,
)
