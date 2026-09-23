import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config.environment import (
    default_user_environment_file,
    load_project_environment,
    resolve_environment_file,
)


class EnvironmentLoadingTests(unittest.TestCase):
    def test_explicit_environment_file_has_priority(self):
        with tempfile.TemporaryDirectory() as directory:
            project_root = Path(directory) / "checkout"
            project_root.mkdir()
            (project_root / ".env").write_text("LOCAL=1\n", encoding="utf-8")
            explicit = Path(directory) / "installed.env"

            resolved = resolve_environment_file(
                {"HYDROBOX_ENV_FILE": str(explicit)},
                project_root,
            )

            self.assertEqual(resolved, explicit)

    def test_checkout_environment_precedes_xdg_user_config(self):
        with tempfile.TemporaryDirectory() as directory:
            project_root = Path(directory) / "checkout"
            project_root.mkdir()
            local_file = project_root / ".env"
            local_file.touch()

            resolved = resolve_environment_file(
                {"XDG_CONFIG_HOME": str(Path(directory) / "config")},
                project_root,
            )

            self.assertEqual(resolved, local_file)

    def test_installed_environment_uses_xdg_config(self):
        with tempfile.TemporaryDirectory() as directory:
            config_home = Path(directory) / "config"
            resolved = resolve_environment_file(
                {"XDG_CONFIG_HOME": str(config_home)},
                Path(directory) / "installed-app",
            )

            self.assertEqual(resolved, config_home / "hydrobox" / "desktop.env")
            self.assertEqual(
                default_user_environment_file(
                    {"XDG_CONFIG_HOME": str(config_home)}
                ),
                resolved,
            )

    def test_process_environment_has_priority_over_dotenv(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text(
                "HYDROBOX_MODE=development\n"
                "HYDROBOX_CAMERA_ENABLED=1\n",
                encoding="utf-8",
            )

            with patch.dict(
                os.environ,
                {"HYDROBOX_MODE": "production"},
                clear=False,
            ):
                os.environ.pop("HYDROBOX_CAMERA_ENABLED", None)

                loaded = load_project_environment(env_file)

                self.assertTrue(loaded)
                self.assertEqual(os.environ["HYDROBOX_MODE"], "production")
                self.assertEqual(os.environ["HYDROBOX_CAMERA_ENABLED"], "1")


if __name__ == "__main__":
    unittest.main()
