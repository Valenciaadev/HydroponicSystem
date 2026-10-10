"""Logical-screen helpers for responsive and HiDPI-aware Desktop views."""

from math import ceil

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QGuiApplication, QPixmap
from PyQt5.QtWidgets import QApplication


SCREEN_MARGIN = 24


def sharp_pixmap(path, height, widget=None):
    """Rasterize assets at physical density, keeping the requested logical size."""
    screen = widget.screen() if widget is not None else QGuiApplication.primaryScreen()
    ratio = screen.devicePixelRatio() if screen is not None else 1.0
    pixmap = QPixmap(path)
    if pixmap.isNull():
        return pixmap
    pixmap = pixmap.scaledToHeight(round(height * ratio), Qt.SmoothTransformation)
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def configure_high_dpi():
    """Opt in to Qt logical pixels before QApplication is constructed."""
    if QApplication.instance() is not None:
        return False

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    return True


def available_screen_size(widget=None, fallback=QSize(1366, 768)):
    """Return available screen geometry in Qt logical pixels."""
    screen = None
    if widget is not None:
        screen_getter = getattr(widget, "screen", None)
        if callable(screen_getter):
            screen = screen_getter()
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    return screen.availableGeometry().size() if screen is not None else fallback


def responsive_form_columns(field_count, screen_size):
    """Choose enough columns to keep a static form inside the visible screen."""
    if field_count <= 0:
        return 1

    usable_height = max(76, screen_size.height() - 190)
    rows_that_fit = max(1, usable_height // 90)
    required_columns = ceil(field_count / rows_that_fit)

    # At least ~145 logical pixels per field remains readable at the tightest
    # supported 1366x768 / 200 % combination.
    columns_that_fit = max(1, (screen_size.width() - 72) // 145)
    return max(1, min(field_count, required_columns, columns_that_fit))


def responsive_form_dialog_size(
    field_count,
    columns,
    screen_size,
    *,
    minimum_width=620,
):
    """Calculate a bounded dialog size for a non-scrolling labeled form."""
    rows = ceil(max(1, field_count) / max(1, columns))
    preferred_width = max(minimum_width, columns * 290 + 56)
    preferred_height = 158 + rows * 90
    return QSize(
        min(preferred_width, max(320, screen_size.width() - SCREEN_MARGIN * 2)),
        min(preferred_height, max(260, screen_size.height() - SCREEN_MARGIN * 2)),
    )


def center_on_available_screen(widget):
    """Center a top-level widget without assuming a particular desktop size."""
    parent = widget.parentWidget()
    screen = (parent.screen() if parent is not None else widget.screen()) or QGuiApplication.primaryScreen()
    if screen is None:
        return
    available = screen.availableGeometry()
    frame = widget.frameGeometry()
    frame.moveCenter(available.center())
    widget.move(frame.topLeft())
