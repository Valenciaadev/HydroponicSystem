"""Qt-only lifetime guards, not repository authorization or SQL cancellation."""
from functools import wraps
from weakref import ref

from PyQt5 import sip
from PyQt5.QtWidgets import QDialog


class UserInteraction:
    def __init__(self, page, owner):
        self.page = ref(page)
        self.owner = owner
        self.epoch = page._user_interaction_epoch
        self.root = None
        self.active = True
        self.writing = False

    def page_current(self):
        page = self.page()
        try:
            return (page is not None and not sip.isdeleted(page)
                    and page._accept_reads
                    and self.epoch == page._user_interaction_epoch
                    and self.owner == page._current_user_id())
        except Exception:
            return False

    def current(self):
        return (self.active and self.page_current()
                and self.page()._user_interaction is self)

    def finish(self, *_):
        if not self.active:
            return
        self.active = False  # Detach before rejecting nested event loops.
        page = self.page()
        if page is not None and page._user_interaction is self:
            page._user_interaction = None
        if page is not None:
            closed = getattr(page, '_api_user_dialog_closed', None)
            if callable(closed) and getattr(page, '_api_controller', None) is not None:
                closed(self)
        if self.root is not None and not sip.isdeleted(self.root):
            for child in self.root.findChildren(QDialog):
                child.reject()

    def cancel(self):
        if not self.active:
            return
        self.finish()
        if self.root is not None and not sip.isdeleted(self.root):
            self.root.reject()

    def expire(self):
        page = self.page()
        if (page is not None and not sip.isdeleted(page)
                and page._user_interaction is self
                and self.epoch == page._user_interaction_epoch):
            page._reader.cancel_delivery()
            page._load_again = False
            page._users_owner = None
            page._load_status = "idle"
            page.all_users = []
            page.clear_user_list()
            page.load_notice.setText("La sesión o la vista cambió. Pulsa Actualizar antes de continuar.")
            page.load_notice.show()
        self.cancel()


def user_interaction_current(widget):
    interaction = getattr(widget, "_user_interaction", None)
    if interaction is None:  # Explicit standalone/bootstrap compatibility.
        return True
    if getattr(widget, "_user_dialog_closed", False):
        return False  # A cancelled child must not cancel a newer confirmation.
    if interaction.current():
        return True
    interaction.expire()
    return False


def user_dialog_write(operation):
    @wraps(operation)
    def guarded(self, _checked=False):
        # These no-argument actions are also connected to clicked(bool).
        interaction = getattr(self, "_user_interaction", None)
        if not user_interaction_current(self):
            return
        if interaction is None:
            return operation(self)
        if interaction.writing:
            return
        interaction.writing = True
        try:
            return operation(self)
        finally:
            interaction.writing = False
    return guarded


class UserInteractionDialog(QDialog):
    def __init__(self, parent=None, *, interaction=None):
        super().__init__(parent)
        self._user_interaction = interaction
        self._user_dialog_closed = False

    def hideEvent(self, event):
        self._user_dialog_closed = True
        interaction = self._user_interaction
        if interaction is not None and interaction.root is self:
            interaction.finish()  # A later show must not revive this intention.
        super().hideEvent(event)


class UserInteractionLifecycle:
    def _init_user_interactions(self):
        self._user_interaction_epoch = 0
        self._user_interaction = None
        self._users_owner = None

    def _stop_user_interactions(self):
        self._user_interaction_epoch += 1
        self._users_owner = None
        interaction = self._user_interaction
        if interaction is not None:
            interaction.cancel()

    def _open_user_dialog(self, factory):
        if getattr(self, "_user_write_pending", False):
            return None  # Includes reconciliation and a hidden/reopened page.
        if self._user_interaction is not None:
            return None  # One root and its confirmation chain at a time.
        try:
            owner = self._current_user_id()
        except Exception:
            owner = None
        if (owner is None or not self._accept_reads or self._load_status != "ready"
                or owner != self._users_owner):
            self.load_notice.setText("La sesión o la lista cambió. Pulsa Actualizar antes de continuar.")
            self.load_notice.show()
            return None
        interaction = UserInteraction(self, owner)
        self._user_interaction = interaction
        children = set(self.findChildren(QDialog))
        try:
            dialog = factory(interaction)
            interaction.root = dialog
            dialog.finished.connect(interaction.finish)
            dialog.finished.connect(dialog.deleteLater)
            return dialog
        except Exception:
            interaction.cancel()
            for dialog in set(self.findChildren(QDialog)) - children:
                dialog.reject()
                dialog.deleteLater()
            self.load_notice.setText("No se pudo abrir el formulario. Pulsa Actualizar e intenta de nuevo.")
            self.load_notice.show()
            return None
