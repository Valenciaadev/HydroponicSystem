"""Accepted user writes run once outside Qt; the page owns presentation only."""
from dataclasses import dataclass, field
import logging

from config.logging_config import get_logger, log_event
from views.background import BackgroundCall


LOGGER = get_logger(__name__)
UNCONFIRMED = (
    "No se pudo confirmar la desactivación. Revisa la lista antes de volver a intentarlo. "
    "No se ha reintentado automáticamente."
)
EDIT_UNCONFIRMED = (
    "No se pudo confirmar la edición. Revisa la lista antes de volver a intentarlo. "
    "No se ha reintentado automáticamente."
)
REGISTRATION_UNCONFIRMED = (
    "No fue posible confirmar el registro. Revisa si el usuario ya existe "
    "antes de volver a intentarlo. No se ha reintentado automáticamente."
)


@dataclass(frozen=True)
class UserRegistrationSnapshot:
    first_name: str
    paternal_last_name: str
    maternal_last_name: str
    email: str = field(repr=False)
    phone: str = field(repr=False)
    password: str = field(repr=False)
    role_key: str


def persist_user_registration(operation, snapshot, password_hasher, public_error):
    try:
        password_hash = password_hasher(snapshot.password)
        result = operation(
            first_name=snapshot.first_name, paternal_last_name=snapshot.paternal_last_name,
            maternal_last_name=snapshot.maternal_last_name, email=snapshot.email,
            phone=snapshot.phone, password_hash=password_hash,
            role_key=snapshot.role_key, status_key="active",
        )
        # create_user commits before get_by_id. Neither its exception nor an
        # unexpected result proves rollback. Never return the account row to Qt.
        confirmed = (isinstance(result, dict)
                     and type(result.get("id")) is int and result["id"] > 0)
        return confirmed, REGISTRATION_UNCONFIRMED
    except Exception as error:
        log_event(LOGGER, logging.ERROR, "desktop.users.registration.failed",
                  component="user_management", operation="register",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        return False, public_error(error)


@dataclass(frozen=True)
class UserEditSnapshot:
    target_id: int
    first_name: str
    paternal_last_name: str
    maternal_last_name: str
    email: str = field(repr=False)
    password: str = field(repr=False)


def persist_user_edit(operation, snapshot, password_hasher, public_error):
    # Hash and SQL share the accepted worker. Never return the row (which can
    # contain account data) or a private exception through the Qt queue.
    try:
        password_hash = password_hasher(snapshot.password) if snapshot.password else None
        result = operation(
            snapshot.target_id, first_name=snapshot.first_name,
            paternal_last_name=snapshot.paternal_last_name,
            maternal_last_name=snapshot.maternal_last_name, email=snapshot.email,
            password_hash=password_hash,
        )
        # update_user commits then get_by_id; an absent/unexpected row or a
        # read-back exception is NOT proof of rollback and must not retry.
        confirmed = (isinstance(result, dict)
                     and type(result.get("id")) is int
                     and result["id"] == snapshot.target_id)
        return confirmed, EDIT_UNCONFIRMED
    except Exception as error:
        log_event(LOGGER, logging.ERROR, "desktop.users.edit.failed",
                  component="user_management", operation="update",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        return False, public_error(error, EDIT_UNCONFIRMED)


def persist_user_deactivation(operation, target_id, public_error):
    # Only plain ports/ID/functions enter this worker, never a QWidget/session getter.
    try:
        return operation(target_id) is True, UNCONFIRMED
    except Exception as error:
        log_event(LOGGER, logging.ERROR, "desktop.users.deactivation.failed",
                  component="user_management", operation="deactivate",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        return False, public_error(error, UNCONFIRMED)


class UserWriteLifecycle:
    def _init_user_writes(self):
        self._user_writer = BackgroundCall(self)
        self._user_writer.finished.connect(self._user_write_finished)
        self._user_write_request = None
        self._user_write_refresh = None
        self._user_write_pending = False

    def _show_user_write_busy(self):
        self.all_users = []
        self._users_owner = None
        self._load_status = "loading"
        self.clear_user_list()
        kind = self._user_write_request[1]
        verb = {"edit": "Guardando cambios", "register": "Registrando usuario"}.get(kind, "Desactivando usuario")
        self.load_notice.setText(f"{verb}… Cerrar el diálogo no cancela una operación aceptada.")
        self.load_notice.show()
        self.refresh_button.setText({"edit": "Guardando…", "register": "Registrando…"}.get(kind, "Desactivando…"))
        self.refresh_button.setEnabled(False)

    def _start_user_deactivation(self, interaction, target_id, operation, public_error):
        return self._start_user_write(
            interaction, "deactivate",
            lambda: persist_user_deactivation(operation, target_id, public_error),
        )

    def _start_user_edit(self, interaction, snapshot, operation, password_hasher, public_error):
        return self._start_user_write(
            interaction, "edit",
            lambda: persist_user_edit(operation, snapshot, password_hasher, public_error),
        )

    def _start_user_registration(self, interaction, snapshot, operation, password_hasher, public_error):
        return self._start_user_write(
            interaction, "register",
            lambda: persist_user_registration(operation, snapshot, password_hasher, public_error),
        )

    def _start_user_write(self, interaction, kind, operation):
        if self._user_write_pending or self._user_writer.running:
            return False
        if not interaction.current():
            interaction.expire()
            return False
        request = (interaction, kind)
        self._user_write_request = request
        self._user_write_refresh = None
        self._user_write_pending = True
        self._load_again = False
        self._reader.cancel_delivery()
        self._show_user_write_busy()
        try:
            # Dispatch is acceptance even if the pool has not started the callable.
            accepted = self._user_writer.start(
                operation,
                lambda result: self._user_write_completed(request, result),
                lambda error: self._user_write_failed(request, error),
            )
            if not accepted:
                self._user_write_completed(request, (False, self._unconfirmed(kind)))
                self._user_write_finished()
            return accepted
        except Exception as error:
            self._user_write_failed(request, error)
            self._user_write_finished()
            return False

    def _user_write_completed(self, request, result):
        if self._user_write_request is not request:
            return
        interaction, kind = request
        confirmed, message = result
        if interaction.current():
            self._user_write_refresh = (interaction, kind, confirmed, message)
            # The existing signal may request a READ. Keep it gated until finished.
            if confirmed and kind != "register":
                signal = interaction.root.data_updated if kind == "edit" else interaction.root.user_deleted
                signal.emit()
        else:
            self._user_write_refresh = None
        interaction.cancel()

    def _user_write_failed(self, request, error):
        log_event(LOGGER, logging.ERROR, "desktop.users.write.failed",
                  component="user_management", operation="dispatch_or_delivery",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        self._user_write_completed(request, (False, self._unconfirmed(request[1])))

    @staticmethod
    def _unconfirmed(kind):
        if kind == "register":
            return REGISTRATION_UNCONFIRMED
        return EDIT_UNCONFIRMED if kind == "edit" else UNCONFIRMED

    def _user_write_finished(self):
        if self._user_writer.running:
            return
        self._user_write_request = None
        self._load_again = False
        if self._accept_reads:
            self.load_data_async()  # Reconcile even ambiguity, never retry the WRITE.
        else:
            self._user_write_pending = False
            self._user_write_refresh = None

    def _user_write_read_completed(self, *, failed=False):
        if not self._user_write_pending or self._user_write_request is not None:
            return
        result = self._user_write_refresh
        self._user_write_refresh = None
        self._user_write_pending = False
        if result is None:
            return
        interaction, kind, confirmed, message = result
        if not interaction.page_current():
            return
        if confirmed:
            message = {"edit": "Edición confirmada.", "register": "Registro confirmado."}.get(kind, "Desactivación confirmada.")
        if failed:
            message += " No se pudo actualizar la lista. Pulsa Actualizar para consultar su estado."
        self.load_notice.setText(message)
        self.load_notice.show()
