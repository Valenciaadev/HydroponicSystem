"""Integration: only run via the official temporary-MariaDB verifier."""
import unittest
from uuid import uuid4
from models.repositories.user_repository import UserRepository
from services.profile_service import ProfileService


class ProfileRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repo = UserRepository()

    def create(self, role="operator"):
        return self.repo.create_user(first_name="Ana", paternal_last_name="Pérez",
            maternal_last_name="López", email=f"{uuid4()}@example.invalid", phone="123",
            password_hash="synthetic-test-hash", role_key=role)

    def test_update_preserves_authorization_surnames_and_password_for_both_roles(self):
        for role in ("administrator", "operator"):
            original = self.create(role)
            service = ProfileService(original, self.repo)
            row = service.update(first_name="María", email=f"{uuid4()}@example.invalid", phone="+52 999")
            saved = self.repo.get_by_id(original["id"])
            self.assertEqual(saved["name"], "María Pérez López")
            for key in ("role_key", "status_key", "password", "paternal_last_name", "maternal_last_name"):
                self.assertEqual(saved[key], original[key])
            self.assertEqual(saved["phone"], "+52 999")
            self.assertNotIn("password", row)

    def test_duplicate_email_rolls_back_all_fields(self):
        original, other = self.create(), self.create()
        with self.assertRaisesRegex(ValueError, "ya pertenece"):
            ProfileService(original, self.repo).update(first_name="Cambio", email=other["email"], phone="999")
        saved = self.repo.get_by_id(original["id"])
        for key in ("name", "email", "phone"):
            self.assertEqual(saved[key], original[key])

    def test_inactive_account_cannot_be_written_after_session_creation(self):
        original = self.create()
        service = ProfileService(original, self.repo)
        self.repo.deactivate_user(original["id"])
        with self.assertRaisesRegex(ValueError, "no está disponible"):
            service.update(first_name="Cambio", email=original["email"], phone="")
        self.assertEqual(self.repo.get_by_id(original["id"])["name"], original["name"])
