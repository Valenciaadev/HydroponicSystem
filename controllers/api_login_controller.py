"""Prepared API login presentation; the application owns the shared session.

This controller must outlive its form (QApplication parent by default). Its
BackgroundCalls keep the slots until network work and remote cleanup finish.
Main must include busy in its shutdown barrier when the API root is wired.
"""
from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_client import APIError, APIPrincipal
from services.api_login_attempt import APILoginAttempt
from views.background import BackgroundCall


class APILoginController(QObject):
    changed = pyqtSignal()
    authenticated = pyqtSignal(object)

    def __init__(self, session, parent=None):
        super().__init__(parent if parent is not None else QCoreApplication.instance())
        # Session/client initialization (including CA loading) belongs to the
        # application owner, off Qt. Never build a second session from the form.
        self.session = session
        self.config = session.api.config
        self.message = "Usa la misma cuenta que en Web y Mobile."
        self._generation = 0
        self._attempt = None
        self._reader = BackgroundCall(self)
        self._cleaner = BackgroundCall(self)
        self._reader.finished.connect(self.changed)
        self._cleaner.finished.connect(self.changed)

    @property
    def busy(self):
        return self._reader.running or self._cleaner.running

    def submit(self, email, password):
        if self.busy:
            return False
        if self.session.principal is not None:
            self.message = "Ya hay una sesión API iniciada."
            self.changed.emit()
            return False
        if (not isinstance(email, str) or not email.strip()
                or not isinstance(password, str) or not password):
            self.message = "Introduce tu correo y contraseña."
            self.changed.emit()
            return False
        self._generation += 1
        generation = self._generation
        session_generation = self.session.generation
        attempt = APILoginAttempt(self.session, session_generation, email.strip(), password)
        self._attempt = attempt
        self.message = "Iniciando sesión…"

        def ready(principal):
            self._attempt = None
            if generation != self._generation:
                return
            if (not isinstance(principal, APIPrincipal)
                    or self.session.generation != session_generation
                    or self.session.principal != principal):
                self.cancel()
                self.message = "No fue posible establecer la sesión API."
                self.changed.emit()
                return
            self.message = "Sesión API iniciada."
            self.changed.emit()
            if (generation == self._generation
                    and self.session.generation == session_generation
                    and self.session.principal == principal):
                self.authenticated.emit(principal)

        def failed(error):
            self._attempt = None
            if generation != self._generation:
                return
            code = error.code if isinstance(error, APIError) else "unavailable"
            self.message = {
                "unauthorized": "Correo o contraseña incorrectos, o sesión no válida.",
                "forbidden": "Tu cuenta no tiene acceso al sitio configurado.",
                "cancelled": "Inicio de sesión cancelado.",
            }.get(code, "No fue posible iniciar sesión de forma segura. Inténtalo de nuevo.")
            self.changed.emit()

        if not self._reader.start(attempt.run, ready, failed):
            attempt.cancel()
            self._attempt = None
            return False
        self.changed.emit()
        return True

    def cancel(self):
        """UI-safe logout/cancel; no network, waiting or claimed remote success."""
        self._generation += 1
        if self._attempt is not None:
            self._attempt.cancel()
        ticket = self.session.invalidate()
        self.message = "Inicio de sesión cancelado."
        if ticket.pair is not None:
            session = self.session
            # No new login is admitted until both slots finish. Repeated cancel
            # cannot produce another non-empty ticket from the detached session.
            def cleaned(ok):
                self.message = ("Sesión cerrada." if ok else
                                "Sesión cerrada en este equipo; cierre remoto no confirmado.")
                self.changed.emit()
            self._cleaner.start(lambda: session.cleanup(ticket), cleaned,
                                lambda error: cleaned(False))
        self.changed.emit()
