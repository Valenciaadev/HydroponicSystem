"""Optional API binding for the existing users cards/forms; no Core identity."""
from PyQt5 import sip
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea

from controllers.auth_controller import is_valid_email
from services.api_accounts import APIAccount, _password, _patch
from services.api_client import APIError, APIPrincipal
from services.api_monitoring import APIPage
from views.display import available_screen_size
from views.ui_components import exec_message_box
from views.user_interactions import user_interaction_current


def _user_card(account):
    return dict(api_account=account, user_uuid=account.user_uuid,
                nombre=account.first_name if account.first_name is not None else account.name,
                apellido_paterno=(account.paternal_last_name or '') if account.first_name is not None else '',
                apellido_materno=(account.maternal_last_name or '') if account.first_name is not None else '', email=account.email,
                telefono=account.phone or '', status_key=account.status_key,
                tipo_usuario={'administrator': 'administrador', 'operator': 'trabajador'}[account.role_key])


class APIUsersViewMixin:
    def _init_api_users(self):
        self._api_request = self._api_page = self._api_cursor = None
        self._api_previous = []
        self._api_refresh_due = False
        self._api_notice = ''
        self._api_search_timer = QTimer(self)
        self._api_search_timer.setSingleShot(True)
        self._api_search_timer.setInterval(250)
        self._api_search_timer.timeout.connect(self._api_load_users)

    def _api_users_context(self):
        controller = self._api_controller
        session, service = controller.session, controller.service
        principal = session.principal
        if (controller.closing or not isinstance(principal, APIPrincipal)
                or not service._current(session.generation) or principal.role_key != 'administrator'
                or 'user:read' not in principal.scopes or service.config.site_key not in principal.site_keys):
            return None
        return session.generation, principal.principal_uuid, session.api, service.config

    def _api_users_owned(self, owner=None):
        return (not sip.isdeleted(self) and self._accept_reads and self.isVisible()
                and (owner if owner is not None else self._users_owner) is not None
                and (owner if owner is not None else self._users_owner) == self._api_users_context())

    def _api_manage_allowed(self):
        return (self._api_users_owned() and self._load_status == 'ready'
                and not self._user_write_pending
                and 'user:write' in self._api_controller.session.principal.scopes)

    def _api_target_allowed(self, user):
        target = user.get('api_account')
        return (self._api_manage_allowed() and isinstance(target, APIAccount)
                and target.user_uuid != self._users_owner[1]
                and any(row.get('api_account') is target for row in self.all_users))

    def _api_users_controls(self, layout):
        self.input_field.input_field.setMaxLength(100)
        actions = QHBoxLayout()
        self.api_page_label = QLabel('Una página de usuarios; sin total global.')
        self.api_previous_button, self.api_next_button = QPushButton('Anterior'), QPushButton('Siguiente')
        for button, forward in ((self.api_previous_button, False), (self.api_next_button, True)):
            button.setProperty('variant', 'outline')
            button.clicked.connect(lambda _checked=False, forward=forward: self._api_users_move(forward))
            button.setEnabled(False)
        actions.addWidget(self.api_page_label, 1)
        actions.addWidget(self.api_previous_button)
        actions.addWidget(self.api_next_button)
        layout.addLayout(actions)
        self.add_user_button.setEnabled(False)

    def _api_users_query(self):
        role = {1: 'administrator', 2: 'operator'}.get(self.role_filter_combo.currentIndex())
        text = self.input_field.input_field.text().strip()
        query = dict(limit=50, cursor=self._api_cursor, status_key='active')
        if text:
            query['q'] = text
        if role:
            query['role_key'] = role
        return query

    def _api_users_filter_changed(self):
        self._api_cursor, self._api_page, self._api_previous = None, None, []
        self._stop_user_interactions()
        self.all_users = []
        self._load_status = 'idle'
        self.clear_user_list()
        self._api_refresh_due = True
        self._api_search_timer.start()
        self._api_users_changed()

    def _api_users_move(self, forward):
        if (not self._api_users_owned() or self._api_controller.busy
                or self._user_interaction is not None or self._load_status != 'ready'):
            return
        if forward:
            if self._api_page is None or not self._api_page.has_more:
                return
            self._api_previous.append(self._api_cursor)
            self._api_cursor = self._api_page.next_cursor
        elif self._api_previous:
            self._api_cursor = self._api_previous.pop()
        else:
            return
        self._api_page = None
        self._api_load_users()

    def _api_load_users(self, *, background=False):
        if sip.isdeleted(self) or not self._accept_reads or not self.isVisible():
            return False
        owner, controller = self._api_users_context(), self._api_controller
        if owner is None:
            self._hide_api_users()
            self.load_notice.setText('Inicia sesión como administrador para consultar usuarios de este sitio.')
            self.load_notice.show()
            return False
        if self._users_owner is not None and owner != self._users_owner:
            self._hide_api_users()
        if controller.busy or self._api_request is not None or self._user_interaction is not None:
            self._api_refresh_due = True
            return False
        query = self._api_users_query()
        if not controller.request_accounts(**query):
            return False
        self._api_request = controller.intent, owner, query, None
        self._api_refresh_due = False
        if not self._api_users_owned(owner):
            self._hide_api_users()
            return False
        if not background:
            self.load_notice.setText(self._api_notice or 'Consultando usuarios…')
            self.load_notice.show()
        self._api_users_changed()
        return True

    def _api_users_changed(self):
        if sip.isdeleted(self):
            return
        controller = self._api_controller
        if self._accept_reads and self.isVisible() and self._users_owner is not None and not self._api_users_owned():
            self._hide_api_users()
        request = self._api_request
        if request is not None and controller.intent is not request[0]:
            self._api_request = None
            self._user_write_pending = False
            self._load_status = 'idle'
            self._api_refresh_due = True
        self.refresh_button.setText('Guardando…' if self._user_write_pending else 'Actualizar')
        self.refresh_button.setEnabled(not controller.busy)
        self.add_user_button.setEnabled(self._api_manage_allowed())
        self.input_field.input_field.setEnabled(not self._user_write_pending)
        self.role_filter_combo.setEnabled(not self._user_write_pending)
        ready = self._api_users_owned() and self._load_status == 'ready' and not controller.busy
        self.api_previous_button.setEnabled(ready and bool(self._api_previous))
        self.api_next_button.setEnabled(ready and self._api_page is not None and self._api_page.has_more)
        for button in self.findChildren(QPushButton):
            if button.objectName() in ('editButton', 'deleteButton'):
                button.setEnabled(self._api_manage_allowed())
        if (not controller.busy and self._api_refresh_due and self._accept_reads and self.isVisible()
                and self._user_interaction is None and not self._api_search_timer.isActive()):
            self._api_refresh_due = False
            QTimer.singleShot(0, self._api_load_users)

    def _api_users_completed(self, outcome):
        request, controller = self._api_request, self._api_controller
        if request is None or controller.intent is not request[0] or controller.outcome is not outcome:
            return
        self._api_request = None
        intent, owner, query, interaction = request
        self._user_write_pending = False
        if not self._api_users_owned(owner):
            return
        if outcome.result is not None:
            self._api_notice = controller.message
            self._api_refresh_due = True  # Refresh the CURRENT filters/cursor after owner READ-back.
            self._load_status = 'idle'
            self.load_notice.setText(self._api_notice)
            self.load_notice.show()
            if interaction is not None and interaction.current():
                root = interaction.root
                if outcome.result.write_status == 'confirmed' and intent.operation != 'create':
                    signal = root.user_deleted if intent.operation == 'deactivate' else root.data_updated
                    signal.emit()
                if not sip.isdeleted(self) and interaction.current():
                    root.accept() if outcome.result.write_status == 'confirmed' else interaction.cancel()
            self._api_users_changed()
            return
        if intent.operation != 'accounts':
            # A pre-dispatch failure is not success and must not strand a disabled form.
            self._api_notice = 'No se pudo confirmar el cambio. No se reintentó.'
            self._api_refresh_due = True
            if interaction is not None:
                interaction.cancel()
        elif query == self._api_users_query() and self._user_interaction is None:
            if isinstance(outcome.current, APIPage):
                scroll = self.list_scroll.verticalScrollBar().value()
                self._api_page = outcome.current
                self._users_owner, self._load_status = owner, 'ready'
                self.all_users = [_user_card(item) for item in outcome.current.items]
                self.clear_user_list()
                for row in self.all_users:
                    self.add_user_to_list(row)
                if not self.all_users:
                    self.show_no_results_message()
                count = len(self.all_users)
                self.api_page_label.setText(f'{count} usuario{"s" if count != 1 else ""} en esta página (máximo 50).')
                self.list_scroll.widget().layout().activate()
                self.list_scroll.verticalScrollBar().setValue(scroll)
            else:
                self._load_status = 'error'
                self._api_page = None
                self.all_users = []
                self.clear_user_list()
                self.api_page_label.setText('No se pudo consultar esta página.')
            message = self._api_notice
            if not isinstance(outcome.current, APIPage):
                message += ' No se pudieron consultar usuarios. Se reintentará automáticamente mientras esta vista esté abierta.'
            self.load_notice.setText(message)
            self.load_notice.setVisible(bool(message))
        else:
            self._api_refresh_due = True
        self._api_users_changed()

    def _hide_api_users(self):
        self._api_search_timer.stop()
        request, self._api_request = self._api_request, None
        self._user_write_pending = False
        self._api_refresh_due = False
        self._api_page = self._api_cursor = self._users_owner = None
        self._api_previous = []
        self._api_notice = ''
        self._stop_user_interactions()
        if request is not None and self._api_controller.intent is request[0]:
            self._api_controller.discard_presentation()
        self.all_users = []
        self._load_status = 'idle'
        self.clear_user_list()

    def _api_user_dialog_closed(self, interaction):
        if sip.isdeleted(self):
            return
        request = self._api_request
        if request is not None and request[3] is interaction:
            self._api_request = None
            self._user_write_pending = False
            self._load_status = 'idle'
            self._api_refresh_due = True
            self._api_notice = 'El diálogo se cerró; no se confirmó el resultado. No se repetirá la operación.'
            if self._api_controller.intent is request[0]:
                self._api_controller.discard_presentation()
        elif self._accept_reads and self.isVisible():
            self._api_refresh_due = True
            self._api_users_changed()

    @staticmethod
    def _api_form_status(dialog, message):
        if sip.isdeleted(dialog):
            return
        if not hasattr(dialog, '_api_status'):
            dialog._api_status = QLabel(dialog)
            dialog._api_status.setWordWrap(True)
            dialog.layout().addWidget(dialog._api_status)
        dialog._api_status.setText(message)
        if isinstance(dialog, QDialog) and dialog.height() < 260:
            # The reused 150px deactivation confirmation needs room for progress.
            dialog.layout().activate()
            dialog.setFixedHeight(max(220, dialog.layout().sizeHint().height()))

    def _api_submit_user(self, form, operation, request, target=None):
        interaction = form._user_interaction
        if not user_interaction_current(form) or interaction is None or not self._api_manage_allowed():
            return False
        if target is not None and not any(row.get('api_account') is target for row in self.all_users):
            return False
        if not self._api_controller.can_submit(operation):
            self._api_form_status(form, 'Hay una consulta en curso o no tienes permiso. No se envió el cambio.')
            return False
        if not request():
            self._api_form_status(form, 'Revisa los datos. No se envió el cambio.')
            return False
        intent = self._api_controller.intent
        if not self._api_users_owned() or not interaction.current() or sip.isdeleted(form):
            if self._api_controller.intent is intent:
                self._api_controller.discard_presentation()
            return False
        self._api_request = intent, self._users_owner, self._api_users_query(), interaction
        self._user_write_pending = True
        self._api_notice = ''
        password = getattr(form, 'password_input', None)
        if password is not None:
            password.input_field.clear()  # Also when the visibility toggle is on.
        for field in interaction.root.findChildren(QLineEdit):
            if field.echoMode() == QLineEdit.Password:
                field.clear()
            field.setEnabled(False)
        for combo in interaction.root.findChildren(QComboBox):
            combo.setEnabled(False)
        self._api_form_status(form, 'Guardando… Cerrar no cancela una petición ya iniciada.')
        self._api_users_changed()
        return True

    def _api_register_user(self, form):
        values = {key: getattr(form, attribute).input_field.text().strip() or None for key, attribute in (
            ('first_name', 'first_name_input'), ('paternal_last_name', 'paternal_last_name_input'),
            ('maternal_last_name', 'maternal_last_name_input'), ('phone', 'phone_input'), ('email', 'email_input'))}
        if not is_valid_email(values['email'] or ''):
            self._api_form_status(form, 'Ingresa un correo electrónico válido.')
            return
        values['role_key'] = form.fixed_role_key or {'administrador': 'administrator', 'trabajador': 'operator'}.get(form.role_combo.currentText().lower())
        values['password'] = values['password_confirmation'] = form.password_input.input_field.text()
        self._api_submit_user(form, 'create', lambda: self._api_controller.request_create(values))

    def _api_edit_patch(self, dialog):
        account = dialog.user['api_account']
        values = {}
        for key, field, old in (
            ('first_name' if account.first_name is not None else 'name', dialog.first_name_input.input_field,
             account.first_name if account.first_name is not None else account.name),
            ('email', dialog.email_input.input_field, account.email),
            ('paternal_last_name', dialog.paternal_last_name_input.input_field, account.paternal_last_name),
            ('maternal_last_name', dialog.maternal_last_name_input.input_field, account.maternal_last_name)):
            value = field.text().strip() or None
            if field.isEnabled() and value != old:
                values[key] = value
        if not is_valid_email(dialog.email_input.input_field.text().strip()):
            raise APIError('invalid_response')
        return _patch(values, True) if values else {}

    def _api_validate_edit(self, dialog):
        if not user_interaction_current(dialog) or self._user_write_pending:
            return
        try:
            patch = self._api_edit_patch(dialog)
        except APIError:
            self._api_form_status(dialog, 'Revisa nombre, correo y apellidos.')
            return
        if dialog.password_input.input_field.text():
            self._api_form_status(dialog, 'La contraseña se cambia por separado con «Cambiar contraseña».')
        elif patch:
            dialog.show_save_confirmation()
        else:
            self._api_form_status(dialog, 'No hay cambios de datos para guardar.')

    def _api_edit_user(self, dialog):
        try:
            patch = self._api_edit_patch(dialog)
        except APIError:
            return
        if not patch or dialog.password_input.input_field.text():
            return
        account = dialog.user['api_account']
        self._api_submit_user(dialog, 'update', lambda: self._api_controller.request_update(
            account.user_uuid, account.version, patch), account)

    def _api_deactivate_user(self, dialog):
        account = dialog.user['api_account']
        self._api_submit_user(dialog, 'deactivate', lambda: self._api_controller.request_deactivate(
            account.user_uuid, account.version), account)

    def _api_reset_user(self, dialog):
        if not user_interaction_current(dialog) or not self._api_manage_allowed():
            return
        try:
            if self._api_edit_patch(dialog):
                self._api_form_status(dialog, 'Guarda primero los cambios de datos; la contraseña es una operación separada.')
                return
        except APIError:
            return
        secret = dialog.password_input.input_field.text()
        try:
            _password(dict(password=secret, password_confirmation=secret))
        except APIError:
            self._api_form_status(dialog, 'Ingresa una contraseña válida: al menos 8 caracteres y hasta 72 bytes UTF-8.')
            return
        answer = exec_message_box(dialog, 'Cambiar contraseña de otra cuenta',
            'Se revocará el acceso de esa cuenta y deberá iniciar sesión con la nueva contraseña. ¿Continuar?',
            buttons=QMessageBox.Yes | QMessageBox.No, default_button=QMessageBox.No)
        if answer != QMessageBox.Yes or not user_interaction_current(dialog):
            return
        account = dialog.user['api_account']
        secret = dialog.password_input.input_field.text()  # Re-read after the confirmation loop.
        self._api_submit_user(dialog, 'reset', lambda: self._api_controller.request_reset_password(
            account.user_uuid, account.version, dict(password=secret, password_confirmation=secret)), account)

    def _api_configure_editor(self, dialog):
        account = dialog.user['api_account']
        dialog.layout().setContentsMargins(12, 8, 12, 12)
        dialog.first_name_input.input_field.setMaxLength(80 if account.first_name is not None else 255)
        for field in (dialog.paternal_last_name_input.input_field, dialog.maternal_last_name_input.input_field):
            field.setMaxLength(80)
            field.setEnabled(account.first_name is not None)
        dialog.email_input.input_field.setMaxLength(255)
        # Reuse the form in a scroll surface; the extra explicit password action
        # must not clip existing fields at larger font sizes.
        item = dialog.layout().takeAt(2)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        scroll.setWidget(item.widget())
        dialog.layout().insertWidget(2, scroll, 1)
        dialog.api_reset_button = QPushButton('Cambiar contraseña', dialog)
        dialog.api_reset_button.setProperty('variant', 'outline')
        dialog.api_reset_button.clicked.connect(lambda: self._api_reset_user(dialog))
        dialog.layout().addWidget(dialog.api_reset_button)
        self._api_form_status(dialog, 'Guardar modifica datos; Cambiar contraseña es una operación separada.')
        screen = available_screen_size(dialog)
        dialog.setFixedSize(min(560, screen.width() - 48), min(760, screen.height() - 48))
