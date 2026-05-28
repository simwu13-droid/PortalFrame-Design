"""Qt theme — Formsteel brand tokens + global QSS.

Single source of truth for every colour, font, radius, and stylesheet rule
used by the design system primitives in ``gui_qt/widgets/fs/``. Do not
add new hex values to feature widgets — register them here.
"""
from __future__ import annotations

from PySide6.QtGui import QFont


COLORS = {
    # Brand palette (Formsteel)
    "steel01":      "#303030",
    "steel02":      "#4C4C4C",
    "steel03":      "#818181",
    "steel04":      "#CDCDCD",
    "white":        "#FFFFFF",
    "energy":       "#00F093",
    "energy_hover": "#1AFFA1",      # 8% brightness lift; NOT for primary fills

    # App-specific surfaces (dark-app adaptation)
    "bg":           "#1a1a1a",
    "rail":         "#303030",
    "card":         "#262626",
    "input":        "#252525",
    "paper":        "#1a1a1a",

    # Hairlines
    "rule":         "rgba(255,255,255,0.10)",
    "rule_strong":  "rgba(255,255,255,0.18)",

    # Semantic engineering signals (rationed energy)
    "pass":         "#00F093",
    "warn":         "#FFB547",
    "fail":         "#FF4D6D",
    "stale":        "#FFB547",
    "load":         "#FFD56B",
    "moment":       "#FF6B8A",

    # Legacy keys preserved so existing canvas modules don't break before
    # they're updated in later chunks. Remove these once everything reads
    # from the new tokens directly.
    "canvas_bg":    "#1a1a1a",
    "frame_node":   "#FFFFFF",
    "diagram_moment": "#FF6B8A",
    "diagram_shear":  "#FFB547",
    "diagram_axial":  "#FFD56B",
    "dc_pass":      "#00F093",
    "dc_warn":      "#FFB547",
    "dc_fail":      "#FF4D6D",
    "dc_nodata":    "#818181",
    "frame_col":    "#CDCDCD",
    "frame_raf":    "#CDCDCD",
    "frame_col_dim": "#4C4C4C",
    "frame_raf_dim": "#4C4C4C",
    "frame_load":   "#FFD56B",
    "frame_support": "#CDCDCD",

    # Additional legacy aliases — still referenced by non-canvas gui_qt
    # modules (tabs/, dialogs/, widgets/) that will be ported in later
    # chunks. Mapped to the closest new-token equivalents so the running
    # GUI stays bootable during the transition. DO NOT introduce new
    # usages — port the call site to a new token instead.
    "fg":           "#FFFFFF",       # → white
    "fg_dim":       "#818181",       # → steel03
    "fg_bright":    "#FFFFFF",       # → white
    "bg_panel":     "#262626",       # → card
    "bg_input":     "#252525",       # → input
    "bg_header":    "#303030",       # → rail
    "border":       "#3e3e42",       # near rule_strong opaque
    "accent":       "#00F093",       # → energy
    "accent_hover": "#1AFFA1",       # → energy_hover
    "success":      "#00F093",       # → pass
    "warning":      "#FFB547",       # → warn
    "error":        "#FF4D6D",       # → fail
    "hud_bg":       "#2d2d30",
    "hud_bg_hover": "#3e3e42",
    "analyse_btn":       "#2d7d46",
    "analyse_btn_hover": "#38a055",
    "canvas_grid":  "#2a2a3e",

    # Scrollbar handle (idle / hover) — kept as tokens so the QSS below
    # doesn't drift away from the "no raw hex outside this file" rule.
    "scrollbar":       "#333",
    "scrollbar_hover": "#444",
}

# Font family names (set after QFontDatabase registration in run_gui_qt.main)
FONT_DISPLAY = "Neue Haas Grotesk Display Pro"
FONT_DETAIL  = "PP Supply Sans"


def font(size: int = 13, weight: int = QFont.Weight.Normal,
         family: str = FONT_DISPLAY, tabular: bool = False,
         letter_spacing_em: float = 0.0) -> QFont:
    """Construct a tokenised QFont. Use this instead of QFont(...) directly.

    `tabular=True` enables OpenType `tnum` for tabular numerics (Qt 6.6+).
    Falls back to plain font on older Qt. `letter_spacing_em` is applied
    as `QFont.SpacingType.PercentageSpacing` where each `em` adds 100%
    extra tracking (close enough to CSS `em` for headings/eyebrows).
    """
    f = QFont(family, size)
    f.setWeight(weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    # OpenType tabular nums. Qt 6.6+ has QFont.setFeature(QFont.Tag, int);
    # silently skip if the API isn't present (Qt 6.5 etc.).
    if tabular:
        try:
            tag = QFont.Tag("tnum")              # Qt 6.6+
            f.setFeature(tag, 1)
        except (AttributeError, TypeError):
            pass
    if letter_spacing_em:
        # PercentageSpacing: 100 = normal, 116 = +16% (matches CSS 0.16em).
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing,
                           100.0 + letter_spacing_em * 100.0)
    return f


# Convenience presets matching the prototype's main type sizes.
FONT = font(13)
FONT_BOLD = font(13, weight=QFont.Weight.Medium)
FONT_HEADER = font(14, weight=QFont.Weight.Medium)
FONT_TITLE = font(20, tabular=True)              # numerics: tabular nums
FONT_SMALL = font(12)
FONT_DETAIL_FONT = font(11, family=FONT_DETAIL,
                       letter_spacing_em=0.08)
FONT_EYEBROW = font(11, family=FONT_DETAIL,
                    letter_spacing_em=0.16)
FONT_MONO = font(11, family=FONT_DETAIL)         # alias for legacy callers


# ── Global QSS ─────────────────────────────────────────────────────────
QSS_MAIN = f"""
QMainWindow, QWidget {{
    background-color: {COLORS["bg"]};
    color: {COLORS["white"]};
    font-family: "{FONT_DISPLAY}";
    font-size: 13px;
    font-weight: 500;
}}
QLabel {{ background: transparent; color: {COLORS["white"]}; }}
QToolTip {{
    background: {COLORS["card"]};
    color: {COLORS["white"]};
    border: 1px solid {COLORS["rule_strong"]};
    padding: 6px 8px;
    font-family: "{FONT_DETAIL}";
    font-size: 11px;
}}

/* Standard inputs — used by tabs that haven't been ported yet.
   FsField wraps these. */
QLineEdit, QSpinBox, QDoubleSpinBox {{
    background: {COLORS["input"]};
    color: {COLORS["white"]};
    border: 1px solid {COLORS["rule"]};
    border-radius: 2px;
    padding: 6px 10px;
    selection-background-color: {COLORS["energy"]};
    selection-color: {COLORS["steel01"]};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {COLORS["energy"]};
}}

/* Combobox — FsSelect is preferred; this styles any leftover QComboBox. */
QComboBox {{
    background: {COLORS["input"]};
    color: {COLORS["white"]};
    border: 1px solid {COLORS["rule"]};
    border-radius: 2px;
    padding: 6px 10px;
}}
QComboBox:focus {{ border: 1px solid {COLORS["steel03"]}; }}
QComboBox QAbstractItemView {{
    background: {COLORS["card"]};
    color: {COLORS["white"]};
    border: 1px solid {COLORS["rule_strong"]};
    selection-background-color: rgba(255,255,255,0.08);
    border-radius: 2px;
}}

/* Scrollbars — slim, dark, near-invisible idle. */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {COLORS["scrollbar"]};
    border-radius: 4px;
    min-height: 28px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{ background: {COLORS["scrollbar_hover"]}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{
    background: {COLORS["scrollbar"]}; border-radius: 4px; min-width: 28px; margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{ background: {COLORS["scrollbar_hover"]}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* Generic buttons (overridden by FsBtnPrimary / FsBtnGhost when used). */
QPushButton {{
    background: transparent;
    color: {COLORS["steel04"]};
    border: 1px solid {COLORS["rule"]};
    border-radius: 2px;
    padding: 6px 12px;
}}
QPushButton:hover {{
    background: rgba(255,255,255,0.04);
    color: {COLORS["white"]};
}}
QPushButton:pressed {{ background: rgba(255,255,255,0.07); }}
QPushButton:disabled {{ color: {COLORS["steel03"]}; }}

/* Status bar */
/* letter-spacing applied programmatically — see Chunk 3 TopBar */
QStatusBar {{
    background: {COLORS["bg"]};
    color: {COLORS["steel04"]};
    border-top: 1px solid {COLORS["rule"]};
    font-family: "{FONT_DETAIL}";
    font-size: 11px;
}}

/* Menu (during transition; will fade as more goes into TopBar). */
QMenuBar, QMenu {{
    background: {COLORS["bg"]};
    color: {COLORS["white"]};
    font-family: "{FONT_DISPLAY}";
    font-size: 12px;
}}
QMenu {{ border: 1px solid {COLORS["rule_strong"]}; }}
QMenu::item:selected {{
    background: rgba(255,255,255,0.08);
    color: {COLORS["white"]};
}}

/* QTabBar — still present in WindSurfacePanel sub-tabs; restyle so it
   looks coherent with the new shell. */
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: transparent;
    color: {COLORS["steel03"]};
    padding: 8px 14px;
    border: none;
    font-family: "{FONT_DISPLAY}";
    font-size: 12.5px;
}}
QTabBar::tab:selected {{
    color: {COLORS["white"]};
    border-bottom: 2px solid {COLORS["white"]};
}}
QTabBar::tab:hover:!selected {{ color: {COLORS["steel04"]}; }}

QTabWidget::pane {{ border: none; }}
"""


# Legacy convenience — load arrow colours read from `COLORS["load"]` now.
LOAD_ARROW_COLORS = {
    "dead":       COLORS["load"],
    "live":       COLORS["load"],
    "wind":       COLORS["load"],
    "earthquake": COLORS["load"],
    "crane":      COLORS["load"],
}
