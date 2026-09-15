"""Run the explicit Edge-Web Sync v1 reconciliation harness."""

from pathlib import Path
import os
import sys
import unittest


DESKTOP_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DESKTOP_ROOT))
sys.path.insert(0, str(DESKTOP_ROOT / "edge" / "src"))
os.environ["HYDROBOX_SYNC_CROSS_REPO_INTEGRATION"] = "1"

suite = unittest.defaultTestLoader.loadTestsFromName(
    "edge.tests.integration.test_sync_web_harness"
)
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
