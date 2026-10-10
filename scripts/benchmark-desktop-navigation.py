"""UI-only benchmark with fake repositories; it does not measure real DB latency."""
import json
import os
import sys
from pathlib import Path
from time import perf_counter
from statistics import median

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt5.QtCore import QSize, QThreadPool
from PyQt5.QtWidgets import QApplication
from tests.test_visual_review import build_home
from views.display import configure_high_dpi
from views.theme import apply_application_theme


def main():
    configure_high_dpi()
    app = QApplication([])
    apply_application_theme(app)
    report = {"classification": "SYNTHETIC_UI_ONLY", "qt_platform": app.platformName(), "roles": {}}
    for admin in (False, True):
        samples = []
        with build_home(QSize(1536, 864), is_admin=admin) as home:
            for _ in range(3):
                for index in range(home.stacked_layout.count()):
                    start = perf_counter()
                    home.change_view(index)
                    app.processEvents()
                    samples.append(round((perf_counter() - start) * 1000, 2))
            QThreadPool.globalInstance().waitForDone(3000)
            app.processEvents()
        report["roles"]["administrator" if admin else "operator"] = {
            "samples_ms": samples, "median_ms": median(samples), "max_ms": max(samples)}
    result = json.dumps(report, ensure_ascii=False, indent=2)
    print(result)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()
