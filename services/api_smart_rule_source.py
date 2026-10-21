"""Worker-only reads for the existing Smart Rule list/editor; no cache or Core."""
from dataclasses import dataclass

from services.api_catalogs import APICatalogs
from services.api_client import APIError, APIPrincipal
from services.api_smart_rules import APISmartRules


@dataclass(frozen=True)
class APISmartRuleSnapshot:
    rules: tuple
    sensors: tuple
    actuators: tuple


class APISmartRuleSource:
    def __init__(self, session):
        self.session = session
        self.rules = APISmartRules(session)
        self.catalogs = APICatalogs(session)

    def context(self):
        generation = self.session.generation
        self.rules._check(generation)
        principal = self.session.principal
        if not isinstance(principal, APIPrincipal):
            raise APIError('unauthorized')
        return generation, principal.principal_uuid, self.rules.client, self.rules.config

    def editor_catalogs(self, *, expected_generation):
        self.rules._check(expected_generation)
        sensors = tuple(item for item in self.catalogs.sensors(expected_generation=expected_generation)
                        if item.is_active)
        actuators = tuple(item for item in self.catalogs.actuators(expected_generation=expected_generation)
                          if item.is_active and item.actuator_type in ('water_pump', 'light', 'fan'))
        self.rules._check(expected_generation)
        return sensors, actuators

    def snapshot(self, *, expected_generation):
        # Same complete-list UX as Automation. These are separately authorized
        # reads, not an atomic/global snapshot. No partial success or fixed cap.
        rows, seen, cursors, cursor = [], set(), set(), None
        while True:
            page = self.rules.rules(limit=100, cursor=cursor, expected_generation=expected_generation)
            for item in page.items:
                if item.rule_uuid in seen:
                    raise APIError('invalid_response')
                seen.add(item.rule_uuid)
                rows.append(item)
            if not page.has_more:
                break
            if not page.items or page.next_cursor in cursors:
                raise APIError('invalid_response')
            cursor = page.next_cursor
            cursors.add(cursor)
        sensors, actuators = self.editor_catalogs(expected_generation=expected_generation)
        self.rules._check(expected_generation)
        return APISmartRuleSnapshot(tuple(rows), sensors, actuators)
