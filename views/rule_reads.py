"""UI-only ownership for rule-list reads; mutations stay in the domain service."""
import logging
from functools import wraps

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QDialog

from views.background import BackgroundCall
from views.rule_catalogs import RuleCatalogDialog
from views.rule_writes import RuleWriteLifecycle
from views.rule_errors import RuleInteractionExpired, public_rule_error, report_rule_failure
from views.ui_components import EmptyStateCard


LOGGER = logging.getLogger("hydrobox.rule_reads")


def rule_list_mutation(operation):
    """Guard interactions/reads; an accepted writer retains its independent slot."""
    @wraps(operation)
    def guarded(self, *args, **kwargs):
        if self._mutation_active or self._active_rule_dialog is not None or self._rule_write_pending:
            return
        try:
            context = self._capture_rule_context()
        except RuleInteractionExpired as error:
            self._notify_rule_context_expired(error)
            return
        self._mutation_active = True
        self._interaction_context = context
        self._interaction_expired = False
        try:
            self._invalidate_rule_reads()
            self._read_status = "idle"
            self._pending_rules(loading=False)
            return operation(self, *args, **kwargs)
        finally:
            self._mutation_active = False
            self._interaction_context = None
            # A cancelled/failed interaction also invalidated the old snapshot.
            # Reread current state, never retry the write or claim rollback.
            if self._defer_load and self._accept_reads and not self._interaction_expired:
                self._read_again = True
            if self._read_again and self._accept_reads and not self._reader.running:
                self.refresh_async()
    return guarded


class RuleReadLifecycle(RuleWriteLifecycle):
    """Shared QWidget hooks for AutomationView and SmartRuleView.

    Capture only a plain service query for the worker. Session IDs are checked
    on Qt for presentation ownership, not used as new DB authorization.
    """

    def _init_rule_reads(self, defer_load):
        self._defer_load = defer_load
        self._accept_reads = not defer_load
        self._read_generation = 0
        self._read_again = False
        self._read_status = "idle"
        self._read_owner = None
        self._mutation_active = False
        self._interaction_context = None
        self._interaction_expired = False
        self._interaction_epoch = 0
        self._active_rule_dialog = None
        self._history_dialog = None
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._rule_read_finished)
        self._init_rule_writes()
        self._editor_catalog_reader = BackgroundCall(self)
        self._editor_catalog_reader.finished.connect(self._editor_catalog_finished)
        self._editor_catalog_request = None
        self._execution_history_reader = BackgroundCall(self)
        self._execution_history_reader.finished.connect(self._execution_history_finished)
        self._execution_history_request = None
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.setInterval(15000)
        self._auto_refresh_timer.timeout.connect(self._poll_rules)

    def _invalidate_rule_reads(self):
        self._read_generation += 1
        self._read_again = False
        self._reader.cancel_delivery()
        if hasattr(self, "_last_refresh"):
            self._last_refresh = None

    def _pending_rules(self, *, loading):
        self._clear_rules()
        self.rules = []
        self._show_notice()
        self.refresh_button.setText("Cargando…" if loading else "Actualizar")
        self.refresh_button.setEnabled(not loading)
        if hasattr(self, "total_stat"):
            self.total_stat.value_label.setText("—")
            self.enabled_stat.value_label.setText("—")
            self.next_stat.value_label.setText("Pendiente de lectura")
        self.rules_layout.addWidget(EmptyStateCard(
            "Cargando reglas…" if loading else "Lectura pendiente",
            "La lista aparecerá al terminar la consulta." if loading else
            "La lista se consultará automáticamente mientras esta vista esté abierta.",
        ))

    def _owns_rule_read(self, generation, owner):
        if not self._accept_reads or generation != self._read_generation:
            return False
        try:
            matches = owner == self._user_id()
        except Exception:
            matches = False
        if not matches:
            self.stop_reads()
            self._accept_reads = self.isVisible()
            if self._accept_reads:
                self._auto_refresh_timer.start()
        return matches

    def _can_poll_rules(self):
        return (self._accept_reads and self.isVisible() and not self._mutation_active
                and self._active_rule_dialog is None and self._history_dialog is None
                and not self._rule_write_pending)

    def _poll_rules(self):
        if self._can_poll_rules() and not self._reader.running:
            self.refresh_async(background=True)

    def refresh_async(self, *, background=False):
        if not self._accept_reads:
            return
        if self._rule_write_request is not None:
            self._read_again = True
            self._pending_rule_write()
            return
        if self._mutation_active:
            self._read_again = True
            return
        if background:
            self._read_generation += 1
        else:
            self._invalidate_rule_reads()
            self._read_status = "loading"
            self._pending_rules(loading=True)
        if self._reader.running:
            self._read_again = True
            return
        try:
            owner = self._user_id()
            query = getattr(self.service, self._rule_query_name)
        except Exception as error:
            self._failed_rules(error)
            self._rule_write_read_completed(failed=True)
            return
        generation = self._read_generation
        if background and owner != self._read_owner:
            self._read_status = "loading"
            self._pending_rules(loading=True)
        self._read_owner = owner

        def loaded(rows):
            if background and not self._can_poll_rules():
                return
            if self._owns_rule_read(generation, owner):
                if background and self._read_status == "ready" and rows == self.rules:
                    return
                notice = ((self.notice.text(), self.notice.property("notice"))
                          if background and self._read_status == "ready"
                          and not self.notice.isHidden() else None)
                scroll = self.scroll.verticalScrollBar().value()
                self._loaded_rules(rows)
                if background and self._read_status == "ready":
                    self.scroll.widget().layout().activate()
                    self.scroll.verticalScrollBar().setValue(scroll)
                    if notice:
                        self._show_notice(notice[0], error=notice[1] == "error")
            self._rule_write_read_completed(failed=self._read_status == "error")

        def failed(error):
            if background and not self._can_poll_rules():
                return
            if self._owns_rule_read(generation, owner):
                self._failed_rules(error)
            self._rule_write_read_completed(failed=True)

        self._reader.start(query, loaded, failed)

    def _rule_read_finished(self):
        # Cancel delivery never cancels SQL or releases the slot early.
        if self._rule_write_request is not None:
            if self._accept_reads:
                self._pending_rule_write()
            return
        try:
            if self._read_again and self._accept_reads and not self._mutation_active:
                self.refresh_async()
        except Exception as error:
            self._failed_rules(error)

    def refresh(self):
        if self._defer_load:
            self.refresh_async()  # Includes post-mutation reads on actual Home.
            return
        self._invalidate_rule_reads()
        self._accept_reads = True
        self._read_status = "loading"
        self._pending_rules(loading=True)
        try:
            owner = self._user_id()
            query = getattr(self.service, self._rule_query_name)
        except Exception as error:
            self._failed_rules(error)
            return
        generation = self._read_generation
        self._read_owner = owner
        try:
            rows = query()
        except Exception as error:
            if self._owns_rule_read(generation, owner):
                self._failed_rules(error)
            return
        if self._owns_rule_read(generation, owner):
            self._loaded_rules(rows)

    def stop_reads(self):
        self._auto_refresh_timer.stop()
        self._accept_reads = False
        self._interaction_epoch += 1
        self._invalidate_rule_reads()
        self.cancel_editor_catalogs()
        self.cancel_execution_history()
        self._close_rule_dialogs()
        self._read_owner = None
        self._read_status = "idle"
        self._pending_rules(loading=False)

    def _capture_rule_context(self):
        try:
            owner = self._user_id()
        except Exception:
            raise RuleInteractionExpired() from None
        if not self._accept_reads or self._read_owner != owner:
            raise RuleInteractionExpired()
        return owner, self._interaction_epoch

    def _require_rule_context(self, context=None):
        context = context if context is not None else self._interaction_context
        if context is None:
            raise RuleInteractionExpired()
        try:
            current_owner = self._user_id()
        except Exception:
            raise RuleInteractionExpired() from None
        if (not self._accept_reads or context != (current_owner, self._interaction_epoch)):
            raise RuleInteractionExpired()
        return context[0]

    def _notify_rule_context_expired(self, error):
        report_rule_failure(error, self._rule_component, "session")
        self._interaction_expired = True
        self._invalidate_rule_reads()
        if self._accept_reads:
            self._read_status = "idle"
            self._pending_rules(loading=False)
            self._show_notice(public_rule_error(error, self._rule_component, "session"), error=True)

    def _cleanup_rule_dialog(self, dialog, *, delete=False):
        self.cancel_editor_catalogs(dialog)
        self.cancel_execution_history(dialog)
        # Independent actions: reject failure must not skip deferred destruction.
        try:
            dialog.reject()
        except Exception as error:
            LOGGER.warning("desktop.rules.cleanup.failed component=%s operation=reject exception_type=%s",
                           self._rule_component, type(error).__name__)
        if delete:
            try:
                dialog.deleteLater()
            except Exception as error:
                LOGGER.warning("desktop.rules.cleanup.failed component=%s operation=delete exception_type=%s",
                               self._rule_component, type(error).__name__)

    def _close_rule_dialogs(self):
        dialog = self._active_rule_dialog
        self._active_rule_dialog = None  # Detach before reject enters any Qt callbacks.
        if dialog is not None:
            self._cleanup_rule_dialog(dialog)

    def _make_rule_dialog(self, factory):
        children = set(self.findChildren(QDialog))
        try:
            return factory()
        except Exception:
            # Qt may retain a partially built dialog after its Python constructor fails.
            for dialog in set(self.findChildren(QDialog)) - children:
                self._cleanup_rule_dialog(dialog, delete=True)
            raise

    def _run_rule_dialog(self, dialog, context, definition=None):
        if self._active_rule_dialog is not None:
            self._cleanup_rule_dialog(dialog, delete=True)
            return None
        self._active_rule_dialog = dialog
        try:
            self._require_rule_context(context)
            result = dialog.exec_()
            if result == QDialog.Accepted and definition is not None:
                owner = self._require_rule_context(context)
                return definition(owner)
            return None
        finally:
            if self._active_rule_dialog is dialog:
                self._active_rule_dialog = None
            if self._history_dialog is dialog:
                self._history_dialog = None
            self._cleanup_rule_dialog(dialog, delete=True)

    def _run_rule_confirmation(self, execute, *args, **kwargs):
        observed = None

        def observe(dialog):
            nonlocal observed
            if dialog is not None:
                observed = dialog
                self._require_rule_context()
                self._active_rule_dialog = dialog
            else:
                if self._active_rule_dialog is observed:
                    self._active_rule_dialog = None
                if observed is not None:
                    self._cleanup_rule_dialog(observed, delete=True)
                    observed = None

        return execute(*args, **kwargs, dialog_observer=observe)

    def _load_editor_catalogs(self, query, context):
        if not self._defer_load:
            return query()  # Legacy constructor/refresh compatibility.
        dialog = self._make_rule_dialog(lambda: RuleCatalogDialog(self, query, context))
        return self._run_rule_dialog(dialog, context, lambda owner: dialog.catalogs)

    def cancel_editor_catalogs(self, dialog=None):
        request = self._editor_catalog_request
        if request is not None and (dialog is None or request[0] is dialog):
            self._editor_catalog_request = None
            self._editor_catalog_reader.cancel_delivery()  # Keep the SQL slot until finished.

    def request_editor_catalogs(self, dialog, query, context):
        self.cancel_editor_catalogs()
        self._editor_catalog_request = (dialog, query, context)
        self._start_editor_catalogs()

    def _catalog_request_is_current(self, request):
        if self._editor_catalog_request is not request:
            return False
        dialog, query, context = request
        if self._active_rule_dialog is not dialog:
            self.cancel_editor_catalogs(dialog)
            return False
        try:
            self._require_rule_context(context)
        except RuleInteractionExpired as error:
            self._notify_rule_context_expired(error)
            self._cleanup_rule_dialog(dialog)
            return False
        return True

    def _start_editor_catalogs(self):
        request = self._editor_catalog_request
        if request is None or self._editor_catalog_reader.running:
            return
        if not self._catalog_request_is_current(request):
            return
        dialog, query, context = request

        def loaded(value):
            if not self._catalog_request_is_current(request):
                return
            try:
                if (not isinstance(value, tuple) or len(value) != 2 or
                        any(not isinstance(rows, (list, tuple)) for rows in value)):
                    raise ValueError("Invalid catalog snapshot")
            except Exception as error:
                failed(error)
                return
            self.cancel_editor_catalogs(dialog)
            dialog.catalogs = value
            try:
                dialog.accept()
            except Exception as error:
                report_rule_failure(error, self._rule_component, "catalog")
                dialog.set_failed()

        def failed(error):
            if self._catalog_request_is_current(request):
                self.cancel_editor_catalogs(dialog)
                report_rule_failure(error, self._rule_component, "catalog")
                dialog.set_failed()

        self._editor_catalog_reader.start(query, loaded, failed)

    def _editor_catalog_finished(self):
        # Old delivery is cancelled; a reopened dialog may be waiting for its slot.
        try:
            self._start_editor_catalogs()
        except Exception as error:
            request = self._editor_catalog_request
            if request is not None and self._catalog_request_is_current(request):
                self.cancel_editor_catalogs(request[0])
                report_rule_failure(error, self._rule_component, "catalog")
                request[0].set_failed()

    def cancel_execution_history(self, dialog=None):
        request = self._execution_history_request
        if request is not None and (dialog is None or request[0] is dialog):
            self._execution_history_request = None
            self._execution_history_reader.cancel_delivery()

    def request_execution_history(self, dialog, query, context):
        self.cancel_execution_history()
        self._execution_history_request = (dialog, query, context)
        self._start_execution_history()

    def _history_request_is_current(self, request):
        if self._execution_history_request is not request:
            return False
        dialog, query, context = request
        if self._active_rule_dialog is not dialog:
            self.cancel_execution_history(dialog)
            return False
        try:
            self._require_rule_context(context)
        except RuleInteractionExpired as error:
            self._notify_rule_context_expired(error)
            if self._accept_reads:
                self._show_notice("La sesión o la vista cambió. Vuelve a abrir el historial.", error=True)
            self._cleanup_rule_dialog(dialog)
            return False
        return True

    def _start_execution_history(self):
        request = self._execution_history_request
        if request is None or self._execution_history_reader.running:
            return
        if not self._history_request_is_current(request):
            return
        dialog, query, context = request

        def loaded(rows):
            if not self._history_request_is_current(request):
                return
            self.cancel_execution_history(dialog)
            try:
                dialog.set_rows(rows)
            except Exception as error:
                report_rule_failure(error, self._rule_component, "history")
                dialog.set_failed()

        def failed(error):
            if self._history_request_is_current(request):
                self.cancel_execution_history(dialog)
                report_rule_failure(error, self._rule_component, "history")
                dialog.set_failed()

        self._execution_history_reader.start(query, loaded, failed)

    def _execution_history_finished(self):
        try:
            self._start_execution_history()
        except Exception as error:
            request = self._execution_history_request
            if request is not None and self._history_request_is_current(request):
                self.cancel_execution_history(request[0])
                report_rule_failure(error, self._rule_component, "history")
                request[0].set_failed()

    def _stop_rule_reads_safely(self):
        try:
            self.stop_reads()
        except Exception as error:
            LOGGER.warning("desktop.rules.cleanup.failed component=%s exception_type=%s",
                           self._rule_component, type(error).__name__)

    def showEvent(self, event):
        super().showEvent(event)
        self._accept_reads = True
        if self._read_status == "idle":
            self.refresh_async()
        self._auto_refresh_timer.start()

    def hideEvent(self, event):
        self._stop_rule_reads_safely()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_rule_reads_safely()
        super().closeEvent(event)
