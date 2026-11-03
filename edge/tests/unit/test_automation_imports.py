import json
from pathlib import Path
import subprocess
import sys
import unittest


class AutomationDependencyTests(unittest.TestCase):
    def test_minimal_peer_can_import_store_but_calendar_zones_still_require_pytz(self):
        edge = Path(__file__).resolve().parents[2]
        fixture = edge.parent / "protocol" / "automation" / "v1" / "golden_definitions.json"
        daily = json.loads(fixture.read_text(encoding="utf-8"))["definitions"][0]
        script = """
import json
import sys
sys.path.insert(0, sys.argv[1])
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.domain.automations import validate_definition
assert 'pytz' not in sys.modules
try:
    validate_definition(json.loads(sys.argv[2]))
except ModuleNotFoundError as error:
    assert error.name == 'pytz'
else:
    raise AssertionError('Calendar zone validation silently skipped its dependency')
print('minimal import and strict dependency passed')
"""
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-c", script, str(edge / "src"), json.dumps(daily)],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("minimal import and strict dependency passed", result.stdout)
