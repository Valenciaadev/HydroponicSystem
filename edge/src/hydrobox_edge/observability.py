"""Safe local diagnostics derived from Edge health and durable metadata."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import re
from typing import Any

from .health import HealthMonitor
from .ports.event_store import EventStore


_AGGREGATE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:._-]{0,127}$")


def diagnostics_document(
    store: EventStore,
    health: HealthMonitor,
    *,
    site_id: str,
    device_id: str,
) -> Mapping[str, Any]:
    snapshot = health.snapshot()
    return {
        "status": "ok",
        "generated_at": _utc(snapshot.generated_at),
        "site_id": site_id,
        "device_id": device_id,
        "runtime": {
            "state": snapshot.state.value,
            "live": snapshot.live,
            "ready": snapshot.ready,
            "components": {
                name: {
                    "state": component.state.value,
                    "detail_code": component.detail_code,
                    "updated_at": _utc(component.updated_at),
                }
                for name, component in sorted(snapshot.components.items())
            },
        },
        "metrics": store.operational_metrics(),
    }


def trace_document(
    store: EventStore,
    aggregate_id: str,
    *,
    limit: int = 100,
) -> Mapping[str, Any]:
    if not isinstance(aggregate_id, str) or not _AGGREGATE_ID.fullmatch(aggregate_id):
        raise ValueError("aggregate_id has an invalid safe format")
    events = list(store.journal_events(aggregate_id=aggregate_id, limit=limit))
    return {
        "status": "ok",
        "aggregate_id": aggregate_id,
        "event_count": len(events),
        "events": [
            {
                "id": event["id"],
                "event_type": event["event_type"],
                "aggregate_id": event["aggregate_id"],
                "created_at": event["created_at"],
            }
            for event in events
        ],
    }


def _utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("health timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )
