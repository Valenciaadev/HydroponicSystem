"""CI-02: preview widgets must die while QApplication resources still exist."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
IMPORT_RENDERER = """
import importlib.util, sys
from PyQt5.QtWidgets import QApplication, QWidget
spec = importlib.util.spec_from_file_location('preview', 'scripts/render-desktop-ux.py')
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
app = QApplication([])
"""


class RendererLifecycleTests(unittest.TestCase):
    def run_isolated(self, body, output):
        environ = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "MPLBACKEND": "Agg",
                   "HYDROBOX_ENV_FILE": str(ROOT / "nonexistent-renderer-test.env")}
        result = subprocess.run([sys.executable, "-X", "faulthandler", "-c", IMPORT_RENDERER + body, str(output)],
            cwd=ROOT, env=environ, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_closed_preview_cycles_are_explicitly_destroyed_before_application_teardown(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-preview-test-") as folder:
            self.run_isolated("""
sys.argv = ['preview', sys.argv[1], 'responsive']
preview.render_previews(app)
assert len(app.topLevelWidgets()) > 0, 'close hides but does not destroy previews'
preview.dispose_previews(app)
assert not app.topLevelWidgets(), 'native widgets survived explicit teardown'
""", folder)
            self.assertEqual(len(list(Path(folder).glob("*.png"))), 8)
            self.assertTrue((Path(folder) / "responsive-matrix.json").exists())

    def test_failure_path_also_cleans_native_previews_without_bypassing_error(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-preview-test-") as folder:
            self.run_isolated("""
retained = []
def fail(application):
    widget = QWidget()
    retained.append(widget)
    widget.show()
    raise ValueError('synthetic rendering failure')
preview.render_previews = fail
try:
    preview.main()
except ValueError as error:
    assert str(error) == 'synthetic rendering failure'
else:
    raise AssertionError('rendering failure was swallowed')
assert not app.topLevelWidgets(), 'failure leaked previews'
""", folder)


if __name__ == "__main__":
    unittest.main()
