"""Theming: palettes, type scale, vector icons and the application stylesheet.

Copyright (C) 2026 Codecider Lab

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version. See <https://www.gnu.org/licenses/> for details.

Icon path data follows the visual style of the Lucide icon set (ISC licence);
see THIRD_PARTY_NOTICES.md.

---

Two palettes ship: :data:`DARK` and :data:`LIGHT`. The active one is module
state, switched through :func:`set_mode`; :func:`build_style` renders the
stylesheet for it. Icons are inline SVG rendered through QtSvg, so the app keeps
a single-file asset story: no PNG/SVG files ship alongside it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PyQt5 import QtCore, QtGui, QtSvg

# --------------------------------------------------------------------------- #
# Type scale
#
# Tuned for a 1920x1080 desktop at 100% scaling: one step above the 13px web
# default so values stay legible at arm's length on a 24" 1080p panel, while
# keeping every size at or above the 12px accessibility floor.
# --------------------------------------------------------------------------- #

FONT_BASE = 14
FONT_APP_TITLE = 28
FONT_APP_SUMMARY = 14
FONT_STATUS = 13
FONT_BUTTON = 14
FONT_TAB = 15
FONT_SECTION_CAPTION = 13
FONT_CARD_TITLE = 13
FONT_CARD_VALUE = 18
FONT_CARD_SUBTITLE = 13
FONT_DETAIL_TITLE = 19
FONT_DETAIL_HINT = 13
FONT_DETAIL_SECTION = 17
FONT_DETAIL_GROUP = 15
FONT_DETAIL_KEY = 13
FONT_DETAIL_VALUE = 14
FONT_FOOTER = 12


# --------------------------------------------------------------------------- #
# Palettes
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Palette:
    """A complete colour set for one theme mode."""

    name: str
    background: str
    surface: str
    card: str
    card_hover: str
    card_selected: str
    border: str
    border_strong: str
    divider: str
    text_primary: str
    text_secondary: str
    text_muted: str
    primary: str
    primary_hover: str
    primary_soft: str
    primary_text: str
    on_primary: str
    button_disabled_bg: str
    button_disabled_text: str
    warning: str
    danger: str
    progress_track: str
    scrollbar: str
    scrollbar_hover: str
    chip_fill: float
    chip_border: float
    accents: dict[str, str] = field(default_factory=dict)


# Per-item accent colours. Low saturation, used only for the icon chip so the
# cards stay calm while remaining scannable.
_DARK_ACCENTS = {
    "app": "#3B82F6",
    "hardware": "#60A5FA",
    "software": "#38BDF8",
    "cpu": "#60A5FA",
    "motherboard": "#2DD4BF",
    "gpu": "#A78BFA",
    "display": "#818CF8",
    "memory": "#34D399",
    "storage": "#FBBF24",
    "bios": "#F472B6",
    "os": "#38BDF8",
    "python": "#FCD34D",
    "qt": "#4ADE80",
    "git": "#FB923C",
    "node": "#A3E635",
    "tools": "#C084FC",
    "network": "#22D3EE",
}

# Deeper tones so the same hues keep contrast against white surfaces.
_LIGHT_ACCENTS = {
    "app": "#2563EB",
    "hardware": "#2563EB",
    "software": "#0284C7",
    "cpu": "#2563EB",
    "motherboard": "#0D9488",
    "gpu": "#7C3AED",
    "display": "#4F46E5",
    "memory": "#059669",
    "storage": "#D97706",
    "bios": "#DB2777",
    "os": "#0284C7",
    "python": "#CA8A04",
    "qt": "#16A34A",
    "git": "#EA580C",
    "node": "#65A30D",
    "tools": "#9333EA",
    "network": "#0891B2",
}

DARK = Palette(
    name="dark",
    background="#0D1017",
    surface="#151A23",
    card="#1A202B",
    card_hover="#212936",
    card_selected="#182234",
    border="#252D3A",
    border_strong="#33405A",
    divider="#222A36",
    text_primary="#E7ECF4",
    text_secondary="#8B95A9",
    text_muted="#5F6980",
    primary="#3B82F6",
    primary_hover="#2563EB",
    primary_soft="#16233B",
    primary_text="#BFD7FF",
    on_primary="#FFFFFF",
    button_disabled_bg="#23324C",
    button_disabled_text="#6B7A93",
    warning="#F59E0B",
    danger="#EF4444",
    progress_track="#232B38",
    scrollbar="#2C3545",
    scrollbar_hover="#3A465C",
    chip_fill=0.14,
    chip_border=0.22,
    accents=_DARK_ACCENTS,
)

LIGHT = Palette(
    name="light",
    background="#F4F6F8",
    surface="#FFFFFF",
    card="#F8FAFC",
    card_hover="#F1F5F9",
    card_selected="#EFF6FF",
    border="#E5E7EB",
    border_strong="#BFDBFE",
    divider="#EEF0F3",
    text_primary="#111827",
    text_secondary="#6B7280",
    text_muted="#9CA3AF",
    primary="#2563EB",
    primary_hover="#1D4ED8",
    primary_soft="#EFF6FF",
    primary_text="#1D4ED8",
    on_primary="#FFFFFF",
    button_disabled_bg="#E5E7EB",
    button_disabled_text="#9CA3AF",
    warning="#D97706",
    danger="#DC2626",
    progress_track="#E5E7EB",
    scrollbar="#CBD5E1",
    scrollbar_hover="#94A3B8",
    chip_fill=0.12,
    chip_border=0.28,
    accents=_LIGHT_ACCENTS,
)

MODES: dict[str, Palette] = {DARK.name: DARK, LIGHT.name: LIGHT}

_current: Palette = DARK


def palette() -> Palette:
    """Return the active palette."""
    return _current


def set_mode(name: str) -> Palette:
    """Switch the active palette; unknown names fall back to dark."""
    global _current
    _current = MODES.get(name, DARK)
    return _current


def toggle_mode() -> Palette:
    """Flip between dark and light, returning the new palette."""
    return set_mode(LIGHT.name if _current.name == DARK.name else DARK.name)


def accent(key: str) -> str:
    """Accent colour for an item key in the active palette."""
    return _current.accents.get(key, _current.primary)


def tint(hex_color: str, alpha: float) -> str:
    """Return ``rgba(...)`` for ``hex_color`` at ``alpha`` opacity."""
    color = QtGui.QColor(hex_color)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha:.2f})"


# --------------------------------------------------------------------------- #
# Icons (Lucide-style 24x24 stroke geometry)
# --------------------------------------------------------------------------- #

ICON_PATHS: dict[str, str] = {
    "app": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "cpu": (
        '<rect x="4" y="4" width="16" height="16" rx="2"/>'
        '<rect x="9" y="9" width="6" height="6"/>'
        '<path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>'
    ),
    "gpu": (
        '<rect x="2" y="6" width="20" height="12" rx="2"/>'
        '<circle cx="8" cy="12" r="2.5"/><circle cx="15.5" cy="12" r="2.5"/>'
        '<path d="M6 18v3M18 18v3"/>'
    ),
    "memory": (
        '<rect x="2" y="6" width="20" height="12" rx="2"/>'
        '<path d="M2 14h20"/>'
        '<path d="M6 18v2M10 18v2M14 18v2M18 18v2"/>'
        '<path d="M7 10v-1M12 10v-1M17 10v-1"/>'
    ),
    "storage": (
        '<path d="M22 12H2"/>'
        '<path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89'
        'A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>'
        '<path d="M6 16h.01M10 16h.01"/>'
    ),
    # Sliders rather than a gear: a gear reads as the theme toggle's sun.
    "bios": (
        '<path d="M4 7h16M4 12h16M4 17h16"/>'
        '<circle cx="9" cy="7" r="2"/><circle cx="15" cy="12" r="2"/>'
        '<circle cx="9" cy="17" r="2"/>'
    ),
    "os": (
        '<rect x="2" y="3" width="20" height="14" rx="2"/>'
        '<path d="M2 8h20"/><path d="M8 21h8M12 17v4"/>'
    ),
    "motherboard": (
        '<rect x="3" y="3" width="18" height="18" rx="2"/>'
        '<circle cx="8.5" cy="8.5" r="1.5"/><circle cx="15.5" cy="15.5" r="1.5"/>'
        '<path d="M11 8.5h3a2 2 0 0 0 2-2V3"/>'
        '<path d="M8 21v-4a2 2 0 0 1 2-2h3"/>'
    ),
    "display": (
        '<rect x="2" y="4" width="20" height="12" rx="2"/>'
        '<path d="M8 20h8M12 16v4"/>'
    ),
    "python": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "qt": (
        '<rect x="3" y="3" width="7" height="9" rx="1"/>'
        '<rect x="14" y="3" width="7" height="5" rx="1"/>'
        '<rect x="14" y="12" width="7" height="9" rx="1"/>'
        '<rect x="3" y="16" width="7" height="5" rx="1"/>'
    ),
    "git": (
        '<path d="M6 3v12"/><circle cx="18" cy="6" r="3"/>'
        '<circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>'
    ),
    "node": (
        '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8'
        'a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>'
    ),
    "tools": (
        '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77'
        'a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91'
        'a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>'
    ),
    "network": (
        '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/>'
        '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10'
        '15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>'
    ),
    "refresh": (
        '<path d="M3 12a9 9 0 0 1 15.36-6.36L21 8"/><path d="M21 3v5h-5"/>'
        '<path d="M21 12a9 9 0 0 1-15.36 6.36L3 16"/><path d="M3 21v-5h5"/>'
    ),
    "details": (
        '<path d="M8 6h13M8 12h13M8 18h13"/>'
        '<path d="M3 6h.01M3 12h.01M3 18h.01"/>'
    ),
    "save": (
        '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>'
        '<polyline points="17 21 17 13 7 13 7 21"/>'
        '<polyline points="7 3 7 8 15 8"/>'
    ),
    "print": (
        '<polyline points="6 9 6 2 18 2 18 9"/>'
        '<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5'
        'a2 2 0 0 1-2 2h-2"/>'
        '<rect x="6" y="14" width="12" height="8" rx="1"/>'
    ),
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2M12 20v2M2 12h2M20 12h2'
        'M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41'
        'M19.07 4.93l-1.41 1.41M6.34 17.66l-1.41 1.41"/>'
    ),
    "moon": '<path d="M12 3a6.5 6.5 0 0 0 9 9 9 9 0 1 1-9-9z"/>',
}

# The Hardware/Software tabs reuse the CPU and OS glyphs.
ICON_PATHS["hardware"] = ICON_PATHS["cpu"]
ICON_PATHS["software"] = ICON_PATHS["os"]

_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)


def icon_pixmap(key: str, color: str, size: int = 22, stroke: float = 1.8) -> QtGui.QPixmap:
    """Render an icon to a HiDPI-aware pixmap."""
    body = ICON_PATHS.get(key, ICON_PATHS["app"])
    markup = _SVG_TEMPLATE.format(color=color, width=stroke, body=body)
    renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(markup.encode("utf-8")))

    ratio = 2.0
    pixmap = QtGui.QPixmap(int(size * ratio), int(size * ratio))
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def make_icon(key: str, color: str, size: int = 22, stroke: float = 1.8) -> QtGui.QIcon:
    """Build a QIcon for an inline SVG icon."""
    return QtGui.QIcon(icon_pixmap(key, color, size, stroke))


def app_icon() -> QtGui.QIcon:
    """Build the window/taskbar icon: the app glyph on a rounded blue tile.

    Deliberately palette-independent so the taskbar icon stays stable when the
    user switches themes.
    """
    icon = QtGui.QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QtGui.QPixmap(size, size)
        pixmap.fill(QtCore.Qt.transparent)

        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)

        gradient = QtGui.QLinearGradient(0, 0, size, size)
        gradient.setColorAt(0.0, QtGui.QColor("#4F8DF7"))
        gradient.setColorAt(1.0, QtGui.QColor("#1D4ED8"))
        painter.setBrush(QtGui.QBrush(gradient))
        painter.setPen(QtCore.Qt.NoPen)
        painter.drawRoundedRect(0, 0, size, size, size * 0.22, size * 0.22)

        glyph = icon_pixmap("app", "#FFFFFF", size=int(size * 0.62), stroke=2.2)
        offset = (size - int(size * 0.62)) / 2
        painter.drawPixmap(int(offset), int(offset), glyph)
        painter.end()

        icon.addPixmap(pixmap)
    return icon


# --------------------------------------------------------------------------- #
# Stylesheet
# --------------------------------------------------------------------------- #


def build_style(p: Palette | None = None) -> str:
    """Render the full stylesheet for ``p`` (defaults to the active palette)."""
    p = p or _current
    return f"""
QWidget {{
    font-family: "Segoe UI", "Pretendard", "Malgun Gothic", "Apple SD Gothic Neo", sans-serif;
    font-size: {FONT_BASE}px;
    color: {p.text_primary};
}}

QMainWindow, QWidget#rootWidget, QWidget#contentWidget {{
    background: {p.background};
}}

QScrollArea {{
    background: transparent;
    border: none;
}}

QLabel#appTitle {{
    font-size: {FONT_APP_TITLE}px;
    font-weight: 700;
    color: {p.text_primary};
}}

QLabel#appSummary {{
    font-size: {FONT_APP_SUMMARY}px;
    color: {p.text_secondary};
}}

QLabel#appStatus {{
    font-size: {FONT_STATUS}px;
    color: {p.text_muted};
}}

QLabel#appStatus[tone="warning"] {{ color: {p.warning}; }}
QLabel#appStatus[tone="danger"] {{ color: {p.danger}; }}

QLabel#appFooter {{
    font-size: {FONT_FOOTER}px;
    color: {p.text_muted};
}}

QPushButton#primaryButton {{
    background: {p.primary};
    color: {p.on_primary};
    border: none;
    border-radius: 9px;
    padding: 0 20px;
    font-size: {FONT_BUTTON}px;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{ background: {p.primary_hover}; }}
QPushButton#primaryButton:disabled {{
    background: {p.button_disabled_bg};
    color: {p.button_disabled_text};
}}

QPushButton#secondaryButton {{
    background: {p.card};
    color: {p.text_primary};
    border: 1px solid {p.border};
    border-radius: 9px;
    padding: 0 20px;
    font-size: {FONT_BUTTON}px;
    font-weight: 600;
}}
QPushButton#secondaryButton:hover {{
    background: {p.card_hover};
    border-color: {p.border_strong};
}}
QPushButton#secondaryButton:disabled {{
    color: {p.button_disabled_text};
    background: {p.surface};
}}
QPushButton#secondaryButton:checked {{
    background: {p.primary_soft};
    border-color: {p.primary};
    color: {p.primary_text};
}}

/* Buttons carrying a dropdown need room for the indicator beside the label. */
QPushButton#secondaryButton[menu="true"] {{ padding-right: 34px; }}
QPushButton#secondaryButton::menu-indicator {{
    subcontrol-origin: padding;
    subcontrol-position: right center;
    right: 12px;
    width: 10px;
}}
/* Icon-only buttons should not reserve label padding. */
QPushButton#secondaryButton[compact="true"] {{ padding: 0; }}

QMenu {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 9px 22px;
    border-radius: 6px;
    color: {p.text_primary};
}}
QMenu::item:selected {{ background: {p.primary}; color: {p.on_primary}; }}

/* The section panel inside each page supplies the surface, so the pane itself
   stays invisible and only provides spacing below the tab bar. */
QTabWidget::pane {{
    border: none;
    background: transparent;
    top: 10px;
}}
QTabWidget::tab-bar {{ left: 0px; }}

QTabBar::tab {{
    background: {p.card};
    color: {p.text_secondary};
    border: 1px solid {p.border};
    border-radius: 10px;
    padding: 10px 24px;
    margin-right: 8px;
    font-size: {FONT_TAB}px;
    font-weight: 600;
}}
QTabBar::tab:hover {{ background: {p.card_hover}; color: {p.text_primary}; }}
QTabBar::tab:selected {{
    background: {p.primary_soft};
    color: {p.primary_text};
    border: 1px solid {p.primary};
}}
QTabBar::tab:focus {{ border: 1px solid {p.primary}; }}

QFrame#sectionPanel {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 14px;
}}

QLabel#sectionCaption {{
    font-size: {FONT_SECTION_CAPTION}px;
    color: {p.text_muted};
}}

QFrame#infoCard {{
    background: {p.card};
    border: 1px solid {p.border};
    border-radius: 11px;
}}
QFrame#infoCard:hover {{ background: {p.card_hover}; border: 1px solid {p.border_strong}; }}
QFrame#infoCard[selected="true"] {{
    background: {p.card_selected};
    border: 1px solid {p.primary};
}}
QFrame#infoCard:focus {{ border: 1px solid {p.primary}; }}

QLabel#cardTitle {{
    font-size: {FONT_CARD_TITLE}px;
    font-weight: 600;
    color: {p.text_secondary};
}}
QLabel#cardValue {{
    font-size: {FONT_CARD_VALUE}px;
    font-weight: 700;
    color: {p.text_primary};
}}
QLabel#cardSubtitle {{
    font-size: {FONT_CARD_SUBTITLE}px;
    font-weight: 400;
    color: {p.text_muted};
}}

QFrame#detailPanel {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 14px;
}}
QLabel#detailTitle {{ font-size: {FONT_DETAIL_TITLE}px; font-weight: 700; }}
QLabel#detailHint {{ font-size: {FONT_DETAIL_HINT}px; color: {p.text_muted}; }}
QLabel#detailSection {{
    font-size: {FONT_DETAIL_SECTION}px;
    font-weight: 700;
    color: {p.primary};
}}
QLabel#detailGroup {{
    font-size: {FONT_DETAIL_GROUP}px;
    font-weight: 700;
    color: {p.text_primary};
}}
QLabel#detailKey {{
    font-size: {FONT_DETAIL_KEY}px;
    font-weight: 500;
    color: {p.text_secondary};
}}
QLabel#detailValue {{
    font-size: {FONT_DETAIL_VALUE}px;
    font-weight: 500;
    color: {p.text_primary};
}}

QProgressBar {{
    background: {p.progress_track};
    border: none;
    border-radius: 5px;
    height: 9px;
    text-align: center;
}}
QProgressBar::chunk {{ background: {p.primary}; border-radius: 5px; }}
QProgressBar[level="warning"]::chunk {{ background: {p.warning}; }}
QProgressBar[level="danger"]::chunk {{ background: {p.danger}; }}

QFrame#divider {{ background: {p.divider}; border: none; }}

QToolTip {{
    background: {p.surface};
    color: {p.text_primary};
    border: 1px solid {p.border};
    border-radius: 6px;
    padding: 6px 8px;
    font-size: {FONT_STATUS}px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 11px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {p.scrollbar};
    border-radius: 5px;
    min-height: 34px;
}}
QScrollBar::handle:vertical:hover {{ background: {p.scrollbar_hover}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def apply_palette(app, p: Palette | None = None) -> None:
    """Apply ``p`` to ``app``: QPalette for native sub-widgets, plus stylesheet."""
    p = p or _current
    qt_palette = QtGui.QPalette()
    qt_palette.setColor(QtGui.QPalette.Window, QtGui.QColor(p.background))
    qt_palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor(p.text_primary))
    qt_palette.setColor(QtGui.QPalette.Base, QtGui.QColor(p.surface))
    qt_palette.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(p.card))
    qt_palette.setColor(QtGui.QPalette.Text, QtGui.QColor(p.text_primary))
    qt_palette.setColor(QtGui.QPalette.Button, QtGui.QColor(p.card))
    qt_palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor(p.text_primary))
    qt_palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor(p.primary))
    qt_palette.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor(p.on_primary))
    qt_palette.setColor(QtGui.QPalette.ToolTipBase, QtGui.QColor(p.surface))
    qt_palette.setColor(QtGui.QPalette.ToolTipText, QtGui.QColor(p.text_primary))
    app.setPalette(qt_palette)
    app.setStyleSheet(build_style(p))
