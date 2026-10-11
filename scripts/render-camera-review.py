"""Render camera UI with synthetic pixels/accounts; never connect a peer/API."""
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

if os.name == "nt" and os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QColor, QFontDatabase, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QDialog
from config.camera_api import CameraAPIConfig
from services.camera_session import CleanupTicket
from tests.test_visual_review import build_home
from views.camera_controller import CameraLoginDialog
from views.display import configure_high_dpi, center_on_available_screen
from views.theme import apply_application_theme


def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    configure_high_dpi()
    app = QApplication([])
    font_count = len(QFontDatabase().families())
    if not font_count:
        raise RuntimeError("No hay fuentes disponibles: el render no sirve como evidencia visual.")
    apply_application_theme(app)
    manifest = {"classification": "AUTOMATED_SYNTHETIC_UI_NO_MEDIA", "font_families": font_count, "renders": []}
    for admin in (True, False):
        role = "admin" if admin else "worker"
        with build_home(QSize(1536, 864), is_admin=admin) as home:
            controller = home.summary_widget.camera_controller
            controller.config = CameraAPIConfig("https://api.example.invalid/api/v1",
                "university-lab", "https://relay.example.invalid")
            controller.session = SimpleNamespace(
                principal=SimpleNamespace(email="api@example.invalid"),
                invalidate=lambda: CleanupTicket(None, None),
            )
            login = CameraLoginDialog(controller, home)
            login.show()
            center_on_available_screen(login)
            app.processEvents()
            login.grab().save(str(output / (role + "-camera-login.png")))
            login.close()
            login.deleteLater()
            image = QImage(1280, 720, QImage.Format_RGB888)
            image.fill(QColor("#334155"))
            painter = QPainter(image)
            painter.setPen(Qt.white)
            painter.drawText(image.rect(), Qt.AlignCenter, "Frame sintético · no es una cámara real")
            painter.end()
            controller._pixmap = QPixmap.fromImage(image)
            controller._paint()
            app.processEvents()
            home.grab().save(str(output / (role + "-camera-preview.png")))
            def capture(dialog):
                app.processEvents()
                dialog.grab().save(str(output / (role + "-camera-fullscreen.png")))
                dialog.reject()
                return QDialog.Rejected
            with patch.object(QDialog, "exec_", new=capture):
                home.summary_widget.show_camera_fullscreen()
            manifest["renders"].append({"role": role, "logical_size": [home.width(), home.height()],
                "device_pixel_ratio": home.devicePixelRatioF()})
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
