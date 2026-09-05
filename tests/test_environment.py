import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config.environment import load_project_environment


class EnvironmentLoadingTests(unittest.TestCase):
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
