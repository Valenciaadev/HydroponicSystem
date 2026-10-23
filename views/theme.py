"""Shared visual language for the HydroBox Desktop application."""

import re

from PyQt5.QtCore import QObject, QEvent, QSettings, Qt, QLocale
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QDialog, QWidget, QScrollArea, QPushButton, QFrame, QLabel


COLORS = {
    "background": "#171522",
    "surface": "#211E31",
    "surface_alt": "#29253D",
    "surface_hover": "#312C49",
    "border": "#403A59",
    "primary": "#60D4B8",
    "primary_hover": "#7BE2C9",
    "primary_pressed": "#49BFA4",
    "text": "#F5F3FA",
    "muted": "#AAA5BA",
    "selection": "#546A7B",
    "success": "#4ADE80",
    "warning": "#FBBF24",
    "danger": "#FB7185",
    "info": "#60A5FA",
}

# Only presentation tokens vary. Warning/danger/success keep their meanings.
PALETTES = {
    "hydrobox": ("HydroBox", {}),
    "oceano": ("Océano", {"background": "#101B2B", "surface": "#19283D",
        "surface_alt": "#23354E", "surface_hover": "#2E4562", "border": "#4A6381",
        "primary": "#83B8FF", "primary_hover": "#A9CFFF", "primary_pressed": "#639BE5",
        "muted": "#B0BFD3", "selection": "#355579"}),
    "grafito": ("Grafito", {"background": "#181A1E", "surface": "#24272D",
        "surface_alt": "#30353D", "surface_hover": "#3B424B", "border": "#59636F",
        "primary": "#EEC078", "primary_hover": "#F5D6A0", "primary_pressed": "#D8A55D",
        "muted": "#B8BEC8", "selection": "#575148"}),
}


def palette_colors(preferences):
    key = preferences.get("palette", "hydrobox")
    return {**COLORS, **PALETTES.get(key, PALETTES["hydrobox"])[1]}


APP_STYLESHEET = f"""
QWidget {{
    color: {COLORS['text']};
    font-family: "Segoe UI", "Noto Sans", sans-serif;
    font-size: 14px;
}}

QDialog, QMainWindow, QMessageBox {{
    background-color: {COLORS['background']};
}}

QDialog#HydroBoxMessageDialog {{
    border: 1px solid white;
    border-radius: 0;
}}

QToolTip {{
    color: {COLORS['text']};
    background-color: {COLORS['surface_alt']};
    border: 1px solid {COLORS['primary']};
    padding: 7px;
    border-radius: 6px;
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
QDateTimeEdit, QTimeEdit {{
    min-height: 38px;
    padding: 0 11px;
    color: {COLORS['text']};
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    selection-background-color: {COLORS['primary']};
    selection-color: #111018;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateTimeEdit:focus, QTimeEdit:focus {{
    border: 1px solid {COLORS['primary']};
}}

QComboBox::drop-down {{
    border: none;
    width: 32px;
    subcontrol-origin: padding;
    subcontrol-position: top right;
}}

QComboBox::down-arrow {{
    image: url(assets/icons/arrow-down.svg);
    width: 12px;
    height: 12px;
}}

QComboBox QAbstractItemView {{
    color: {COLORS['text']};
    background-color: {COLORS['surface_alt']};
    border: 1px solid {COLORS['border']};
    selection-background-color: {COLORS['primary']};
    selection-color: #111018;
}}

QCheckBox {{
    spacing: 7px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border: 1px solid {COLORS['border']};
    border-radius: 5px;
    background: {COLORS['surface']};
}}

QCheckBox::indicator:checked {{
    background: {COLORS['primary']};
    border-color: {COLORS['primary']};
}}

QPushButton {{
    min-height: 36px;
    padding: 0 15px;
    color: {COLORS['text']};
    background-color: {COLORS['surface_alt']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {COLORS['surface_hover']};
    border-color: #5A5277;
}}

QPushButton:pressed {{
    background-color: {COLORS['surface']};
}}

QPushButton[variant="primary"] {{
    color: #111018;
    background-color: {COLORS['primary']};
    border-color: {COLORS['primary']};
}}

QPushButton#AutomationToggleButton {{
    color: #FFFFFF;
}}

QPushButton[variant="primary"]:hover {{
    background-color: {COLORS['primary_hover']};
}}

QPushButton[variant="primary"]:pressed {{
    background-color: {COLORS['primary_pressed']};
}}

QPushButton[variant="danger"] {{
    color: {COLORS['danger']};
    background-color: transparent;
    border-color: #71384A;
}}

QPushButton[variant="ghost"] {{
    background-color: transparent;
    border-color: transparent;
}}

QPushButton[variant="ghost"]:hover {{
    background-color: {COLORS['surface_hover']};
    border-color: {COLORS['border']};
}}

QPushButton[variant="outline"] {{
    color: {COLORS['text']};
    background-color: transparent;
    border: 1px solid #69627F;
}}

QPushButton[variant="outline"]:hover {{
    background-color: {COLORS['surface_hover']};
    border-color: {COLORS['primary']};
}}

QPushButton:disabled {{
    color: #777286;
    background-color: #242130;
    border-color: #353044;
}}

QScrollArea {{
    background: transparent;
    border: none;
}}

QTabWidget::pane {{ border: 1px solid {COLORS['border']}; background: {COLORS['surface']}; }}
QTabBar::tab {{ background: {COLORS['surface_alt']}; color: {COLORS['text']}; padding: 10px 16px; }}
QTabBar::tab:selected {{ border-bottom: 2px solid {COLORS['primary']}; }}
QTabBar::tab:hover {{ background: {COLORS['surface_hover']}; }}

QWidget[scrollSurface="true"] {{ background: transparent; }}

QScrollBar:vertical {{
    width: 10px;
    margin: 2px;
    background: transparent;
}}

QScrollBar::handle:vertical {{
    min-height: 28px;
    background: #514A69;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{ background: {COLORS['primary']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 8px; background: transparent; margin: 0; }}
QScrollBar::handle:horizontal {{ min-width: 28px; background: #514A69; border-radius: 4px; }}
QScrollBar::handle:horizontal:hover {{ background: {COLORS['primary']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-origin: border; subcontrol-position: top right; width: 26px;
    background: {COLORS['surface_alt']}; border-left: 1px solid {COLORS['border']};
}}
QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right; width: 26px;
    background: {COLORS['surface_alt']}; border-left: 1px solid {COLORS['border']};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {{
    image: url(assets/icons/arrow-up.svg); width: 12px; height: 12px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url(assets/icons/arrow-down.svg); width: 12px; height: 12px;
}}
QCalendarWidget QWidget {{ background: {COLORS['surface']}; color: {COLORS['text']}; }}
QCalendarWidget QToolButton {{ color: {COLORS['text']}; background: {COLORS['surface_alt']}; padding: 6px; }}
QCalendarWidget QAbstractItemView {{
    selection-background-color: {COLORS['primary']}; selection-color: #111018;
    background: {COLORS['surface']}; color: {COLORS['text']};
}}

QTableWidget {{
    color: {COLORS['text']};
    background-color: {COLORS['surface']};
    alternate-background-color: {COLORS['surface_alt']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
    gridline-color: {COLORS['border']};
    selection-background-color: #315E58;
}}

QHeaderView::section {{
    color: #111018;
    background-color: {COLORS['primary']};
    padding: 8px;
    border: none;
    font-weight: 700;
}}

QFrame[uiCard="true"] {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 14px;
}}

QFrame[uiCard="true"] QLabel {{
    background: transparent;
}}

QLabel[uiRole="muted"] {{
    color: {COLORS['muted']};
}}

QLabel[uiRole="sectionTitle"] {{
    color: {COLORS['text']};
    font-size: 17px;
    font-weight: 700;
}}

QLabel[uiRole="pageTitle"] {{
    color: {COLORS['text']};
    font-size: 28px;
    font-weight: 700;
}}

QLabel[status="enabled"] {{
    color: {COLORS['success']};
    background-color: #183C2B;
    border-radius: 10px;
    padding: 4px 9px;
    font-weight: 700;
}}

QLabel[status="disabled"] {{
    color: {COLORS['muted']};
    background-color: #312D40;
    border-radius: 10px;
    padding: 4px 9px;
    font-weight: 700;
}}

QLabel[notice="info"] {{
    color: #CFE3FF;
    background-color: #1E304A;
    border: 1px solid #355A84;
    border-radius: 10px;
    padding: 10px 12px;
}}

QLabel[notice="error"] {{
    color: #FFD6DE;
    background-color: #482331;
    border: 1px solid #71384A;
    border-radius: 10px;
    padding: 10px 12px;
}}

QFrame#OperationalStatusBanner {{
    background-color: {COLORS['surface_alt']};
    border: 1px solid {COLORS['border']};
    border-radius: 12px;
}}

QFrame#OperationalStatusBanner[operationalState="online"] {{
    border-color: #2F7A59;
}}

QFrame#OperationalStatusBanner[operationalState="offline"] {{
    border-color: #8A3C4D;
}}

QFrame#OperationalStatusBanner[operationalState="stale"] {{
    border-color: #8A6A22;
}}

QLabel#OperationalStatusBadge {{
    padding: 5px 10px;
    border-radius: 9px;
    font-weight: 700;
}}

QLabel#OperationalStatusBadge[operationalState="unknown"] {{
    color: {COLORS['muted']};
    background-color: #312D40;
}}

QLabel#OperationalStatusBadge[operationalState="online"] {{
    color: {COLORS['success']};
    background-color: #183C2B;
}}

QLabel#OperationalStatusBadge[operationalState="offline"] {{
    color: #FFD6DE;
    background-color: #482331;
}}

QLabel#OperationalStatusBadge[operationalState="stale"] {{
    color: {COLORS['warning']};
    background-color: #3D3218;
}}

QLabel[operationalTone="muted"] {{ color: {COLORS['muted']}; }}
QLabel[operationalTone="info"] {{ color: {COLORS['info']}; }}
QLabel[operationalTone="success"] {{ color: {COLORS['success']}; }}
QLabel[operationalTone="warning"] {{ color: {COLORS['warning']}; }}
QLabel[operationalTone="danger"] {{ color: {COLORS['danger']}; }}

QMessageBox QLabel {{
    color: {COLORS['text']};
    min-width: 260px;
}}

QPushButton[automationAction="true"]:hover {{
    border: 2px solid #7BE2C9;
}}

QPushButton[automationAction="true"]:pressed {{
    border: 2px solid #49BFA4;
}}
"""


def ui_preferences():
    settings = QSettings("HydroBox", "DesktopAccessibility")
    try:
        font_percent = int(settings.value("font_percent", 100))
    except (TypeError, ValueError):
        font_percent = 100
    palette = str(settings.value("palette", "hydrobox"))
    return {"font_percent": max(90, min(font_percent, 120)),
            "palette": palette if palette in PALETTES else "hydrobox",
            "contrast": settings.value("contrast", False, type=bool)}


def _adapt_stylesheet(style, preferences):
    colors = palette_colors(preferences)
    # Legacy views now share the same surface tokens, including local sheets.
    surfaces = {"#28243c": "surface", "#27243a": "surface",
                "#1e1b2e": "background", "#1e1e2e": "background",
                "#1f2232": "surface_alt", "#1e2233": "surface_alt",
                "#2b2642": "surface_alt", "#2b2e3f": "surface_hover",
                "#2c3e50": "surface_alt", "#7fd1b9": "primary",
                "#2a3a4a": "selection", "#30eace": "primary",
                "#25c9b0": "primary_hover", "#a0f0e5": "muted"}
    tokens = {COLORS[key].lower(): key for key in ("background", "surface", "surface_alt",
              "surface_hover", "border", "primary", "primary_hover", "primary_pressed", "muted", "text", "selection")}
    tokens.update(surfaces)
    style = re.sub(r"#[0-9a-fA-F]{6}",
                   lambda m: colors[tokens[m.group().lower()]] if m.group().lower() in tokens else m.group(), style)
    scale = preferences["font_percent"] / 100
    style = re.sub(r"font-size:\s*(\d+)px", lambda m: f"font-size: {round(int(m[1]) * scale)}px", style)
    if preferences["contrast"]:
        style = style.replace(colors["muted"], "#E4E0ED").replace(colors["border"], "#AAA5BA")
    return style


class ThemeFilter(QObject):
    """Normalize dynamically built views and keep top-level dialogs distinct."""

    def __init__(self, parent):
        super().__init__(parent)
        self.preferences = ui_preferences()
        self._sequence = 0
        self._styling = False

    def style_widget(self, widget, *, force=False):
        if isinstance(widget, QScrollArea):
            # setWidget enables autofill again; also revisit after it is shown.
            for surface in (widget.viewport(), widget.widget()):
                if surface is not None:
                    surface.setAutoFillBackground(False)
                    if not surface.property("scrollSurface"):
                        surface.setProperty("scrollSurface", True)
                        surface.style().unpolish(surface)
                        surface.style().polish(surface)
        if widget.property("themeNormalized") and not force:
            return
        original = widget.property("themeOriginalStyle")
        if original is None or (force and widget.styleSheet() != widget.property("themeAppliedStyle")):
            original = widget.styleSheet()
            widget.setProperty("themeOriginalStyle", original)
        style = _adapt_stylesheet(original, self.preferences)
        colors = palette_colors(self.preferences)
        if not widget.objectName():
            self._sequence += 1
            widget.setObjectName(f"HydroBoxStyled{self._sequence}")
        selector = f"#{widget.objectName()}"
        # A bare widget sheet also paints every descendant. Scope it to the
        # owner so labels remain transparent and borders outline one window.
        if style.strip() and "{" not in style:
            style = f"{selector} {{ {style} }}"
        if isinstance(widget, QFrame) and not isinstance(widget, QLabel):
            # QLabel inherits QFrame. A plain QFrame rule on a card must not
            # paint the card's gradient/border on its labels or nested frames.
            style = re.sub(r"(?<![\w#])QFrame\s*\{", f"QFrame{selector} {{", style)
        if isinstance(widget, QDialog) and widget.isWindow():
            style += f"\nQDialog{selector} {{ background-color: {colors['background']}; border: 1px solid white; border-radius: 0; }}"
        if (isinstance(widget, QPushButton) and widget.objectName() != "TitleBarWindowButton"
                and not widget.property("cameraPreview")):
            primary = widget.property("variant") == "primary"
            # View-local legacy rules outrank the application sheet. Resolve
            # explicit variants on the button itself, including disabled state.
            if widget.property("variant") in ("outline", "primary"):
                background = colors["primary"] if primary else "transparent"
                foreground = "#111018" if primary else colors["text"]
                if widget.objectName() == "AutomationToggleButton":
                    foreground = "#FFFFFF"
                style += (f"\nQPushButton{selector} {{ background-color: {background}; color: {foreground}; border: 1px solid {colors['primary']}; border-radius: 8px; }}"
                          f"\nQPushButton{selector}:pressed {{ background-color: {colors['primary_pressed'] if primary else colors['surface']}; }}"
                          f"\nQPushButton{selector}:disabled {{ background-color: {colors['surface_alt']}; color: {colors['muted']}; border-color: {colors['border']}; }}")
            hover = colors["primary_hover"] if primary else colors["surface_hover"]
            border = colors["danger"] if widget.property("variant") == "danger" else colors["primary"]
            style += (f"\nQPushButton{selector}:hover {{ background-color: {hover}; border: 1px solid {border}; }}"
                      f"\nQPushButton{selector}:pressed {{ border: 1px solid white; }}"
                      f"\nQPushButton{selector}:disabled:hover {{ background-color: {colors['surface_alt']}; border: 1px solid {colors['muted']}; }}")
        if isinstance(widget, QScrollArea):
            widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            widget.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            # Local legacy sheets must not paint a solid rail or native arrows.
            style = re.sub(r"QScrollBar[^}]*\}", "", style)
        widget.setProperty("themeNormalized", True)
        if style != widget.styleSheet():
            self._styling = True
            try:
                widget.setStyleSheet(style)
            finally:
                self._styling = False
        widget.setProperty("themeAppliedStyle", style)
        widget.setProperty("themeObjectName", widget.objectName())
        widget.setProperty("themeVariant", widget.property("variant"))
        if isinstance(widget, QLabel) and widget.property("uiRole") == "sensorTitle":
            widget.setMinimumHeight(widget.fontMetrics().lineSpacing() * 2 + 4)
        if isinstance(widget, QPushButton):
            widget.setCursor(Qt.PointingHandCursor if widget.isEnabled() else Qt.ForbiddenCursor)

    def eventFilter(self, watched, event):
        if isinstance(watched, QPushButton) and event.type() == QEvent.EnabledChange:
            # Async READ/WRITE and parent enable changes do not repolish/show.
            # Keep presentation in sync without changing the button's state.
            watched.setCursor(Qt.PointingHandCursor if watched.isEnabled() else Qt.ForbiddenCursor)
        if isinstance(watched, QWidget) and not self._styling:
            if event.type() == QEvent.Polish:
                self.style_widget(watched)
            elif event.type() == QEvent.Show:
                changed = (watched.styleSheet() != watched.property("themeAppliedStyle") or
                           watched.objectName() != watched.property("themeObjectName") or
                           watched.property("variant") != watched.property("themeVariant"))
                self.style_widget(watched, force=changed)
                if isinstance(watched, QDialog) and not watched.isFullScreen():
                    from views.display import center_on_available_screen
                    center_on_available_screen(watched)
        return False


def apply_application_theme(application):
    """Apply one palette and stylesheet before any Desktop view is built."""
    # Native repolish walks raw QWidget pointers and can invoke Python event
    # filters. A collection triggered by those callbacks must not destroy a
    # different top-level widget with only cyclic Python owners mid-walk.
    # Retain wrappers across ALL global style/palette mutations, not just the
    # local-sheet pass. This is temporary ownership, not a widget registry.
    widgets = application.allWidgets()
    first = not hasattr(application, "hydrobox_theme_filter")
    if first:
        application.setStyle("Fusion")
        QLocale.setDefault(QLocale("es_MX"))

    preferences = ui_preferences()
    colors = palette_colors(preferences)
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(colors["background"]))
    palette.setColor(QPalette.WindowText, QColor(colors["text"]))
    palette.setColor(QPalette.Base, QColor(colors["surface"]))
    palette.setColor(QPalette.AlternateBase, QColor(colors["surface_alt"]))
    palette.setColor(QPalette.Text, QColor(colors["text"]))
    palette.setColor(QPalette.Button, QColor(colors["surface_alt"]))
    palette.setColor(QPalette.ButtonText, QColor(colors["text"]))
    palette.setColor(QPalette.Highlight, QColor(colors["primary"]))
    palette.setColor(QPalette.HighlightedText, QColor("#111018"))
    if first or getattr(application, "hydrobox_palette_key", None) != preferences.get("palette", "hydrobox"):
        application.setPalette(palette)
    application.hydrobox_palette_key = preferences.get("palette", "hydrobox")
    application.setStyleSheet(_adapt_stylesheet(APP_STYLESHEET, preferences))
    if first:
        application.hydrobox_theme_filter = ThemeFilter(application)
        application.installEventFilter(application.hydrobox_theme_filter)
    application.hydrobox_theme_filter.preferences = preferences
    if not first:
        for widget in widgets:
            # Inherited global styles already scale plain widgets. Revisit only
            # widgets with a local sheet, not every label in every hidden page.
            if widget.styleSheet():
                application.hydrobox_theme_filter.style_widget(widget, force=True)
