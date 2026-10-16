"""CI-04: the form assertion must work before and after global theme setup."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
FORM_CASE = (
    "tests.test_desktop_ux_regressions.DesktopUxRegressionTests."
    "test_long_desktop_forms_are_static_spaced_and_fully_sized"
)
THEME_CASE = (
    "tests.test_theme_compatibility.ThemeCompatibilityTests."
    "test_dose_metadata_and_registration_fields_retheme_existing_and_new_dialogs"
)


class VisualTestIsolationTests(unittest.TestCase):
    def test_form_assertion_before_and_after_application_theme_in_fresh_processes(self):
        with TemporaryDirectory(prefix="hydrobox-test-order-") as directory:
            environment = dict(os.environ)
            environment.update(
                HYDROBOX_ENV_FILE=str(Path(directory) / "absent.env"),
                HYDROBOX_MODE="development", HYDROBOX_CAMERA_ENABLED="0", MPLBACKEND="Agg",
            )
            environment.setdefault("QT_QPA_PLATFORM", "offscreen")
            for cases in ((FORM_CASE, THEME_CASE), (THEME_CASE, FORM_CASE)):
                with self.subTest(first=cases[0]):
                    completed = subprocess.run(
                        [sys.executable, "-X", "faulthandler", "-m", "unittest", "-q", *cases],
                        cwd=ROOT, env=environment, text=True, encoding="utf-8", errors="replace",
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60, check=False,
                    )
                    self.assertEqual(completed.returncode, 0, completed.stdout)
                    self.assertIn("Ran 2 tests", completed.stdout)


if __name__ == "__main__":
    unittest.main()
