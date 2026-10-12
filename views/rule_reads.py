"""UI-only ownership for rule-list reads; mutations stay in the domain service."""
import logging
from functools import wraps

from views.background import BackgroundCall
from views.ui_components import EmptyStateCard


LOGGER = logging.getLogger("hydrobox.rule_reads")


def rule_list_mutation(operation):
    """Invalidate pre-write reads, without retrying or moving the write to a worker."""
    @wraps(operation)
    def guarded(self, *args, **kwargs):
        if self._mutation_active:
            return
        self._mutation_active = True
        try:
            self._invalidate_rule_reads()
            self._read_status = "idle"
            self._pending_rules(loading=False)
            return operation(self, *args, **kwargs)
        finally:
            self._mutation_active = False
            # A cancelled/failed interaction also invalidated the old snapshot.
            # Reread current state, never retry the write or claim rollback.
            if self._defer_load and self._accept_reads:
                self._read_again = True
            if self._read_again and self._accept_reads and not self._reader.running:
                self.refresh_async()
    return guarded


class RuleReadLifecycle:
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
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._rule_read_finished)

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
            "Abre esta vista o pulsa Actualizar para consultar las reglas.",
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
            self._accept_reads = self.isVisible()  # Explicit retry on the current page.
        return matches

    def refresh_async(self):
        if not self._accept_reads:
            return
        if self._mutation_active:
            self._read_again = True
            return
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
            return
        generation = self._read_generation
        self._read_owner = owner

        def loaded(rows):
            if self._owns_rule_read(generation, owner):
                self._loaded_rules(rows)

        def failed(error):
            if self._owns_rule_read(generation, owner):
                self._failed_rules(error)

        self._reader.start(query, loaded, failed)

    def _rule_read_finished(self):
        # Cancel delivery never cancels SQL or releases the slot early.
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
        self._accept_reads = False
        self._invalidate_rule_reads()
        self._read_owner = None
        self._read_status = "idle"
        self._pending_rules(loading=False)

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

    def hideEvent(self, event):
        self._stop_rule_reads_safely()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_rule_reads_safely()
        super().closeEvent(event)
