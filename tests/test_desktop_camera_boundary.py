from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DesktopCameraBoundaryTests(unittest.TestCase):
    def test_summary_never_opens_a_physical_camera(self):
        source = (ROOT / "views" / "summary_view.py").read_text(encoding="utf-8")

        for forbidden in (
            "import cv2",
            "Picamera2",
            "VideoCapture",
            "nvarguscamerasrc",
            "/dev/video",
            "camera_capture",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIn("HydroBox no abre hardware desde Desktop", source)

    def test_desktop_runtime_and_package_do_not_expose_a_camera_toggle(self):
        paths = (
            ROOT / "config" / "runtime.py",
            ROOT / "packaging" / "linux" / "desktop.env.example",
            ROOT / "requirements" / "desktop.txt",
            ROOT / "requirements" / "linux-package.txt",
        )
        combined = "\n".join(path.read_text(encoding="utf-8") for path in paths)

        self.assertNotIn("HYDROBOX_CAMERA_ENABLED", combined)
        self.assertNotIn("opencv-python", combined)


if __name__ == "__main__":
    unittest.main()
