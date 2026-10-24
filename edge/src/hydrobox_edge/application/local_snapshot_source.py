"""Read the existing owner store/link; never create another reader or timer."""

from __future__ import annotations

from ..domain.local_snapshot import ACTUATOR_KEYS, LocalSnapshot, project_local_snapshot
from ..domain.telemetry import SENSOR_UNITS
from ..ports.event_store import EventStore
from ..ports.local_snapshot import PhysicalReadEvidence
from .physical_session import PhysicalSession, SessionPhase


class EdgeLocalSnapshotSource:
    def __init__(self, *, store: EventStore, session: PhysicalSession,
                 physical: PhysicalReadEvidence, freshness_ms: int):
        if type(freshness_ms) is not int or freshness_ms < 1:
            raise ValueError("local freshness must be positive")
        self._store, self._session, self._physical = store, session, physical
        self._freshness_ms = freshness_ms

    def snapshot(self) -> LocalSnapshot:
        session = self._session
        return project_local_snapshot(
            now=session.clock.now_utc(), boot_id=session.boot_id, edge_session=session.edge_session,
            link_online=self._physical.ready and session.phase is SessionPhase.ACTIVE,
            telemetry={key: self._store.latest_telemetry(key) for key in SENSOR_UNITS},
            reported_states={key: self._store.reported_state(key) for key in ACTUATOR_KEYS},
            telemetry_freshness=self._physical.telemetry_freshness(),
            reported_freshness=self._physical.reported_state_freshness(),
            freshness_ms=self._freshness_ms,
        )
