"""Optional human API adapter for the existing Avisos panel, not a new UI root."""
from dataclasses import asdict
from datetime import datetime
from functools import partial

from PyQt5 import sip

from services.api_client import APIError, APIPrincipal


class APIAlertViewMixin:
    def _api_context(self):
        source = self._api_source
        generation = source.session.generation
        source._check(generation)
        principal = source.session.principal
        if not isinstance(principal, APIPrincipal):
            raise APIError('unauthorized')
        return generation, principal.principal_uuid, source.client, source.config

    def _api_owned(self):
        try:
            return (not sip.isdeleted(self) and self._accept_reads and self.isVisible()
                    and self._snapshot_user_id == self._api_context())
        except Exception:
            return False

    def _api_read_work(self, owner):
        # Capture widgets/cursors BEFORE queueing; the worker retains no view.
        selected = self.filter_combo.currentData()
        return partial(self._api_source.alerts, limit=100, cursor=self._api_cursor,
                       status_key=None if selected == 'all' else selected,
                       expected_generation=owner[0])

    def _api_load_page(self, page):
        rows = []
        for item in page.items:
            row = asdict(item)
            row['severity_key'] = row.pop('severity')
            # Existing formatter expects an aware datetime, not the UTC wire
            # string. Keep the DTO untouched and do not substitute the poll time.
            row['last_occurred_at'] = datetime.fromisoformat(item.last_occurred_at.replace('Z', '+00:00'))
            rows.append(row)
        self._api_page = page
        return rows

    def _api_filter_changed(self):
        self._api_cursor = None
        self._api_previous = []
        self._api_page = None
        self.refresh_async()

    def _api_move_page(self, forward):
        if (not self._api_owned() or self._reader.running or self._ack_pending
                or self._load_status != 'ready'):
            return
        if forward:
            if self._api_page is None or not self._api_page.has_more:
                return
            self._api_previous.append(self._api_cursor)
            self._api_cursor = self._api_page.next_cursor
        else:
            if not self._api_previous:
                return
            self._api_cursor = self._api_previous.pop()
        self._api_page = None
        self.refresh_async()

    def _api_sync_actions(self):
        if sip.isdeleted(self):
            return
        controller = self._api_controller
        busy = controller is not None and controller.busy
        self._ack_pending = busy
        owned = self._api_owned()
        ready = owned and self._load_status == 'ready' and not self._reader.running and not busy
        allowed = ready and controller is not None and controller.can_submit()
        for button in self.action_buttons.values():
            button.setEnabled(allowed and bool(button.property('reviewable')))
        self.filter_combo.setEnabled(not busy)
        self.refresh_button.setEnabled(not self._reader.running and not busy)
        self.previous_button.setEnabled(ready and bool(self._api_previous))
        self.next_button.setEnabled(ready and self._api_page is not None and self._api_page.has_more)
        if self._api_write_context is not None:
            if not owned or self._api_write_context != (self._snapshot_user_id, self._api_epoch):
                self._api_write_context = None
            elif controller.message:
                self._api_review_notice = controller.message
                self._show_notice(controller.message)

    def _api_controller_changed(self):
        self._api_sync_actions()
        self._api_read_finished()

    def _api_acknowledge(self, alert):
        controller = self._api_controller
        if (not self._api_owned() or self._load_status != 'ready'):
            self.refresh_async(background=True)
            return
        if (controller is None or not controller.can_submit() or self._reader.running
                or not any(row['alert_uuid'] == alert.get('alert_uuid') and row['status_key'] == 'open'
                           for row in self.alerts)):
            return
        self._api_write_context = self._snapshot_user_id, self._api_epoch
        if not controller.request_acknowledge(alert['alert_uuid']):
            self._api_write_context = None
        self._api_sync_actions()

    def _api_review_completed(self, result):
        if (self._api_owned() and self._api_write_context == (self._snapshot_user_id, self._api_epoch)):
            self._api_review_notice = self._api_controller.message
            self._load_again = True  # Only a READ, after result delivery releases the owner.

    def _api_read_finished(self):
        if sip.isdeleted(self) or self._reader.running:
            return
        if (self._load_again and self._accept_reads and self.isVisible()
                and (self._api_controller is None or not self._api_controller.busy)):
            self.refresh_async(background=True)
            return
        self.refresh_button.setText('Actualizar')
        self._api_sync_actions()
