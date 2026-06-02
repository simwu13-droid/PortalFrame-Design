"""Design-system token re-export.

Primitives import from this module so they're decoupled from theme.py's
file layout — if theme.py is later split, only this single module needs
updating.
"""
from portal_frame.gui_qt.theme import COLORS, FONT_DISPLAY, FONT_DETAIL

# Convenience aliases used throughout the FS primitives.
T = COLORS

FONTS = {
    "display": FONT_DISPLAY,
    "text":    FONT_DISPLAY,
    "detail":  FONT_DETAIL,
}

RADIUS_INPUT = 2

SPACING = {
    "xs": 4, "sm": 6, "md": 8, "lg": 10, "xl": 14, "xxl": 18,
}
