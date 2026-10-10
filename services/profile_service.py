"""Own Core account editing; identity always comes from the Desktop session."""
import re

from models.repositories.user_repository import UserRepository


class ProfileService:
    PUBLIC_FIELDS = ("id", "name", "first_name", "paternal_last_name", "maternal_last_name", "email", "phone")

    def __init__(self, session, repository=None):
        self.session = dict(session) if isinstance(session, dict) else {}
        self.repository = repository or UserRepository()

    def _user_id(self):
        if self.session.get("role_key") not in {"administrator", "operator"}:
            raise ValueError("Inicia sesión para editar tu cuenta.")
        return UserRepository._validate_user_id(self.session.get("id"))

    @staticmethod
    def validate(first_name, email, phone):
        first_name, email, phone = str(first_name or "").strip(), str(email or "").strip().lower(), str(phone or "").strip()
        if not first_name or len(first_name) > 80 or any(ord(c) < 32 for c in first_name):
            raise ValueError("El nombre es obligatorio y debe tener hasta 80 caracteres.")
        if len(email) > 255 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise ValueError("Ingresa un correo electrónico válido.")
        if len(phone) > 20 or not re.fullmatch(r"[+0-9() .-]*", phone):
            raise ValueError("El teléfono debe tener hasta 20 caracteres y usar números, espacios o + ( ) . -.")
        return {"first_name": first_name, "email": email, "phone": phone}

    def read(self):
        row = self.repository.get_by_id(self._user_id())
        if not row or row.get("status_key") != "active":
            raise ValueError("Tu cuenta no está disponible para editar.")
        return {key: row.get(key) for key in self.PUBLIC_FIELDS}

    def update(self, *, first_name, email, phone):
        user_id = self._user_id()
        fields = self.validate(first_name, email, phone)
        try:
            row = self.repository.update_own_profile(user_id, **fields)
        except Exception as error:
            if getattr(error, "errno", None) == 1062:
                raise ValueError("Ese correo electrónico ya pertenece a otra cuenta.") from error
            raise
        return {key: row.get(key) for key in self.PUBLIC_FIELDS}
