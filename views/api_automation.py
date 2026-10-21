"""Optional API presentation on the existing Automation page and read lifecycle."""
from datetime import datetime, time, timezone
from functools import partial

from services.api_automation_source import APIAutomationSnapshot
from services.api_automations import _definition_fields
from services.api_client import APIError
from views.ui_components import EmptyStateCard
from views.rule_history import RuleExecutionHistoryDialog


def history_fields(item):
    action = item.action
    return dict(execution_uuid=item.execution_uuid, rule_uuid=item.rule_uuid,
                scheduled_for=datetime.fromisoformat(item.scheduled_for.replace('Z', '+00:00')),
                status_key=item.status_key, command_uuid=item.command_uuid,
                action_key=action.action_key, actuator_key=action.actuator_key,
                target_state=action.target_state, duration_seconds=action.duration_seconds,
                nutrient_name=action.nutrient_key, amount_ml=action.amount_ml)


def rule_fields(item, actuators=(), nutrients=()):
    action, schedule = item.action, item.schedule
    return dict(rule_uuid=item.rule_uuid, version=item.version, name=item.name,
                is_enabled=item.is_enabled, action_key=action.action_key, actuator_key=action.actuator_key,
                actuator_name=next((a.name for a in actuators if a.actuator_key == action.actuator_key), None),
                nutrient_key=action.nutrient_key,
                nutrient_name=next((n.name for n in nutrients if n.nutrient_key == action.nutrient_key), None),
                target_state=action.target_state, duration_seconds=action.duration_seconds,
                amount_ml=action.amount_ml, schedule_type=schedule.schedule_type,
                once_at_utc=(datetime.fromisoformat(schedule.once_at.replace('Z', '+00:00'))
                             if schedule.once_at else None),
                time_of_day=time.fromisoformat(schedule.time_of_day) if schedule.time_of_day else None,
                timezone_name=schedule.timezone_name, weekdays=list(schedule.iso_weekdays),
                misfire_grace_seconds=schedule.misfire_grace_seconds, next_run_at=item.next_run_at)


def definition_fields(flat, nutrients=None):
    kind = flat['action_key']
    action = {'action_key': kind, 'actuator_key': flat['actuator_key']}
    if kind == 'set_state':
        action['target_state'] = flat['target_state']
    elif kind == 'run_for':
        action['duration_seconds'] = flat['duration_seconds']
    elif kind == 'nutrient_dose':
        if nutrients is not None:  # Editor chooses a nutrient, not a pump.
            matches = [n for n in nutrients if n.nutrient_key == flat['nutrient_key']]
            if len(matches) != 1:
                raise APIError('invalid_response')
            action['actuator_key'] = matches[0].dosing_actuator_key
        # Duplication copies the selected API action verbatim; server validates
        # that its logical nutrient/pump association remains admissible.
        action.update(nutrient_key=flat['nutrient_key'], amount_ml=flat['amount_ml'])
    schedule = {'schedule_type': flat['schedule_type'], 'misfire_grace_seconds': flat['misfire_grace_seconds']}
    if flat['schedule_type'] == 'once':
        schedule['once_at'] = flat['once_at_utc'].replace(tzinfo=timezone.utc).isoformat().replace('+00:00', 'Z')
    else:
        schedule.update(time_of_day=flat['time_of_day'].isoformat(), timezone_name=flat['timezone_name'])
        if flat['schedule_type'] == 'weekdays':
            schedule['iso_weekdays'] = flat['weekdays']
    return _definition_fields({'name': flat['name'], 'action': action, 'schedule': schedule}, partial=False)


class APIAutomationViewMixin:
    _api_unavailable_title = 'Automatizaciones no disponibles'
    _api_read_notice = 'Datos consultados en la API. El listado no es una instantánea global atómica.'

    def _api_rows(self, snapshot):
        if not isinstance(snapshot, APIAutomationSnapshot):
            raise APIError('invalid_response')
        return [rule_fields(item, snapshot.actuators, snapshot.nutrients) for item in snapshot.rules]

    def _poll_rules(self):
        if self._api_source is not None and self._accept_reads:
            try:
                current = self._user_id()
            except Exception:
                current = None
            if self._read_owner is not None and current != self._read_owner:
                self.stop_reads()  # Also closes an open editor from the old account.
                self._accept_reads = self.isVisible()
                if self._accept_reads:
                    self._auto_refresh_timer.start()
                    self.refresh_async()
                return
            dialog = self._history_dialog
            if dialog is not None and dialog.isVisible():
                if not self._execution_history_reader.running:
                    dialog.request(background=True)
                return
        return super()._poll_rules()

    def _api_history_allowed(self):
        try:
            return (self._can_poll_rules() and self._read_status == 'ready'
                    and self._read_owner == self._api_source.context()
                    and (self._api_controller is None or not self._api_controller.busy))
        except Exception:
            return False

    def _show_api_history(self, rule, context):
        source, generation = self._api_source, context[0][0]
        key = rule['rule_uuid'] if rule else None

        def query():
            return tuple(history_fields(item) for item in source.history(
                rule_uuid=key, expected_generation=generation))

        # Only stable UUIDs identify historical rules; do not imply that their
        # present names/actions were stored in an old occurrence.
        dialog = self._make_rule_dialog(lambda: RuleExecutionHistoryDialog(
            self, query, context, {'rule_uuid': key} if key else None, api_mode=True))
        self._history_dialog = dialog
        self._run_rule_dialog(dialog, context)

    def refresh(self):
        if self._api_source is None:
            return super().refresh()
        return self.refresh_async()

    def refresh_async(self, *, background=False):
        if self._api_source is None:
            return super().refresh_async(background=background)
        if not self._accept_reads or not self.isVisible():
            return
        if self._mutation_active or (self._api_controller is not None and self._api_controller.busy):
            self._read_again = True
            return
        if self._reader.running:
            self._read_again = True
            return
        self._read_again = False  # Consume the coalesced READ even if identity capture fails.
        try:
            owner = self._user_id()
        except Exception as error:
            self._failed_rules(error)
            return
        if not background or owner != self._read_owner:
            self._read_status = 'loading'
            self._pending_rules(loading=True)
        self._read_generation += 1
        generation = self._read_generation
        self._read_owner, self._read_again = owner, False
        source = self._api_source

        def current():
            return (self._owns_rule_read(generation, owner) and not self._mutation_active
                    and (self._api_controller is None or not self._api_controller.busy))

        def loaded(snapshot):
            if not current():
                return
            try:
                scroll = self.scroll.verticalScrollBar().value()
                self._loaded_rules(self._api_rows(snapshot))
                if self._read_status != 'ready':
                    return  # Keep a render failure visible until the existing timer retries.
                self._show_notice(self._api_write_notice or self._api_read_notice)
                self.scroll.verticalScrollBar().setValue(scroll)
                self._sync_api_actions()
            except Exception as error:
                self._failed_rules(error)

        def failed(error):
            if current():
                self._failed_rules(error)
        self._reader.start(partial(source.snapshot, expected_generation=owner[0]), loaded, failed)
        self._sync_api_actions()

    def _failed_rules(self, error):
        if self._api_source is None:
            return super()._failed_rules(error)
        self._read_again = False
        self._read_status = 'error'
        self._clear_rules()
        self.rules = []
        for name in ('total_stat', 'enabled_stat', 'next_stat'):
            card = getattr(self, name, None)
            if card is not None:
                card.value_label.setText('—')
        self.refresh_button.setEnabled(True)
        self.refresh_button.setText('Actualizar')
        self.rules_layout.addWidget(EmptyStateCard(
            self._api_unavailable_title, 'Se volverá a consultar automáticamente.'))
        self._show_notice('No se pudo consultar la API; no se ha confirmado una lista vacía.', error=True)
        self._sync_api_actions()

    def stop_reads(self):
        if self._api_source is not None:
            self._api_write_context = None
            self._api_write_notice = ''
            if self._api_controller is not None:
                self._api_controller.discard_presentation()
        super().stop_reads()
        if self._api_source is not None:
            self._sync_api_actions()

    def _sync_api_actions(self):
        if self._api_source is None:
            return
        controller = self._api_controller
        try:
            owned = self._read_owner == self._api_source.context()
        except Exception:
            owned = False
        allowed = (self._accept_reads and self.isVisible() and self._read_status == 'ready'
                   and owned and controller is not None and controller.can_submit())
        self.create_button.setEnabled(allowed)
        history_allowed = hasattr(self, 'history_button') and self._api_history_allowed()
        if hasattr(self, 'history_button'):
            self.history_button.setEnabled(history_allowed)
        for button in self.rules_container.findChildren(type(self.create_button)):
            button.setEnabled(history_allowed if button.property('apiExecutionHistory') is True else
                              allowed and button.property('apiDefinitionWrite') is True)
        if controller is not None and self._api_write_context is not None:
            if self._api_write_context != (self._read_owner, self._interaction_epoch):
                self._api_write_context = None
            elif controller.message and self._read_status != 'error':
                self._api_write_notice = controller.message
                self._show_notice(controller.message)
        if (controller is not None and not controller.busy and self._read_again
                and self._accept_reads and not self._reader.running and not self._mutation_active):
            self.refresh_async(background=True)

    def _api_completed(self, result):
        try:
            current = self._api_write_context == (self._user_id(), self._interaction_epoch)
        except Exception:
            current = False
        if current and self._accept_reads:
            self._api_write_notice = self._api_controller.message
            self._read_again = True  # Only READ automatically; controller still owns delivery.

    def _api_unavailable(self):
        self._show_notice('Esta acción todavía no está disponible mediante la API.', error=True)
