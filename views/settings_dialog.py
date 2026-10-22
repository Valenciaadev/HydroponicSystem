"""Local appearance and session-bound own profile/password editing."""
from PyQt5 import sip
from PyQt5.QtCore import QSettings, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
    QFormLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QTabWidget, QVBoxLayout, QWidget)
from services.profile_service import ProfileService
from controllers.api_account_controller import APIAccountController
from services.api_accounts import APIAccount
from services.api_client import APIPrincipal
from views.background import BackgroundCall
from views.identity_errors import profile_failure_message, report_identity_failure
from views.title_bar import TitleBar
from views.theme import PALETTES, apply_application_theme, ui_preferences
from views.ui_components import configure_modal_window


class SettingsDialog(QDialog):
    profile_saved = pyqtSignal(object)
    authentication_required = pyqtSignal()  # Credential-free; the root owns normal login.

    def __init__(self, parent, session=None, *, account=None, profile_service=None,
                 api_controller=None):
        if api_controller is not None and (not isinstance(api_controller, APIAccountController)
                                          or profile_service is not None or account is not None):
            raise ValueError('API profile requires the shared account controller and no Core data/service.')
        super().__init__(parent)
        configure_modal_window(self)
        self.setWindowTitle("Preferencias")
        self.setMinimumWidth(560)
        self._service = profile_service
        self._writer = BackgroundCall(self)
        self._account_ready = False
        self._api_controller = api_controller
        self._api_context = self._profile_context() if api_controller is not None else None
        self._api_live = False
        self._api_account = self._api_intent = None
        self._api_notice = ''
        self._reauthentication_notice = ''
        self._profile_timer = QTimer(self)
        self._profile_timer.setInterval(15000)
        self._profile_timer.timeout.connect(self._poll_profile)
        root = QVBoxLayout(self)
        root.addWidget(TitleBar(self))
        title = QLabel("Preferencias")
        title.setProperty("uiRole", "pageTitle")
        root.addWidget(title)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        appearance = QWidget()
        body = QVBoxLayout(appearance)
        body.setContentsMargins(20, 16, 20, 20)
        body.setSpacing(16)
        self.tabs.addTab(appearance, "Apariencia")
        form = QFormLayout()
        form.setSpacing(14)
        self.font_size = QComboBox()
        for caption, value in (("Compacta", 90), ("Normal", 100), ("Grande", 110), ("Muy grande", 120)):
            self.font_size.addItem(caption, value)
        preferences = ui_preferences()
        self.font_size.setCurrentIndex(max(0, self.font_size.findData(preferences["font_percent"])))
        form.addRow("Tamaño de texto", self.font_size)
        self.palette_choice = QComboBox()
        for key, (caption, _) in PALETTES.items():
            self.palette_choice.addItem(caption, key)
        self.palette_choice.setCurrentIndex(max(0, self.palette_choice.findData(preferences.get("palette", "hydrobox"))))
        form.addRow("Paleta de colores", self.palette_choice)
        self.contrast = QCheckBox("Mayor contraste en textos y bordes")
        self.contrast.setChecked(preferences["contrast"])
        form.addRow("Contraste", self.contrast)
        body.addLayout(form)
        hint = QLabel("La apariencia se guarda en este equipo. La escala de las ventanas sigue la de tu sistema.")
        hint.setWordWrap(True)
        hint.setProperty("uiRole", "muted")
        body.addWidget(hint)
        self.save_button = QPushButton("Guardar preferencias y cerrar")
        self.save_button.setProperty("variant", "primary")
        self.save_button.clicked.connect(self.save_preferences)
        body.addWidget(self.save_button)
        profile = QWidget()
        self.tabs.addTab(profile, "Mi cuenta")
        account_layout = QVBoxLayout(profile)
        if api_controller is not None:
            self.account_pages = QStackedWidget()
            account_layout.addWidget(self.account_pages)
            details = QWidget()
            self.account_pages.addWidget(details)
            account_layout = QVBoxLayout(details)
        account_layout.setContentsMargins(20, 16, 20, 20)
        account_layout.setSpacing(14)
        user = session if isinstance(session, dict) else {}
        self.identity = QLabel({"administrator": "Administrador", "operator": "Trabajador"}.get(user.get("role_key"), "Sin usuario autenticado"))
        account_layout.addWidget(self.identity)
        profile_form = QFormLayout()
        profile_form.setSpacing(14)
        self.first_name, self.email, self.phone = QLineEdit(), QLineEdit(), QLineEdit()
        self.first_name.setMaxLength(80)
        if api_controller is not None:
            # Legacy API names are not split into guessed components. The field
            # edits first_name only when structured components actually exist.
            self.first_name.setMaxLength(255)
        self.email.setMaxLength(255)
        self.phone.setMaxLength(20)
        for caption, field in (("Nombre", self.first_name), ("Correo electrónico", self.email), ("Teléfono", self.phone)):
            field.setAccessibleName(caption)
            profile_form.addRow(caption, field)
        account_layout.addLayout(profile_form)
        note = QLabel("Se conservan tus apellidos, rol y contraseña. El correo se usará en tu próximo inicio de sesión. El teléfono es opcional.")
        note.setWordWrap(True)
        note.setProperty("uiRole", "muted")
        account_layout.addWidget(note)
        self.account_status = QLabel()
        self.account_status.setWordWrap(True)
        account_layout.addWidget(self.account_status)
        self.profile_button = QPushButton("Guardar mis datos")
        self.profile_button.setProperty("variant", "primary")
        self.profile_button.clicked.connect(self.save_profile)
        account_layout.addWidget(self.profile_button)
        if api_controller is not None:
            self.password_link = QPushButton('Cambiar mi contraseña…')
            self.password_link.clicked.connect(lambda: self._password_page(True))
            account_layout.addWidget(self.password_link)
            self._build_password_page()
        self.set_account(account or {})
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._apply_preferences)
        if api_controller is not None:
            api_controller.changed.connect(self._api_profile_changed)
            api_controller.completed.connect(self._api_profile_completed)

    def _enable_profile(self, enabled):
        for widget in (self.first_name, self.email, self.phone, self.profile_button):
            widget.setEnabled(enabled)

    def _build_password_page(self):
        page = QWidget()
        self.account_pages.addWidget(page)
        body = QVBoxLayout(page)
        body.setContentsMargins(20, 16, 20, 20)
        body.setSpacing(14)
        title = QLabel('Cambiar mi contraseña')
        title.setProperty('uiRole', 'sectionTitle')
        body.addWidget(title)
        form = QFormLayout()
        form.setSpacing(14)
        self.current_password, self.new_password, self.password_confirmation = QLineEdit(), QLineEdit(), QLineEdit()
        for caption, field, limit in (
                ('Contraseña actual', self.current_password, 4096),
                ('Nueva contraseña', self.new_password, 4096),
                ('Confirmar nueva contraseña', self.password_confirmation, 4096)):
            field.setEchoMode(QLineEdit.Password)
            field.setMaxLength(limit)
            field.setAccessibleName(caption)
            form.addRow(caption, field)
        body.addLayout(form)
        hint = QLabel('La nueva contraseña requiere al menos 8 caracteres y como máximo 72 bytes UTF-8. '
                      'No se guardarán cambios pendientes de tus datos. Después deberás iniciar sesión de nuevo; '
                      'si no se puede confirmar el resultado, el cambio no se repetirá automáticamente.')
        hint.setWordWrap(True)
        hint.setProperty('uiRole', 'muted')
        body.addWidget(hint)
        self.password_status = QLabel()
        self.password_status.setWordWrap(True)
        body.addWidget(self.password_status)
        self.password_button = QPushButton('Cambiar contraseña e iniciar sesión de nuevo')
        self.password_button.setProperty('variant', 'primary')
        self.password_button.clicked.connect(self._save_api_password)
        body.addWidget(self.password_button)
        self.password_back = QPushButton('Volver a mis datos')
        self.password_back.clicked.connect(lambda: self._password_page(False))
        body.addWidget(self.password_back)
        self._enable_password(False)

    def _clear_password(self):
        if self._api_controller is not None:
            for field in (self.current_password, self.new_password, self.password_confirmation):
                field.clear()
                field.setEchoMode(QLineEdit.Password)

    def _enable_password(self, enabled):
        for field in (self.current_password, self.new_password, self.password_confirmation, self.password_button):
            field.setEnabled(enabled)

    def _password_page(self, opened):
        if opened and (not self._owns_api_profile() or not self._account_ready or self._api_controller.busy):
            return
        self._clear_password()
        self.password_status.setText('')
        self.account_pages.setCurrentIndex(1 if opened else 0)

    def _save_api_password(self):
        if not self._owns_api_profile() or not self._account_ready:
            return
        controller, account = self._api_controller, self._api_account
        if not controller.can_submit('password') or self._api_intent is not None:
            return
        # Validate through the same consumer policy; do not normalize, hash,
        # persist or emit passwords through Qt. The attempt owns a private copy.
        from services.api_accounts import _password
        from services.api_client import APIError
        try:
            values = _password(dict(current_password=self.current_password.text(),
                                    password=self.new_password.text(),
                                    password_confirmation=self.password_confirmation.text()), True)
        except APIError:
            self.password_status.setText('Revisa la contraseña actual y la nueva contraseña: '
                                         '8 caracteres mínimo, 72 bytes UTF-8 máximo y confirmación idéntica.')
            return
        admitted = self._start_api_profile(lambda: controller.request_change_password(
            account.user_uuid, account.version, values))
        values.clear()
        if sip.isdeleted(self):
            return
        self._clear_password()
        if admitted:
            self.password_status.setText('Cambiando tu contraseña…')
        elif self._owns_api_profile():
            self.password_status.setText('El cambio no se envió. Vuelve a ingresar las contraseñas para intentarlo.')

    def set_account(self, account):
        if self._api_controller is not None:
            self._enable_profile(False)
            self.account_status.setText('Tu perfil se consultará al abrir este diálogo.')
            return  # A Core dict must never become an API identity.
        self._account_ready = bool(account.get("id")) and self._service is not None and not account.get("unavailable")
        self._enable_profile(self._account_ready)
        self.first_name.setText(str(account.get("first_name") or ""))
        self.email.setText(str(account.get("email") or ""))
        self.phone.setText(str(account.get("phone") or ""))
        if account.get("unavailable"):
            self.account_status.setText("No se pudieron consultar los datos de tu cuenta. Cierra y vuelve a abrir Preferencias para reintentar.")
        elif not self._account_ready:
            self.account_status.setText("Inicia sesión para editar tu cuenta.")
        else:
            self.account_status.setText("Los datos de tu cuenta se guardan con este botón, por separado de la apariencia.")

    def save_profile(self):
        if self._api_controller is not None:
            self._save_api_profile()
            return
        if not self._account_ready or self._writer.running:
            return
        try:
            fields = ProfileService.validate(self.first_name.text(), self.email.text(), self.phone.text())
        except ValueError as error:
            self.account_status.setText(str(error))
            return
        self._enable_profile(False)
        self.save_button.setEnabled(False)
        self.profile_button.setText("Guardando datos…")
        self.account_status.setText("Guardando tu perfil…")
        service = self._service
        self._writer.start(lambda: service.update(**fields), self._profile_saved, self._profile_failed)

    def _profile_saved(self, row):
        self.set_account(row)
        self.profile_button.setText("Guardar mis datos")
        self.save_button.setEnabled(True)
        self.account_status.setText("Tus datos se guardaron correctamente.")
        self.profile_saved.emit(row)

    def _profile_failed(self, error):
        report_identity_failure(error, "update_profile")
        self._enable_profile(True)
        self.profile_button.setText("Guardar mis datos")
        self.save_button.setEnabled(True)
        self.account_status.setText(profile_failure_message(error))

    def save_preferences(self):
        if not self.save_button.isEnabled():
            return
        self.save_button.setEnabled(False)
        self.save_button.setText("Aplicando cambios…")
        self._save_timer.start(50)

    def _apply_preferences(self):
        settings = QSettings("HydroBox", "DesktopAccessibility")
        settings.setValue("font_percent", self.font_size.currentData())
        settings.setValue("contrast", self.contrast.isChecked())
        settings.setValue("palette", self.palette_choice.currentData())
        settings.sync()
        if settings.status() == QSettings.AccessError or settings.status() == QSettings.FormatError:
            self.save_button.setText("Reintentar guardar preferencias")
            self.save_button.setEnabled(True)
            self.account_status.setText("No se pudo guardar la apariencia en este equipo.")
            self.tabs.setCurrentIndex(1)
            return
        apply_application_theme(QApplication.instance())
        self.accept()

    def reject(self):
        if not self._writer.running:
            super().reject()

    def showEvent(self, event):
        super().showEvent(event)
        if self._api_controller is not None:
            self._api_live = True
            self._poll_profile()
            self._profile_timer.start()
        # Font/palette polish can raise the form's minimum after Qt chose its
        # initial size. Recompute it before painting either tab's fields.
        page_width = max(480, self.tabs.width() - 4)
        heights = [self.tabs.widget(index).layout().totalHeightForWidth(page_width)
                   for index in range(self.tabs.count())]
        self.tabs.setMinimumHeight(max(heights) + self.tabs.tabBar().sizeHint().height() + 4)
        self.setMinimumHeight(self.layout().minimumSize().height())
        self.layout().activate()
        from views.display import center_on_available_screen
        center_on_available_screen(self)

    def closeEvent(self, event):
        if self._writer.running:
            event.ignore()
        else:
            super().closeEvent(event)

    def hideEvent(self, event):
        if self._api_controller is not None:
            self._api_live = False
            self._profile_timer.stop()
            if self._api_intent is not None and self._api_controller.intent is self._api_intent:
                self._api_controller.discard_presentation()
            self._api_intent = None
            self._clear_api_profile()
            self.account_pages.setCurrentIndex(0)
        super().hideEvent(event)

    def _profile_context(self):
        controller = self._api_controller
        session, service = controller.session, controller.service
        principal = session.principal
        if (not isinstance(principal, APIPrincipal) or not service._current(session.generation)
                or service.config.site_key not in principal.site_keys):
            return None
        return session.generation, principal.principal_uuid, session.api, service.config

    def _owns_api_profile(self):
        return (not sip.isdeleted(self) and self._api_live and self.isVisible() and self._api_context is not None
                and self._profile_context() == self._api_context
                and not self._api_controller.closing)

    def _password_detached_context(self):
        if sip.isdeleted(self) or not self._api_live or not self.isVisible():
            return False
        controller, context = self._api_controller, self._api_context
        session = controller.session
        return (not controller.closing and context is not None and session.principal is None
                and session.generation == context[0] + 1 and session.api is context[2]
                and controller.service.config == context[3] and session.api.config == context[3])

    def _clear_api_profile(self):
        self._api_account = None
        self._account_ready = False
        for field in (self.first_name, self.email, self.phone):
            field.clear()
        self.identity.setText('Sin usuario autenticado')
        self._enable_profile(False)
        self._clear_password()
        self._enable_password(False)
        self.password_link.setEnabled(False)
        self.password_button.setText('Cambiar contraseña e iniciar sesión de nuevo')
        self.profile_button.setText('Guardar mis datos')
        notice = (self._reauthentication_notice if self._password_detached_context() else '')
        notice = notice or 'Inicia sesión para consultar tu cuenta.'
        self.account_status.setText(notice)
        self.password_status.setText(notice)

    def _api_profile_changed(self):
        if sip.isdeleted(self) or not self._api_live:
            return
        if not self._owns_api_profile():
            self._clear_api_profile()
            return
        controller = self._api_controller
        if self._api_intent is not None and controller.intent is not self._api_intent:
            self._api_intent = None
            self._account_ready = False  # A discarded write may already have started.
        writing = self._api_intent is not None and self._api_intent.operation in ('profile', 'password')
        self._enable_profile(self._account_ready and not writing)
        self.profile_button.setEnabled(self._account_ready and controller.can_submit('profile'))
        self._enable_password(self._account_ready and controller.can_submit('password'))
        self.password_link.setEnabled(self._account_ready and controller.can_submit('password'))
        self.password_button.setText('Cambiando contraseña…' if writing and self._api_intent.operation == 'password'
                                     else 'Cambiar contraseña e iniciar sesión de nuevo')
        if self._api_intent is not None:
            self.profile_button.setText('Guardando datos…' if self._api_intent.operation == 'profile'
                                        else 'Guardar mis datos')

    def _start_api_profile(self, request):
        controller = self._api_controller
        if not self._owns_api_profile() or controller.busy or self._api_intent is not None:
            return False
        if not request():
            return False
        intent = controller.intent
        # A changed signal can close the dialog synchronously while admission
        # is returning. Drop queued work, but never abort a started mutation.
        # A fast password worker may detach before request() returns, ahead of
        # queued Qt delivery. Completion must still pass the owner's relogin checks.
        detached_password = (intent is not None and intent.operation == 'password'
                             and self._password_detached_context())
        if not self._owns_api_profile() and not detached_password:
            if intent is controller.intent:
                controller.discard_presentation()
            return False
        self._api_intent = intent
        self._api_profile_changed()
        return True

    def _poll_profile(self):
        if not self._owns_api_profile():
            if self._api_live:
                self._clear_api_profile()
            return
        controller = self._api_controller
        if self._start_api_profile(controller.request_profile) and self._api_account is None:
            self.account_status.setText('Consultando tu perfil…')

    def _save_api_profile(self):
        if not self._owns_api_profile() or not self._account_ready:
            return
        account = self._api_account
        name = self.first_name.text().strip()
        email, phone = self.email.text().strip(), self.phone.text().strip()
        if not name or len(name) > (80 if account.first_name is not None else 255):
            self.account_status.setText('Ingresa un nombre válido, sin exceder la longitud del campo.')
            return
        from controllers.auth_controller import is_valid_email
        if not is_valid_email(email):
            self.account_status.setText('Ingresa un correo electrónico válido.')
            return
        patch = {}
        for key, value, old in ((('first_name' if account.first_name is not None else 'name'),
                                name, account.first_name if account.first_name is not None else account.name),
                               ('email', email, account.email), ('phone', phone or None, account.phone)):
            if value != old:
                patch[key] = value
        if not patch:
            self.account_status.setText('No hay cambios para guardar.')
            return
        controller = self._api_controller
        if self._start_api_profile(lambda: controller.request_update_profile(account.user_uuid, account.version, patch)):
            self._api_notice = ''
            self.account_status.setText('Guardando tu perfil…')
        elif self._owns_api_profile() and not controller.busy:
            self.account_status.setText('Revisa los datos. El cambio no se envió.')

    def _api_profile_completed(self, outcome):
        controller, intent = self._api_controller, self._api_intent
        if (intent is None or controller.intent is not intent
                or controller.outcome is not outcome):
            return
        result = outcome.result
        session = controller.session
        if (intent.operation == 'password' and result is not None and result.reauthentication_required
                and self._password_detached_context() and outcome.session_generation == session.generation):
            self._api_intent = None
            self._reauthentication_notice = controller.message
            self._profile_timer.stop()
            self._clear_api_profile()
            self.authentication_required.emit()
            return  # A receiver may delete this form or begin normal login.
        if not self._owns_api_profile():
            return
        self._api_intent = None
        account, result = outcome.current, outcome.result
        if result is not None:
            self._api_notice = controller.message
            if intent.operation == 'password':
                self._clear_password()
                self.password_status.setText(controller.message)
        if isinstance(account, APIAccount) and account.user_uuid == self._api_context[1]:
            # Polling does not overwrite an unsaved draft or advance its version.
            # A conflict/read-back after an explicit save presents server truth,
            # never silently replays the old patch against a newer version.
            clean = self._api_account is None or not self._account_ready or not any(
                field.isModified() for field in (self.first_name, self.email, self.phone))
            if clean or result is not None and intent.operation == 'profile':
                self._api_account = account
                self._account_ready = True
                self.first_name.setMaxLength(80 if account.first_name is not None else 255)
                self.first_name.setText(account.first_name if account.first_name is not None else account.name)
                self.email.setText(account.email)
                self.phone.setText(account.phone or '')
                self.identity.setText({'administrator': 'Administrador', 'operator': 'Trabajador'}[account.role_key])
            self.account_status.setText(self._api_notice or 'Tu perfil se actualiza automáticamente. La apariencia se guarda solo en este equipo.')
            if result is not None and result.write_status == 'confirmed' and intent.operation == 'profile':
                self.profile_saved.emit(account)  # API DTO, never a Core numeric ID.
                if not self._owns_api_profile():
                    return  # A receiver can hide/delete the form or switch login.
        else:
            self.account_status.setText(self._api_notice or 'No se pudo consultar tu perfil. Se reintentará automáticamente mientras el diálogo esté abierto.')
            if result is not None:
                self._account_ready = False  # Do not reuse a version after an unobserved write.
        self.profile_button.setText('Guardar mis datos')
        # completed is delivered while the owner is still busy; changed after
        # worker completion will enable fields, not permit a reentrant write.
        self._api_profile_changed()
