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
    def test_palette_repolish_retains_widgets_during_reentrant_collection(self):
        # Qt walks native widget pointers when replacing its global stylesheet.
        # A Python callback must not collect another cyclic top-level widget in
        # the middle of that walk. Keep a crash in this probe out of the runner.
        probe = '''
import gc, weakref
from unittest.mock import patch
from PyQt5.QtCore import QObject, QEvent
from PyQt5.QtWidgets import QApplication, QWidget
from views.theme import apply_application_theme
app = QApplication([])
with patch('views.theme.ui_preferences', return_value={
        'font_percent': 100, 'contrast': False, 'palette': 'hydrobox'}):
    apply_application_theme(app)
gc.disable()
references, destroyed, callbacks = [], [], []
for index in range(30):
    widget = QWidget()
    widget.cycle = widget
    widget.setStyleSheet('background: black;')
    widget.show()
    widget.destroyed.connect(lambda: destroyed.append(True))
    references.append(weakref.ref(widget))
del widget
class Collector(QObject):
    def eventFilter(self, watched, event):
        if event.type() == QEvent.StyleChange:
            callbacks.append(True)
            gc.collect()
        return False
collector = Collector()
app.installEventFilter(collector)
try:
    with patch('views.theme.ui_preferences', return_value={
            'font_percent': 110, 'contrast': False, 'palette': 'grafito'}):
        apply_application_theme(app)
    assert callbacks, 'the native repolish did not exercise reentrant collection'
    assert not destroyed, 'a native widget died during global repolish'
finally:
    app.removeEventFilter(collector)
    gc.enable()
gc.collect()
assert all(reference() is None for reference in references), 'temporary retention leaked widgets'
print('repolish lifetime verified')
'''
        environment = {**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}
        completed = subprocess.run(
            [sys.executable, '-X', 'faulthandler', '-c', probe],
            cwd=ROOT, env=environment, text=True, encoding='utf-8', errors='replace',
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout)
        self.assertIn('repolish lifetime verified', completed.stdout)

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
