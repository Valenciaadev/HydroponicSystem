"""Worker reads for the existing Automation page; no scheduler/cache/Core."""
from dataclasses import dataclass

from services.api_automations import APIAutomations
from services.api_catalogs import APICatalogs
from services.api_client import APIError, APIPrincipal


@dataclass(frozen=True)
class APIAutomationSnapshot:
    rules: tuple
    actuators: tuple
    nutrients: tuple


class APIAutomationSource:
    def __init__(self, session):
        self.session = session
        self.rules = APIAutomations(session)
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
        actuators = tuple(item for item in self.catalogs.actuators(expected_generation=expected_generation)
                          if item.is_active)
        nutrients = self.catalogs.nutrients(expected_generation=expected_generation)
        pumps = {item.actuator_key for item in actuators if item.actuator_type == 'dosing_pump'}
        nutrients = tuple(item for item in nutrients if item.is_active and item.dosing_actuator_key in pumps)
        if len({item.dosing_actuator_key for item in nutrients}) != len(nutrients):
            raise APIError('invalid_response')  # Do not guess nutrient/pump associations.
        self.rules._check(expected_generation)
        return actuators, nutrients

    def snapshot(self, *, expected_generation):
        # Drain existing cursor pages off Qt, preserving the existing full-list
        # UX. This is not a fixed DB snapshot/global atomic count. No UI pager,
        # truncation or hidden partial-success on a later-page error.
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
            if not page.items:
                raise APIError('invalid_response')
            cursor = page.next_cursor
            if cursor in cursors:
                raise APIError('invalid_response')
            cursors.add(cursor)
        actuators, nutrients = self.editor_catalogs(expected_generation=expected_generation)
        self.rules._check(expected_generation)
        return APIAutomationSnapshot(tuple(rows), actuators, nutrients)

    def history(self, *, rule_uuid=None, expected_generation):
        # Preserve the existing modal's latest-200 window, not a global total.
        # Filter on the server, never discard another rule's first page locally.
        rows, seen, cursors, cursor = [], set(), set(), None
        while len(rows) < 200:
            page = self.rules.history(rule_uuid=rule_uuid, limit=min(100, 200 - len(rows)),
                                      cursor=cursor, expected_generation=expected_generation)
            for item in page.items:
                if item.execution_uuid in seen:
                    raise APIError('invalid_response')
                seen.add(item.execution_uuid)
                rows.append(item)
            if not page.has_more:
                break
            if not page.items or page.next_cursor in cursors:
                raise APIError('invalid_response')
            cursor = page.next_cursor
            cursors.add(cursor)
        self.rules._check(expected_generation)
        return tuple(rows)
