"""Qt theme — colours, fonts, and global QSS stylesheet.

Mirrors ``portal_frame.gui.theme`` for parity. The COLORS dict is content-
identical (single source of truth for hex values). Fonts are exposed as
PySide6 ``QFont`` instances. ``QSS_MAIN`` is a stylesheet string applied
once at app startup via ``QApplication.setStyleSheet``.
"""
from __future__ import annotations

from PySide6.QtGui import QFont


COLORS = {
    "bg":           "#1e1e1e",
    "bg_panel":     "#252526",
    "bg_input":     "#2d2d30",
    "bg_header":    "#007acc",
    "fg":           "#cccccc",
    "fg_dim":       "#808080",
    "fg_bright":    "#ffffff",
    "accent":       "#007acc",
    "accent_hover": "#1a8ad4",
    "success":      "#4ec9b0",
    "warning":      "#dcdcaa",
    "error":        "#f44747",
    "border":       "#3e3e42",
    "canvas_bg":    "#1a1a2e",
    "canvas_grid":  "#2a2a3e",
    "hud_bg":       "#2d2d30",
    "hud_bg_hover": "#3e3e42",
    "frame_col":        "#4ec9b0",
    "frame_col_dim":    "#2a5c54",
    "frame_raf":        "#569cd6",
    "frame_raf_dim":    "#2c4e6a",
    "frame_load":   "#dcdcaa",
    "frame_node":   "#ffffff",
    "frame_support":"#ce9178",
    "diagram_moment":    "#e06c75",
    "diagram_shear":     "#c678dd",
    "diagram_axial":     "#e5c07b",
    "analyse_btn":       "#2d7d46",
    "analyse_btn_hover": "#38a055",
    "dc_pass":           "#4ec9b0",
    "dc_warn":           "#dcdcaa",
    "dc_fail":           "#f44747",
    "dc_nodata":         "#808080",
}

FONT_FAMILY = "Segoe UI"
FONT_MONO_FAMILY = "Consolas"


def font(size: int = 9, bold: bool = False) -> QFont:
    f = QFont(FONT_FAMILY, size)
    f.setBold(bold)
    return f


def font_mono(size: int = 9) -> QFont:
    return QFont(FONT_MONO_FAMILY, size)


# Convenience presets matching gui/theme.py
FONT = font(9)
FONT_BOLD = font(9, bold=True)
FONT_HEADER = font(11, bold=True)
FONT_TITLE = font(14, bold=True)
FONT_SMALL = font(8)
FONT_MONO = font_mono(9)


QSS_MAIN = f"""
QMainWindow {{
    background-color: {COLORS["bg"]};
    color: {COLORS["fg"]};
}}
QWidget {{
    background-color: {COLORS["bg_panel"]};
    color: {COLORS["fg"]};
}}
QTabWidget::pane {{
    border: 1px solid {COLORS["border"]};
    background: {COLORS["bg_panel"]};
}}
QTabBar::tab {{
    background: {COLORS["bg"]};
    color: {COLORS["fg_dim"]};
    padding: 6px 12px;
    border: 1px solid {COLORS["border"]};
    border-bottom: none;
}}
QTabBar::tab:selected {{
    background: {COLORS["bg_panel"]};
    color: {COLORS["fg_bright"]};
    border-bottom: 2px solid {COLORS["accent"]};
}}
QTabBar::tab:hover:!selected {{
    color: {COLORS["fg"]};
}}
QStatusBar {{
    background: {COLORS["bg"]};
    color: {COLORS["fg_dim"]};
    border-top: 1px solid {COLORS["border"]};
}}
QMenuBar {{
    background: {COLORS["bg"]};
    color: {COLORS["fg"]};
}}
QMenuBar::item:selected {{
    background: {COLORS["bg_panel"]};
}}
QMenu {{
    background: {COLORS["bg_panel"]};
    color: {COLORS["fg"]};
    border: 1px solid {COLORS["border"]};
}}
QMenu::item:selected {{
    background: {COLORS["accent"]};
    color: {COLORS["fg_bright"]};
}}
QLineEdit {{
    background: {COLORS["bg_input"]};
    color: {COLORS["fg_bright"]};
    border: 1px solid {COLORS["border"]};
    padding: 2px 4px;
    selection-background-color: {COLORS["accent"]};
}}
QLineEdit:focus {{
    border: 1px solid {COLORS["accent"]};
}}
QComboBox {{
    background: {COLORS["bg_input"]};
    color: {COLORS["fg_bright"]};
    border: 1px solid {COLORS["border"]};
    padding: 2px 4px;
}}
QComboBox:focus {{
    border: 1px solid {COLORS["accent"]};
}}
QComboBox QAbstractItemView {{
    background: {COLORS["bg_input"]};
    color: {COLORS["fg_bright"]};
    selection-background-color: {COLORS["accent"]};
    border: 1px solid {COLORS["border"]};
}}
QLabel {{
    background: transparent;
    color: {COLORS["fg"]};
}}
QPushButton {{
    background: {COLORS["bg_input"]};
    color: {COLORS["fg"]};
    border: 1px solid {COLORS["border"]};
    padding: 4px 10px;
}}
QPushButton:hover {{
    background: {COLORS["hud_bg_hover"]};
    color: {COLORS["fg_bright"]};
}}
QPushButton:pressed {{
    background: {COLORS["accent"]};
    color: {COLORS["fg_bright"]};
}}
QSplitter::handle {{
    background: {COLORS["border"]};
}}
QSplitter::handle:horizontal {{
    width: 4px;
}}
"""

_ARROW_COLOR = COLORS["frame_load"]  # "#dcdcaa" — matches Tk ARROW_COLOR

LOAD_ARROW_COLORS = {
    "dead":       _ARROW_COLOR,
    "live":       _ARROW_COLOR,
    "wind":       _ARROW_COLOR,
    "earthquake": _ARROW_COLOR,
    "crane":      _ARROW_COLOR,
}
