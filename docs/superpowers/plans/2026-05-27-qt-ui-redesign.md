# Qt UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-skin and re-shell the existing Qt UI (`portal_frame/gui_qt/`) to match the v1 Claude Design prototype's Formsteel design language. New visual tokens, primitive widget library, three-column shell with splitter, persistent results rail, member badges on canvas, gable↔mono morph, inline stiffener editor.

**Architecture:** Bottom-up. First lock the design tokens (palette + fonts + QSS) and a primitives layer (`gui_qt/widgets/fs/`) — every downstream widget composes from these. Then rewrite the app shell (TopBar + Splitter + QStackedWidget body, replacing `QTabWidget` and the floating HUD). Then port each tab to use FS primitives. Then add the right rail (visible only post-analysis). Then the interaction surfaces (badges, morph). Optimiser dialog re-skins last, no functional change. Tk `gui/` stays untouched (frozen until 2026-08-25 per CLAUDE.md).

**Tech Stack:** PySide6 + PyVista/QtInteractor (VTK), Python 3.13, pytest. Windows + PowerShell. Entry point `python -m portal_frame.run_gui_qt`. PyInstaller via `build.spec`.

---

## Critical Reading

Before any task, the implementer MUST read these in full:

1. **Prototype HTML entry point:** `Examples/portal-frame-design Claude design UI/project/Portal Frame Prototype v1.html`
2. **Primitives layer (THE source of truth for every Fs widget):** `Examples/portal-frame-design Claude design UI/project/pf-controls.jsx`
3. **App composition:** `Examples/portal-frame-design Claude design UI/project/pf-app.jsx`
4. **Tab panels:** `Examples/portal-frame-design Claude design UI/project/pf-tabs.jsx`
5. **Canvas / frame diagram:** `Examples/portal-frame-design Claude design UI/project/pf-frame.jsx`
6. **Brand tokens reference:** `Examples/portal-frame-design Claude design UI/project/brand/colors_and_type.css`
7. **Bundled font files:** `Examples/portal-frame-design Claude design UI/project/brand/fonts/`

CLAUDE.md "Qt Canvas Gotchas" section is required pre-reading for any task touching `frame_canvas.py`.

Tk `gui/` is **frozen** — do not edit any file under `portal_frame/gui/`.

---

## Design Tokens (embedded reference)

These values replace the current `theme.py::COLORS` and `QSS_MAIN` wholesale. Every primitive in this plan refers back to this list — do not re-derive values.

### Palette

| Token | Hex | Role |
|---|---|---|
| `steel01` | `#303030` | Deep neutral; used for input rail (Steel-01 from brand) |
| `steel02` | `#4C4C4C` | Steel-02 (brand) |
| `steel03` | `#818181` | Steel-03 (brand); secondary text, borders |
| `steel04` | `#CDCDCD` | Steel-04 (brand); primary text on dark, label text |
| `white` | `#FFFFFF` | Active-tab text, primary text emphasis |
| `energy` | `#00F093` | **RATIONED** — primary CTA only, PASS state, focus halo |
| `bg` | `#1a1a1a` | App background (centre/canvas pane) |
| `rail` | `#303030` | Left input rail background (Steel-01 alias) |
| `card` | `#262626` | Subtle nested surface inside rail; dropdown panel bg |
| `input` | `#252525` | Form field bg |
| `paper` | `#1a1a1a` | Canvas viewport bg |
| `rule` | `rgba(255,255,255,0.10)` | Hairline rule between rows / panels |
| `rule_strong` | `rgba(255,255,255,0.18)` | Stronger hairline (dropdown panels, modal borders) |
| `warn` | `#FFB547` | WARN status; stale results |
| `fail` | `#FF4D6D` | FAIL status |
| `load` | `#FFD56B` | UDL / point load diagrams |
| `moment` | `#FF6B8A` | Moment diagram |

### Typography

Fonts bundled from `Examples/portal-frame-design Claude design UI/project/brand/fonts/`:

- **Display** — `Neue Haas Grotesk Display Pro` (.ttf): `Light` 300, `Roman` 400, `Medium` 500, `Bold` 700 (+ italic variants — bundle but not used initially)
- **Detail / mono replacement** — `PP Supply Sans` (.woff2): `Ultralight` 200, `Light` 300, `Regular` 400, `Medium` 500, `Bold` 700

Font roles (`FS.fonts` equivalent in Python):

```python
FONT_DISPLAY = "Neue Haas Grotesk Display Pro"   # display, text, AND numeric
FONT_DETAIL  = "PP Supply Sans"                  # eyebrow labels, units, code clauses
```

**Numeric values use `FONT_DISPLAY` with tabular-nums** (set via QFont.StyleStrategy), NOT mono. Mono (`FONT_DETAIL`) is reserved for eyebrows / units / load case IDs / clauses.

Sizes used in the prototype: 9.5, 10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14, 16, 17, 18, 20. Round to integer when needed (Qt prefers integer point sizes).

Weights: Light 300, Roman 400, Medium 500, Bold 700. Use Medium for active states, Roman for default body, Light only for the headline "FS" mark.

Tracking:
- `track_eyebrow` 0.16em — uppercase labels
- `track_detail` 0.08em — small uppercase meta
- `track_normal` 0 — body
- `track_tight` -0.01em — large numerics

### Radii

- `radius_input` = **2 px** — inputs, buttons, pills, modal borders, dropdown panels
- `radius_0` = **0** — everything else (sections, rails, canvas)

Hard-edged industrial. Never use 6 px or 8 px.

### Spacing scale

`4, 6, 8, 10, 12, 14, 16, 18, 22, 28, 32, 48` (matches prototype usage). Page margins ~14–18 px.

### Motion

- Rail collapse: 250 ms ease, grid-template animated
- Gable↔mono morph: 500 ms cubic ease-in-out (k<0.5 ? 2k² : 1−(−2k+2)²/2)
- Hover/focus transitions: 120 ms
- Energy focus halo: `box-shadow: 0 0 0 2px rgba(0,240,147,0.18)` (2 px outer halo)

### Z-index strata

- 0 — frame
- 10 — overlay (info strip, axis indicator)
- 30 — popovers (DimEditor, banner)
- 60 — dropdown panels (FsSelect, LoadCaseSelect)
- 100 — toasts (future, not in v1)

---

### A note on Qt typography (READ BEFORE WRITING PRIMITIVES)

Qt's QSS is a subset of CSS. The following CSS properties **are not supported** in Qt stylesheets and will be silently ignored:

- `font-variant-numeric` (tabular nums) — use `theme.font(tabular=True)` programmatically.
- `letter-spacing` — use `theme.font(letter_spacing_em=N)` programmatically.
- `box-shadow` — for halos, use `QGraphicsDropShadowEffect`; for outlines, use a paintEvent override.
- `transition` — use `QPropertyAnimation`.
- `outline` — works on some widgets, fails silently on others. Don't rely on it.

Every primitive in this plan that needs letter-spacing or tabular nums calls the `font()` helper from `theme.py` and applies the result via `widget.setFont(...)`. The stylesheet string only handles colour/background/border/border-radius/padding/font-family/font-size/font-weight — properties Qt actually honours.

When you see `font-family: 'X'; font-size: Ypx; font-weight: Z;` in a stylesheet snippet below, that's the safe subset. When you see `letter-spacing:` or `font-variant-numeric:` in any snippet I've written below, that's a bug — replace with `widget.setFont(theme.font(...))`.

## Primitive Catalogue (`gui_qt/widgets/fs/`)

A new package containing the design system primitives. Every UI surface composes from these — never style fields/buttons inline in feature widgets.

| File | Class | Responsibility |
|---|---|---|
| `fs/__init__.py` | — | Re-exports |
| `fs/tokens.py` | — | `TOKENS` dict + `QSS_FS` string |
| `fs/eyebrow.py` | `FsEyebrow(QWidget)` | Uppercase tracked label + optional right-aligned meta |
| `fs/section.py` | `FsSection(QWidget)` | Eyebrow + optional right meta + body slot, separated by hairline rules above/below body. NOT a card-bg-fill container. |
| `fs/field.py` | `FsField(QWidget)` | Label · QLineEdit (numeric) · unit. 112/1fr/36 grid. Focus state replaces border with Energy + 2 px halo. |
| `fs/select.py` | `FsSelect(QWidget)` | Custom button + popup panel. NOT `QComboBox`. Items support `label` + `detail` (right-aligned meta). |
| `fs/segmented.py` | `FsSegmented(QWidget)` | Contiguous button group; active = white bg + steel01 text. Internal 1 px hairlines between buttons. |
| `fs/check.py` | `FsCheck(QWidget)` | Custom 14 px square checkbox; Energy bg only if `critical=True`, else white when checked. |
| `fs/radio.py` | `FsRadio(QWidget)` | Custom 14 px radio with white inner dot when active. |
| `fs/pill.py` | `FsPill(QLabel)` | Hollow outlined detail chip; mono font; tunable color. |
| `fs/num.py` | `FsNum(QLabel)` | Numeric label; tabular-nums; Display Pro by default, mono if `mono=True`. |
| `fs/button.py` | `FsBtnPrimary`, `FsBtnGhost` | Two button variants; primary = energy bg + steel01 text; ghost = transparent + steel03 text + hairline border; both `radius=2`. |

States covered by every interactive primitive: default, hover, focus, active, disabled. Disabled = 0.5 opacity + cursor not-allowed (or just lose interaction in Qt).

---

## File Inventory

### New files (24)

```
portal_frame/gui_qt/fonts/                         # bundled .ttf/.woff2 fonts
portal_frame/gui_qt/widgets/fs/__init__.py
portal_frame/gui_qt/widgets/fs/tokens.py
portal_frame/gui_qt/widgets/fs/eyebrow.py
portal_frame/gui_qt/widgets/fs/section.py
portal_frame/gui_qt/widgets/fs/field.py
portal_frame/gui_qt/widgets/fs/select.py
portal_frame/gui_qt/widgets/fs/segmented.py
portal_frame/gui_qt/widgets/fs/check.py
portal_frame/gui_qt/widgets/fs/radio.py
portal_frame/gui_qt/widgets/fs/pill.py
portal_frame/gui_qt/widgets/fs/num.py
portal_frame/gui_qt/widgets/fs/button.py
portal_frame/gui_qt/shell/__init__.py
portal_frame/gui_qt/shell/top_bar.py               # TopBar with logo + tabs + status pill
portal_frame/gui_qt/shell/splitter.py              # Resizable left-rail splitter
portal_frame/gui_qt/shell/empty_state.py           # "Not yet analysed" overlay
portal_frame/gui_qt/shell/canvas_chrome.py         # Canvas toolbar (load case + layers + util)
portal_frame/gui_qt/shell/results_rail.py          # Right rail container
portal_frame/gui_qt/shell/design_check_row.py
portal_frame/gui_qt/shell/serviceability_row.py
portal_frame/gui_qt/shell/envelope_pill.py
portal_frame/gui_qt/shell/status_badge.py
portal_frame/gui_qt/shell/member_banner.py
portal_frame/gui_qt/canvas/member_badges.py
tests/test_compute_member_aggregations.py
tests/test_segment_editor_tidy.py
tests/test_fs_select.py
tests/test_app_shell_smoke.py
```

### Modified files

- `portal_frame/gui_qt/theme.py` — rewrite COLORS + QSS_MAIN
- `portal_frame/run_gui_qt.py` — register bundled fonts before QApplication
- `portal_frame/gui_qt/app.py` — replace QTabWidget shell + remove menubar export with new TopBar
- `portal_frame/gui_qt/canvas/frame_canvas.py` — remove HUD wiring; add `monoT` morph; signal additions
- `portal_frame/gui_qt/canvas/world_label.py` — add `clickable` mode + `clicked` signal
- `portal_frame/gui_qt/canvas/frame_render.py`, `force_diagrams.py`, etc. — read colour tokens from new `theme.COLORS`
- `portal_frame/gui_qt/analysis_runner.py` — add `compute_member_aggregations()`
- `portal_frame/gui_qt/tabs/frame_tab.py` — restructure with FsSection primitives
- `portal_frame/gui_qt/tabs/gravity_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/tabs/wind_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/tabs/eq_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/tabs/crane_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/tabs/deflection_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/tabs/combos_tab.py` — restyle with FS primitives
- `portal_frame/gui_qt/widgets/stiffener_editor.py` — rewrite using SegmentEditor pattern
- `portal_frame/gui_qt/widgets/canopy_inputs.py` — restyle (the canopy enable-checkbox lives in Geometry section)
- `portal_frame/gui_qt/dialogs/optimiser_dialog.py` — restyle modal with FS primitives
- `build.spec` — add `gui_qt/fonts/` to PyInstaller datas
- `CLAUDE.md` — document FS primitives + new shell
- `docs/ARCHITECTURE.md` §13 — note redesign as M9

### Deleted files

- `portal_frame/gui_qt/canvas/hud.py` — entire HUD removed; all chrome moves to canvas_chrome.py

---

## Guardrails

- **Tk `gui/` untouched.** Frozen until 2026-08-25.
- **No backend changes.** No edits to `models/`, `standards/`, `solvers/`, `analysis/`, `io/`. The only `analysis_runner.py` addition is the pure `compute_member_aggregations()` helper.
- **Energy is rationed.** Use the `energy` token only for primary CTA, PASS state, and focus halo. Active tab underline = white. Active segmented = white bg + steel01 text. Never use energy as a generic "active" colour.
- **No card-fill containers.** Sections are eyebrow + hairline + body. The only filled surface is the canvas viewport itself and dropdown/modal panels.
- **All primitives radius 2 px.** Everything else radius 0.
- **Numerics in Display Pro tabular-nums**, not mono. Mono is reserved for eyebrows / units / IDs / clauses.

## Risks (read before starting)

These risks are not bugs in the plan — they are areas where the implementer should expect to need adjustment during execution. Flag any to the user immediately if hit:

- **VTK / OpenGL overlay interactions.** The plan removes the floating HUD (and with it the `render_window.EndEvent → hud.repaint()` defence). But it introduces new Qt widgets layered over the canvas: `EmptyState`, `MemberBanner`, `MemberBadges`, and possibly the DimEditor popover. On Windows these can suffer from the same z-order / repaint-timing class of bug. If any of them flicker, leave trails, or "disappear behind the canvas" during pan/zoom, reinstate a `render_window.EndEvent` observer that calls `repaint()` on each overlay. The badge widgets are anchored to world coords via `WorldAnchoredLabel`, which already handles this for its own painter — verify the new badges inherit that, don't rebuild from scratch.
- **Bundled font resolution on Windows.** The plan assumes `QFontDatabase.addApplicationFont()` resolves the family names exactly as declared by the .ttf/.woff2 internal name table. If `QFont("Neue Haas Grotesk Display Pro")` falls back to a system font at runtime (most commonly because the bundle uses a different internal family name, or because the .woff2 loader fails on Qt for Windows), every fontFamily reference downstream silently degrades. After Task 1.3, the implementer must log `QFontDatabase.families()` and assert the bundled families appear. If a family is missing, switch the path to load via `QRawFont.fromFont(...)` or fall back to whichever variant did register.
- **Splitter animation via `maximumWidth`.** The rail collapse animates the right widget's `maximumWidth` rather than calling `splitter.setSizes()`. This works on Windows but can let the centre column briefly over-expand mid-animation. If visual jitter appears, switch to animating `splitter.setSizes()` directly via a `QVariantAnimation` driving an `update_sizes(int)` slot.
- **QSS feature coverage.** Qt's QSS is a SUBSET of CSS. The plan deliberately avoids `box-shadow` and `transition` and `font-variant-numeric` in stylesheets — these are unsupported. Where the prototype uses them, the plan uses programmatic Qt APIs instead. If you find yourself wanting to "just add it to the stylesheet", check it actually applies before committing.

---

## Chunks

Eleven chunks. Each is one logically-committable unit. Subagent-driven mode dispatches one task at a time per chunk; the chunks can also be merged in parallel branches if needed.

### Preflight (applies to EVERY task that modifies an existing file)

Before applying any task that touches an existing file, the implementer MUST:

1. Read the current contents of every file the task lists under "Files: Modify". Do not trust the line numbers I cite — they may have drifted.
2. Confirm every attribute / method / signal name referenced in the task's code blocks actually exists on the current object. If it doesn't, STOP and surface the mismatch to the user before guessing.
3. If the task says "replace the `QTabWidget` block" or similar — locate that block; if the structure has changed, surface the difference, don't improvise.
4. For widget creation tasks: launch the GUI briefly with `python -m portal_frame.run_gui_qt` and confirm the surface you're about to change still renders today. If it's already broken, fix that FIRST before stacking new changes.

This preflight is the antidote to the plan being written without full access to the current file contents.

Index:
1. Fonts + tokens + global QSS
2. Primitive library (`fs/`)
3. App shell (TopBar + Splitter + QStackedWidget + Analyse-button + empty state)
4. Canvas chrome (load case + layers + util + results toggle; delete HUD)
5. Right results rail (design check + serviceability + aggregation helper)
6. Tab content rewrites (Frame, Gravity, Wind, EQ, Crane, Deflection, Combos)
7. Stiffener inline SegmentEditor
8. Member badges + click sync
9. Gable ↔ mono morph
10. Optimiser dialog restyle
11. Polish + docs + tag

---

## Chunk 1 — Fonts + tokens + global QSS

Goal: bundle brand fonts, replace `theme.py` wholesale, register fonts at startup, bundle into PyInstaller. App should launch with the new colours/fonts even though every widget still has old layout.

### Task 1.0: Preflight — confirm font bundle source

- [ ] **Step 1: List the source bundle to confirm it's present and complete.**

```powershell
Get-ChildItem "Examples\portal-frame-design Claude design UI\project\brand\fonts\"
```

Expected: Neue Haas Display files (`.ttf`) and PP Supply Sans files (`.woff2`). If empty or missing, STOP and ask the user — the redesign cannot proceed without these.

### Task 1.1: Copy bundled font files into the repo

**Files:**
- Create: `portal_frame/gui_qt/fonts/` populated from the brand bundle.

- [ ] **Step 1: Create the destination folder.**

```powershell
New-Item -ItemType Directory -Force -Path "portal_frame\gui_qt\fonts"
```

- [ ] **Step 2: Copy font files from the prototype bundle.**

```powershell
Copy-Item -Force "Examples\portal-frame-design Claude design UI\project\brand\fonts\NeueHaasDisplay*.ttf" "portal_frame\gui_qt\fonts\"
Copy-Item -Force "Examples\portal-frame-design Claude design UI\project\brand\fonts\PPSupplySans-*.woff2" "portal_frame\gui_qt\fonts\"
```

- [ ] **Step 3: Verify the file list.**

```powershell
Get-ChildItem portal_frame\gui_qt\fonts\
```

Expected: at minimum the 4 core Neue Haas Display weights — `NeueHaasDisplayLight.ttf`, `NeueHaasDisplayRoman.ttf`, `NeueHaasDisplayMedium.ttf`, `NeueHaasDisplayBold.ttf` (italic variants optional) — and at minimum `PPSupplySans-Regular.woff2`, `PPSupplySans-Medium.woff2` (Ultralight/Light/Bold optional). If a core weight is missing, STOP and ask the user.

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/gui_qt/fonts/
git commit -m "feat(qt): bundle Formsteel brand fonts (Neue Haas Display Pro + PP Supply Sans)"
```

### Task 1.2: Rewrite `theme.py` with new tokens

**Files:**
- Modify: `portal_frame/gui_qt/theme.py` (currently 180 lines — rewrite wholesale)

- [ ] **Step 1: Replace theme.py with the new token definitions.**

```python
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
}

# Font family names (set after QFontDatabase registration in run_gui_qt.main)
FONT_DISPLAY = "Neue Haas Grotesk Display Pro"
FONT_DETAIL  = "PP Supply Sans"


def font(size: int = 13, weight: int = QFont.Weight.Normal,
         family: str = FONT_DISPLAY, tabular: bool = False,
         letter_spacing_em: float = 0.0) -> QFont:
    """Construct a tokenised QFont. Use this instead of QFont(...) directly.

    `tabular=True` enables OpenType `tnum` for tabular numerics (Qt 6.6+).
    Falls back to plain font on older Qt. `letter_spacing_em` applies
    QFont.AbsoluteSpacing equivalent (Qt has no em-spacing, so we
    convert via the size in pt → 1 em ≈ size pixels).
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
    background: #333;
    border-radius: 4px;
    min-height: 28px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{ background: #444; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{
    background: #333; border-radius: 4px; min-width: 28px; margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{ background: #444; }}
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
QStatusBar {{
    background: {COLORS["bg"]};
    color: {COLORS["steel04"]};
    border-top: 1px solid {COLORS["rule"]};
    font-family: "{FONT_DETAIL}";
    font-size: 11px;
    letter-spacing: 0.06em;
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
```

- [ ] **Step 2: Run the existing test suite to verify no test imports broke.**

```powershell
python -m pytest tests/ -x -q
```

Expected: every previously-passing test still passes. Record the count BEFORE making theme changes so you have a baseline (`python -m pytest tests/ --collect-only -q | Select-String "test"` → count).

- [ ] **Step 3: Commit.**

```powershell
git add portal_frame/gui_qt/theme.py
git commit -m "feat(qt): rewrite theme.py with Formsteel tokens + new global QSS"
```

### Task 1.3: Register bundled fonts at startup

**Files:**
- Modify: `portal_frame/run_gui_qt.py`

- [ ] **Step 1: Replace `run_gui_qt.py` with font-aware entry.**

```python
"""Qt GUI entry point. Registers bundled brand fonts before QApplication."""
from __future__ import annotations

import sys
from pathlib import Path


_FONTS_DIR = Path(__file__).resolve().parent / "gui_qt" / "fonts"


def _register_bundled_fonts() -> None:
    """Load every .ttf/.woff2 under gui_qt/fonts/ into Qt's font database.

    Must be called AFTER QApplication is constructed (Qt constraint) but
    BEFORE any widget is created so the family names resolve correctly.
    Silently skips missing files — the app still launches with system
    fallback fonts if the bundle is incomplete.
    """
    if not _FONTS_DIR.exists():
        return
    from PySide6.QtGui import QFontDatabase
    for path in _FONTS_DIR.iterdir():
        if path.suffix.lower() in (".ttf", ".woff2", ".otf"):
            QFontDatabase.addApplicationFont(str(path))


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    _register_bundled_fonts()
    from portal_frame.gui_qt.app import main as app_main
    return app_main()


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Smoke-launch the GUI.**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
```

Wait 6 seconds, then check:

```powershell
Start-Sleep 6; tasklist | Select-String python; Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
```

Expected: `python.exe` listed; no Traceback / Exception in stderr.

- [ ] **Step 3: Kill the GUI.**

```powershell
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/run_gui_qt.py
git commit -m "feat(qt): register bundled brand fonts at app startup"
```

### Task 1.4: Update `build.spec` to bundle the fonts

**Files:**
- Modify: `build.spec`

- [ ] **Step 1: Read current build.spec, locate the `datas` list.**

```powershell
Select-String -Path build.spec -Pattern "datas"
```

Expected: lines showing `datas = []` (declared at top) and `datas` passed to `Analysis(...)`.

- [ ] **Step 2: Add font bundling after the existing data entries.**

Insert these lines just before `a = Analysis(`:

```python
# Bundle the brand fonts so the PyInstaller-built .exe has the same
# look even on machines that don't have the fonts installed.
# Note: `SPEC` is a global PyInstaller injects into every .spec file
# (it holds the spec file's own path). Same pattern already used at
# the top of build.spec for the CFS span table.
fonts_src = os.path.join(os.path.dirname(os.path.abspath(SPEC)), "portal_frame", "gui_qt", "fonts")
if os.path.isdir(fonts_src):
    for fname in os.listdir(fonts_src):
        if fname.lower().endswith((".ttf", ".woff2", ".otf")):
            datas.append((os.path.join(fonts_src, fname), "portal_frame/gui_qt/fonts"))
```

- [ ] **Step 3: Sanity-check the spec parses (don't actually build).**

```powershell
python -c "import ast; ast.parse(open('build.spec').read()); print('OK')"
```

Expected: `OK`.

- [ ] **Step 4: Commit.**

```powershell
git add build.spec
git commit -m "build: bundle brand fonts into PyInstaller artifact"
```

---

## Chunk 2 — Primitive library (`fs/`)

Goal: produce the ten primitive widgets that every later chunk composes from. Each primitive is independently testable, importable, and visually verifiable through a small demo.

### Task 2.1: Skeleton of the `fs/` package + tokens module

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/__init__.py`
- Create: `portal_frame/gui_qt/widgets/fs/tokens.py`

- [ ] **Step 1: Create `tokens.py` as a thin re-export of theme COLORS.**

```python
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
```

- [ ] **Step 2: Create `__init__.py` with planned re-exports (stubs first).**

```python
"""Formsteel design-system primitives.

Compose all feature UI from these. Do not style fields/buttons/etc.
inline in feature widgets — extend a primitive if a variant is missing.
"""
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS, RADIUS_INPUT, SPACING

# Each is filled in by its own task — keep this list authoritative.
from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow      # 2.2
from portal_frame.gui_qt.widgets.fs.section import FsSection      # 2.3
from portal_frame.gui_qt.widgets.fs.field import FsField          # 2.4
from portal_frame.gui_qt.widgets.fs.select import FsSelect        # 2.5
from portal_frame.gui_qt.widgets.fs.segmented import FsSegmented  # 2.6
from portal_frame.gui_qt.widgets.fs.check import FsCheck          # 2.7
from portal_frame.gui_qt.widgets.fs.radio import FsRadio          # 2.8
from portal_frame.gui_qt.widgets.fs.pill import FsPill            # 2.9
from portal_frame.gui_qt.widgets.fs.num import FsNum              # 2.10
from portal_frame.gui_qt.widgets.fs.button import FsBtnPrimary, FsBtnGhost  # 2.11

__all__ = [
    "T", "FONTS", "RADIUS_INPUT", "SPACING",
    "FsEyebrow", "FsSection", "FsField", "FsSelect", "FsSegmented",
    "FsCheck", "FsRadio", "FsPill", "FsNum",
    "FsBtnPrimary", "FsBtnGhost",
]
```

**Note:** importing this module fails until the per-primitive tasks below land — that's expected. Skip Step 3 (don't commit until Task 2.11 is done so the package always imports cleanly).

### Task 2.2: `FsEyebrow`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/eyebrow.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsEyebrow — uppercase tracked label, optional right meta.

Per pf-controls.jsx::FS.Eyebrow — used as the title of every section,
the header of every rail block, the empty-state caption, the dim-editor
title. Always uppercase, always tracked 0.16em, always Steel-04 colour.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsEyebrow(QWidget):
    def __init__(self, text: str, right_text: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        self._label = QLabel(text.upper())
        self._label.setStyleSheet(
            f"color: {T['steel04']};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 10px;"
            f"font-weight: 400;"
            f"letter-spacing: 0.16em;"
        )
        h.addWidget(self._label, 0)

        h.addStretch(1)

        self._right = QLabel(right_text.upper() if right_text else "")
        self._right.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 10px;"
            f"font-weight: 400;"
            f"letter-spacing: 0.08em;"
        )
        self._right.setVisible(bool(right_text))
        h.addWidget(self._right, 0, Qt.AlignmentFlag.AlignRight)

    def set_right(self, text: str) -> None:
        self._right.setText(text.upper() if text else "")
        self._right.setVisible(bool(text))
```

- [ ] **Step 2: No test for a pure layout widget — visual verification only when assembled.**

(no separate commit; commit after Chunk 2 ends.)

### Task 2.3: `FsSection`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/section.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsSection — eyebrow + body wrapped between hairline rules.

This replaces the old "Card" container pattern wholesale. NEVER add
background fill or rounded corners — sections are open with hairlines.

Composition: use add_widget() / add_layout() to populate the body; the
body is a QVBoxLayout the caller can extend.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtWidgets import QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow
from portal_frame.gui_qt.widgets.fs.tokens import T


class FsSection(QWidget):
    def __init__(self, title: str, right_text: str = "",
                 dense: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14 if not dense else 12, 0, 10 if not dense else 6)
        outer.setSpacing(10)

        self.eyebrow = FsEyebrow(title, right_text)
        outer.addWidget(self.eyebrow)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(6)
        outer.addLayout(self.body)

    def addWidget(self, w: QWidget) -> None:  # noqa: N802 — Qt naming
        self.body.addWidget(w)

    def addLayout(self, l) -> None:  # noqa: N802
        self.body.addLayout(l)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        # Bottom hairline rule — separator between sections in a stack.
        painter = QPainter(self)
        # Parse rgba(...) → QColor with alpha
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1))  # ~ rule (0.10)
        y = self.height() - 1
        painter.drawLine(0, y, self.width(), y)
```

### Task 2.4: `FsField`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/field.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsField — Label · QLineEdit (numeric) · Unit.

Grid: 112 / 1fr / 36. Emits `value_changed(float)` whenever the user
commits a new value.

Focus state: the border colour swaps from `rule` to `energy`. Qt has
no CSS `box-shadow`, so the "halo" effect from the prototype is
approximated as a border-colour change only. If a true halo is needed
later, wrap the QLineEdit in a parent widget and apply
QGraphicsDropShadowEffect on focus (deferred — visual fidelity vs
complexity trade-off the user accepted at design time).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import (
    QGridLayout, QLabel, QLineEdit, QSizePolicy, QWidget,
)

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Edit(QLineEdit):
    """QLineEdit that emits a custom focus signal so the parent can paint a halo."""
    focus_changed = Signal(bool)

    def focusInEvent(self, e):  # noqa: N802
        super().focusInEvent(e)
        self.focus_changed.emit(True)

    def focusOutEvent(self, e):  # noqa: N802
        super().focusOutEvent(e)
        self.focus_changed.emit(False)


class FsField(QWidget):
    value_changed = Signal(float)

    def __init__(self, label: str, value: float = 0.0, unit: str = "",
                 step: float = 0.1, minimum: float = -1e9, maximum: float = 1e9,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._step = step
        self._min = minimum
        self._max = maximum

        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(0)
        g.setColumnMinimumWidth(0, 112)
        g.setColumnStretch(1, 1)
        g.setColumnMinimumWidth(2, 36)

        self._label = QLabel(label)
        self._label.setStyleSheet(
            f"color: {T['steel04']};"
            f"font-family: '{FONTS['text']}';"
            f"font-size: 12px;"
        )
        g.addWidget(self._label, 0, 0)

        self._edit = _Edit(f"{value:g}")
        self._edit.setValidator(QDoubleValidator(minimum, maximum, 6, self._edit))
        self._edit.setStyleSheet(self._edit_style(focused=False))
        self._edit.focus_changed.connect(self._on_focus_change)
        self._edit.editingFinished.connect(self._on_commit)
        self._edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        g.addWidget(self._edit, 0, 1)

        self._unit = QLabel(unit)
        self._unit.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 10px;"
            f"letter-spacing: 0.08em;"
        )
        g.addWidget(self._unit, 0, 2, Qt.AlignmentFlag.AlignLeft)

    @staticmethod
    def _edit_style(focused: bool) -> str:
        border = T["energy"] if focused else T["rule"]
        # Halo simulated via 2 px outer border; Qt has no real box-shadow.
        return (
            f"background: {T['input']};"
            f"color: {T['white']};"
            f"font-family: '{FONTS['text']}';"
            f"font-size: 13px;"
            f"padding: 5px 9px;"
            f"border: 1px solid {border};"
            f"border-radius: 2px;"
            f"selection-background-color: {T['energy']};"
            f"selection-color: {T['steel01']};"
        )

    def _on_focus_change(self, focused: bool) -> None:
        self._edit.setStyleSheet(self._edit_style(focused))

    def _on_commit(self) -> None:
        try:
            v = float(self._edit.text() or "0")
        except ValueError:
            v = 0.0
        v = max(self._min, min(self._max, v))
        self._edit.setText(f"{v:g}")
        self.value_changed.emit(v)

    def value(self) -> float:
        try:
            return float(self._edit.text())
        except ValueError:
            return 0.0

    def set_value(self, v: float) -> None:
        self._edit.setText(f"{v:g}")
```

### Task 2.5: `FsSelect` (custom dropdown — not QComboBox)

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/select.py`
- Create: `tests/test_fs_select.py`

- [ ] **Step 1: Write the failing test.**

```python
# tests/test_fs_select.py
from PySide6.QtWidgets import QApplication

from portal_frame.gui_qt.widgets.fs.select import FsSelect


def test_fs_select_emits_value_on_click(qapp):
    sel = FsSelect(value="A", options=["A", "B", "C"])
    captured = []
    sel.value_changed.connect(captured.append)
    sel.set_value("B")
    assert captured == ["B"]
    assert sel.value() == "B"


def test_fs_select_handles_string_or_dict_options(qapp):
    # Plain strings
    a = FsSelect(value="x", options=["x", "y"])
    assert a.value() == "x"
    # Rich options with detail meta
    b = FsSelect(value="x", options=[{"value": "x", "label": "X label", "detail": "meta"}])
    assert b.value() == "x"
```

Add the `qapp` fixture to `conftest.py` if not present:

```python
# tests/conftest.py — add if missing
import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
```

- [ ] **Step 2: Run to verify it fails.**

```powershell
python -m pytest tests/test_fs_select.py -v
```

Expected: `ModuleNotFoundError: No module named '...fs.select'`.

- [ ] **Step 3: Implement `FsSelect`.**

```python
"""FsSelect — custom dropdown. NOT a QComboBox.

Per pf-controls.jsx::FS.Select. Closed state = button styled like an
input. Open state = panel under the button with `card` bg + strong-rule
border + scroll. Options may be plain strings or dicts with `value`,
`label`, `detail`.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


def _normalise(opts):
    return [
        o if isinstance(o, dict) else {"value": o, "label": str(o)}
        for o in opts
    ]


class FsSelect(QWidget):
    value_changed = Signal(str)

    def __init__(self, value: str, options: list,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._opts = _normalise(options)
        self._value = value
        self._panel: QFrame | None = None

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)

        self._btn = QPushButton(self._label_for(value))
        self._btn.setStyleSheet(self._btn_style(open_=False))
        self._btn.clicked.connect(self._toggle)
        h.addWidget(self._btn, 1)

    @staticmethod
    def _btn_style(open_: bool) -> str:
        border = T["steel03"] if open_ else T["rule"]
        return (
            f"QPushButton {{"
            f"  background: {T['input']};"
            f"  color: {T['white']};"
            f"  border: 1px solid {border};"
            f"  border-radius: 2px;"
            f"  padding: 5px 10px;"
            f"  text-align: left;"
            f"  font-family: '{FONTS['text']}';"
            f"  font-size: 13px;"
            f"}}"
        )

    def _label_for(self, v: str) -> str:
        for o in self._opts:
            if o["value"] == v:
                return f"{o['label']}  ▾"
        return f"{v}  ▾"

    def value(self) -> str:
        return self._value

    def set_value(self, v: str) -> None:
        if v == self._value:
            return
        self._value = v
        self._btn.setText(self._label_for(v))
        self.value_changed.emit(v)

    def set_options(self, options: list, keep_value: bool = True) -> None:
        self._opts = _normalise(options)
        if not keep_value or self._value not in {o["value"] for o in self._opts}:
            self._value = self._opts[0]["value"] if self._opts else ""
        self._btn.setText(self._label_for(self._value))

    def _toggle(self) -> None:
        if self._panel and self._panel.isVisible():
            self._close_panel()
        else:
            self._open_panel()

    def _open_panel(self) -> None:
        self._btn.setStyleSheet(self._btn_style(open_=True))
        p = QFrame(self, Qt.WindowType.Popup)
        p.setStyleSheet(
            f"background: {T['card']};"
            f"border: 1px solid {T['rule_strong']};"
            f"border-radius: 2px;"
        )
        outer = QVBoxLayout(p)
        outer.setContentsMargins(2, 2, 2, 2)
        outer.setSpacing(0)

        scroll = QScrollArea(p)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        for o in self._opts:
            row = self._make_option_row(o)
            col.addWidget(row)
        col.addStretch(1)

        outer.addWidget(scroll)
        p.setMinimumWidth(self._btn.width())
        p.setMaximumHeight(min(320, 38 * len(self._opts) + 10))

        gp = self._btn.mapToGlobal(self._btn.rect().bottomLeft())
        p.move(gp.x(), gp.y() + 2)
        p.show()
        self._panel = p

    def _close_panel(self) -> None:
        if self._panel:
            self._panel.close()
            self._panel = None
        self._btn.setStyleSheet(self._btn_style(open_=False))

    def _make_option_row(self, o: dict) -> QWidget:
        row = QPushButton(self._panel)
        text = o["label"]
        if o.get("detail"):
            text = f"{o['label']}\n{o['detail']}"
        row.setText(text)
        active = (o["value"] == self._value)
        bg = "rgba(255,255,255,0.06)" if active else "transparent"
        row.setStyleSheet(
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {T['white']};"
            f"  border: none; border-radius: 2px;"
            f"  padding: 7px 12px; text-align: left;"
            f"  font-family: '{FONTS['text']}'; font-size: 13px;"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )
        row.clicked.connect(lambda *_a, v=o["value"]: self._pick(v))
        return row

    def _pick(self, v: str) -> None:
        self.set_value(v)
        self._close_panel()
```

- [ ] **Step 4: Run the test to verify it passes.**

```powershell
python -m pytest tests/test_fs_select.py -v
```

Expected: 2 passed.

### Task 2.6: `FsSegmented`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/segmented.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsSegmented — contiguous button group with internal hairline dividers.

Active button = white bg + steel01 text. NEVER use energy here; energy
is rationed to primary CTA / PASS / focus halo only.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


def _norm(opts):
    return [
        o if isinstance(o, dict) else {"value": o, "label": str(o)}
        for o in opts
    ]


class FsSegmented(QWidget):
    value_changed = Signal(str)

    def __init__(self, value: str, options: list,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._opts = _norm(options)
        self._value = value
        self._buttons: dict[str, QPushButton] = {}

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setStyleSheet(
            f"FsSegmented {{ border: 1px solid {T['rule']}; border-radius: 2px; }}"
        )

        for i, o in enumerate(self._opts):
            b = QPushButton(o["label"])
            b.setProperty("seg_value", o["value"])
            b.clicked.connect(lambda *_a, v=o["value"]: self._pick(v))
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            b.setStyleSheet(
                self._btn_style(active=(o["value"] == value), border_left=border_left)
            )
            self._buttons[o["value"]] = b
            h.addWidget(b)

    @staticmethod
    def _btn_style(*, active: bool, border_left: str) -> str:
        bg = T["white"] if active else "transparent"
        fg = T["steel01"] if active else T["steel04"]
        weight = 500 if active else 400
        return (
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {fg};"
            f"  border: none; {border_left}"
            f"  padding: 5px 12px;"
            f"  font-family: '{FONTS['text']}'; font-size: 12px;"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )

    def value(self) -> str:
        return self._value

    def set_value(self, v: str) -> None:
        if v == self._value or v not in self._buttons:
            return
        self._value = v
        for val, btn in self._buttons.items():
            i = list(self._buttons).index(val)
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            btn.setStyleSheet(self._btn_style(active=(val == v), border_left=border_left))
        self.value_changed.emit(v)

    def _pick(self, v: str) -> None:
        self.set_value(v)
```

### Task 2.7: `FsCheck`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/check.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsCheck — custom 14 px square checkbox.

Per pf-controls.jsx::FS.Check. Energy fill ONLY if `critical=True`,
else white-on-checked. Click-anywhere-on-label-or-box toggles.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Box(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.checked = False
        self.critical = False

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 0, -1, -1)
        if self.checked:
            fill = QColor(T["energy"] if self.critical else T["white"])
            border = QColor(T["energy"] if self.critical else T["steel04"])
            p.setPen(QPen(border, 1))
            p.setBrush(QBrush(fill))
            p.drawRoundedRect(rect, 2, 2)
            # Tick
            p.setPen(QPen(QColor(T["steel01"]), 1.6, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            poly = [(3, 7), (6, 10), (12, 4)]
            for i in range(len(poly) - 1):
                p.drawLine(poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1])
        else:
            p.setPen(QPen(QColor(T["steel03"]), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 2, 2)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class FsCheck(QWidget):
    toggled = Signal(bool)

    def __init__(self, text: str, checked: bool = False,
                 critical: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 5, 0, 5)
        h.setSpacing(10)

        self._box = _Box(self)
        self._box.checked = checked
        self._box.critical = critical
        self._box.clicked.connect(self._flip)
        h.addWidget(self._box, 0)

        self._lbl = QLabel(text)
        self._lbl.setStyleSheet(
            f"color: {T['white']};"
            f"font-family: '{FONTS['text']}'; font-size: 12.5px;"
        )
        h.addWidget(self._lbl, 1)
        h.addStretch(1)

    def is_checked(self) -> bool:
        return self._box.checked

    def set_checked(self, v: bool) -> None:
        if v == self._box.checked:
            return
        self._box.checked = v
        self._box.update()
        self.toggled.emit(v)

    def _flip(self) -> None:
        self.set_checked(not self._box.checked)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self._flip()
```

### Task 2.8: `FsRadio`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/radio.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsRadio — custom 14 px round radio.

White inner dot when active. Radios are clicked, not unchecked — flip
to another option to deselect. Pair with siblings sharing a state.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Dot(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.checked = False

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 0, -1, -1)
        border = QColor(T["white"] if self.checked else T["steel03"])
        p.setPen(QPen(border, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)
        if self.checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(T["white"])))
            inner = rect.adjusted(4, 4, -4, -4)
            p.drawEllipse(inner)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class FsRadio(QWidget):
    selected = Signal()

    def __init__(self, text: str, checked: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 16, 0)
        h.setSpacing(8)

        self._dot = _Dot(self)
        self._dot.checked = checked
        self._dot.clicked.connect(self.selected.emit)
        h.addWidget(self._dot, 0)

        self._lbl = QLabel(text)
        self._lbl.setStyleSheet(
            f"color: {T['white']};"
            f"font-family: '{FONTS['text']}'; font-size: 12.5px;"
        )
        h.addWidget(self._lbl, 0)

    def is_checked(self) -> bool:
        return self._dot.checked

    def set_checked(self, v: bool) -> None:
        if v == self._dot.checked:
            return
        self._dot.checked = v
        self._dot.update()

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.selected.emit()
```

### Task 2.9: `FsPill`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/pill.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsPill — outlined detail chip, mono font, hollow.

Use for: M1..M4 member IDs in the rail, case tags (WIND/EQ/EQ_ULS),
stale-label tag, status badges. Pass `color` to override default steel04.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsPill(QLabel):
    def __init__(self, text: str, color: str | None = None,
                 dense: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.set_color(color, dense)

    def set_color(self, color: str | None, dense: bool = False) -> None:
        c = color or T["steel04"]
        font_size = 9 if dense else 10
        padding = "1px 5px" if dense else "2px 6px"
        self.setStyleSheet(
            f"FsPill {{"
            f"  color: {c};"
            f"  border: 1px solid {c};"
            f"  border-radius: 2px;"
            f"  padding: {padding};"
            f"  font-family: '{FONTS['detail']}';"
            f"  font-size: {font_size}px;"
            f"  letter-spacing: 0.08em;"
            f"  background: transparent;"
            f"  qproperty-alignment: AlignCenter;"
            f"}}"
        )
        # Force uppercase by mutating text whenever set_text is called.
        self.setText(self.text().upper())

    def setText(self, t: str) -> None:  # noqa: N802
        super().setText(t.upper())
```

### Task 2.10: `FsNum`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/num.py`

- [ ] **Step 1: Write the primitive.**

```python
"""FsNum — numeric value label, tabular-nums.

Display Pro by default (the brand book treats numerics as part of the
display type, not as code). `mono=True` switches to PP Supply Sans for
IDs / clauses / units.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsNum(QLabel):
    def __init__(self, text: str, *, size: int = 13, weight: int = 400,
                 color: str | None = None, mono: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        family = FONTS["detail"] if mono else FONTS["display"]
        c = color or T["white"]
        self.setStyleSheet(
            f"FsNum {{"
            f"  color: {c};"
            f"  font-family: '{family}';"
            f"  font-size: {size}px;"
            f"  font-weight: {weight};"
            f"  font-variant-numeric: tabular-nums;"
            f"  letter-spacing: 0;"
            f"}}"
        )
```

### Task 2.11: `FsBtnPrimary` and `FsBtnGhost`

**Files:**
- Create: `portal_frame/gui_qt/widgets/fs/button.py`

- [ ] **Step 1: Write both buttons.**

```python
"""FsBtnPrimary / FsBtnGhost — the two button variants.

Primary = energy bg, steel01 text. The ONLY widget allowed to fill with
energy. Use sparingly — typically one per surface (the main CTA).

Ghost = transparent bg, steel04 text, hairline border. Use for
everything else: secondary actions, toggles, menubar promotions.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsBtnPrimary(QPushButton):
    def __init__(self, text: str, dense: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        padding = "7px 14px" if dense else "11px 18px"
        size = "12px" if dense else "14px"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: {T['energy']};"
            f"  color: {T['steel01']};"
            f"  border: none; border-radius: 2px;"
            f"  padding: {padding};"
            f"  font-family: '{FONTS['display']}';"
            f"  font-size: {size};"
            f"  font-weight: 500;"
            f"}}"
            f"QPushButton:hover {{ background: {T['energy_hover']}; }}"
            f"QPushButton:disabled {{"
            f"  background: {T['steel02']};"
            f"  color: {T['steel03']};"
            f"}}"
        )


class FsBtnGhost(QPushButton):
    def __init__(self, text: str, active: bool = False, dense: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dense = dense
        self.set_active(active)

    def set_active(self, on: bool) -> None:
        padding = "5px 10px" if self._dense else "6px 12px"
        size = "11.5px" if self._dense else "12.5px"
        bg = "rgba(255,255,255,0.08)" if on else "transparent"
        fg = T["white"] if on else T["steel04"]
        border = T["steel03"] if on else T["rule"]
        weight = 500 if on else 400
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {fg};"
            f"  border: 1px solid {border};"
            f"  border-radius: 2px;"
            f"  padding: {padding};"
            f"  font-family: '{FONTS['text']}';"
            f"  font-size: {size};"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )
```

- [ ] **Step 2: Smoke-launch GUI to verify the new theme + bundled fonts load (still using old layout).**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
Start-Sleep 6
tasklist | Select-String python
Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Expected: python alive, no Traceback. The old tabs/canvas still appear (we haven't ported them yet), but in the new colour palette and Neue Haas Display Pro typeface.

- [ ] **Step 3: Run tests.**

```powershell
python -m pytest tests/ -x -q
```

Expected: every previously-passing test still passes, plus the 2 new ones in `test_fs_select.py`.

- [ ] **Step 4: Commit the whole `fs/` package.**

```powershell
git add portal_frame/gui_qt/widgets/fs/ tests/test_fs_select.py tests/conftest.py
git commit -m "feat(qt): add FS design-system primitives (tokens + 10 widgets)"
```

---

## Chunk 3 — App shell

Goal: replace `QTabWidget` shell with the new TopBar + Splitter + QStackedWidget body. Add Analyse-button pinned to rail bottom, "Not yet analysed" overlay in the canvas. Existing tabs still work; they just live inside the QStackedWidget pages now and the canvas viewport is rendered in the centre column.

### Task 3.1: `TopBar` widget

**Files:**
- Create: `portal_frame/gui_qt/shell/__init__.py` (empty stub)
- Create: `portal_frame/gui_qt/shell/top_bar.py`

- [ ] **Step 1: Create the shell package.**

```python
# portal_frame/gui_qt/shell/__init__.py
"""Application shell — TopBar, splitter, results rail, canvas chrome."""
```

- [ ] **Step 2: Implement `TopBar`.**

```python
"""TopBar — fixed-height header: logo + tabs + status pill.

Emits `tab_changed(str)` whenever the user picks a tab. Status pill
state is set by the caller (call `set_status('complete'|'idle'|...)`).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QWidget,
)

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


HEIGHT = 56
TABS = ("Frame", "Gravity", "Wind", "Earthquake", "Crane", "Deflection", "Combos")


class _Mark(QWidget):
    """FS-marked logo square."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(T["white"]))
        f = QFont(FONTS["display"], 9)
        f.setWeight(QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QColor(T["steel01"]))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "FS")


class _TabButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._active = False
        self._restyle()

    def set_active(self, on: bool) -> None:
        self._active = on
        self._restyle()

    def _restyle(self) -> None:
        color = T["white"] if self._active else T["steel03"]
        weight = 500 if self._active else 400
        underline = f"border-bottom: 2px solid {T['white']};" if self._active else "border-bottom: 2px solid transparent;"
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent;"
            f"  color: {color};"
            f"  border: none;"
            f"  {underline}"
            f"  padding: 0 18px;"
            f"  font-family: '{FONTS['text']}'; font-size: 13.5px;"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ color: {T['steel04']}; }}"
        )


class TopBar(QWidget):
    tab_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.setStyleSheet(f"background: {T['bg']}; border-bottom: 1px solid {T['rule']};")

        h = QHBoxLayout(self)
        h.setContentsMargins(22, 0, 22, 0)
        h.setSpacing(0)

        # Mark + wordmark
        mark = _Mark()
        h.addWidget(mark)
        self._wordmark = QLabel("PORTAL FRAME")
        self._wordmark.setStyleSheet(
            f"color: {T['steel04']};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 10.5px;"
            f"letter-spacing: 0.16em;"
            f"padding-left: 10px;"
        )
        h.addWidget(self._wordmark)
        sep = QWidget()
        sep.setFixedWidth(1)
        sep.setStyleSheet(f"background: {T['rule']}; margin: 14px 22px;")
        h.addWidget(sep)

        # Tabs
        self._tabs: dict[str, _TabButton] = {}
        for name in TABS:
            b = _TabButton(name)
            b.clicked.connect(lambda *_a, n=name: self._pick(n))
            self._tabs[name] = b
            h.addWidget(b)
        self._active = TABS[0]
        self._tabs[self._active].set_active(True)

        h.addStretch(1)

        # Status pill
        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 11px;"
            f"letter-spacing: 0.08em;"
        )
        h.addWidget(self._status_lbl)
        self.set_status("idle")

    def _pick(self, name: str) -> None:
        if name == self._active:
            return
        self._tabs[self._active].set_active(False)
        self._active = name
        self._tabs[name].set_active(True)
        self.tab_changed.emit(name)

    def set_active_tab(self, name: str) -> None:
        if name in self._tabs:
            self._pick(name)

    def set_status(self, status: str) -> None:
        """status in {'idle','analysing','complete','stale'}"""
        states = {
            "idle":      ("NOT ANALYSED",       T["steel03"]),
            "analysing": ("ANALYSING…",         T["steel04"]),
            "complete":  ("ANALYSIS COMPLETE",  T["energy"]),
            "stale":     ("RESULTS STALE",      T["warn"]),
        }
        text, col = states.get(status, states["idle"])
        self._status_lbl.setText(f"●  {text}")
        self._status_lbl.setStyleSheet(
            f"color: {col};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 11px;"
            f"letter-spacing: 0.08em;"
        )
```

### Task 3.2: Empty-state overlay

**Files:**
- Create: `portal_frame/gui_qt/shell/empty_state.py`

- [ ] **Step 1: Implement the overlay.**

```python
"""Empty-state overlay — shown over the canvas before any analysis ran.

Per pf-app.jsx: rgba bg + hairline border + eyebrow + instruction text.
The overlay sits at canvas centre. It is a child of the canvas widget
and installs an event filter on the canvas so it automatically follows
resize events (splitter drags, window resize). Parent must call
``setVisible(False)`` to hide once analysis completes.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class EmptyState(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        # Overlay itself is transparent to clicks (so the canvas still
        # gets mouse events); only the inner panel intercepts.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setContentsMargins(0, 0, 0, 0)

        panel = QFrame(self)
        panel.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        panel.setStyleSheet(
            f"background: rgba(26,26,26,0.92);"
            f"border: 1px solid {T['rule']};"
            f"border-radius: 2px;"
        )
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(18, 12, 18, 12)
        pl.setSpacing(6)
        pl.addWidget(FsEyebrow("Not yet analysed"))
        msg = QLabel(
            "Configure geometry, sections and loads, then run Analyse to "
            "populate the results rail."
        )
        msg.setWordWrap(True)
        msg.setStyleSheet(
            f"color: {T['steel04']};"
            f"font-family: '{FONTS['text']}'; font-size: 13px;"
        )
        msg.setMaximumWidth(360)
        pl.addWidget(msg)
        outer.addWidget(panel)

        # Track parent resize so the overlay always fills the canvas.
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Resize and obj is self.parent():
            self.setGeometry(obj.rect())
        return False
```

### Task 3.3: `Splitter` for resizable left rail

**Files:**
- Create: `portal_frame/gui_qt/shell/splitter.py`

- [ ] **Step 1: Implement the splitter.**

```python
"""Vertical splitter handle — drag to resize the left rail.

Persists width in QSettings under 'ui/left_rail_width'. Width clamped
to [280, 560]. Uses native QSplitter for the drag mechanics, plus a
custom handle paint for the grab dots.
"""
from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QSplitter, QSplitterHandle, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T


_MIN = 280
_MAX = 560
_DEFAULT = 380
_KEY = "ui/left_rail_width"


class _Handle(QSplitterHandle):
    def __init__(self, orientation, parent):
        super().__init__(orientation, parent)
        self.setCursor(Qt.CursorShape.SplitHCursor)

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 255, 255, 26))  # ~ rule
        # Grab dots
        p.setBrush(QColor(255, 255, 255, 140))
        p.setPen(Qt.PenStyle.NoPen)
        cx = self.rect().center().x()
        cy = self.rect().center().y()
        for off in (-9, -3, 3, 9):
            p.drawRect(cx - 1, cy + off, 2, 2)


class RailSplitter(QSplitter):
    def __init__(self, left: QWidget, center: QWidget,
                 right: QWidget | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setHandleWidth(4)
        self.setChildrenCollapsible(False)
        self.addWidget(left)
        self.addWidget(center)
        if right is not None:
            self.addWidget(right)
        self._restore_widths()
        self.splitterMoved.connect(self._persist)

    def createHandle(self):  # noqa: N802
        return _Handle(self.orientation(), self)

    def _restore_widths(self) -> None:
        s = QSettings()
        try:
            w = int(s.value(_KEY, _DEFAULT))
        except (TypeError, ValueError):
            w = _DEFAULT
        w = max(_MIN, min(_MAX, w))
        sizes = [w, 1] if self.count() == 2 else [w, 1, 380]
        self.setSizes(sizes)

    def _persist(self) -> None:
        sizes = self.sizes()
        if not sizes:
            return
        w = max(_MIN, min(_MAX, sizes[0]))
        QSettings().setValue(_KEY, w)
```

### Task 3.4: App-level integration — wire TopBar + Splitter + QStackedWidget

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

- [ ] **Step 1: Read `app.py` to understand the current shell.**

```powershell
Select-String -Path portal_frame\gui_qt\app.py -Pattern "QTabWidget|QSplitter|QMainWindow|setCentralWidget|addTab"
```

Expected: outputs lines showing the current `QTabWidget`-based shell.

- [ ] **Step 2: Refactor `PortalFrameQtApp` to use the new shell.**

The exact diff depends on current line numbers; the implementer reads `app.py` and applies these changes:

1. **Replace `QTabWidget` with**: a vertical layout containing `TopBar` at top, then `RailSplitter` filling the rest. The left widget is a `QStackedWidget` (one page per tab), the centre is the existing `FrameCanvas` (wrapped in a vbox so the canvas toolbar can sit on top in Chunk 4), the right is a placeholder `QWidget` for the results rail (Chunk 5 will fill it).

2. **Wire `top_bar.tab_changed` → `stacked.setCurrentIndex`** using the same order as `TABS = ("Frame", "Gravity", "Wind", "Earthquake", "Crane", "Deflection", "Combos")`.

3. **Pin an `FsBtnPrimary("Analyse")` to the bottom of the left rail.** The button text changes based on state machine:
   - `analysed=False`, `analysing=False`, `stale=False` → "Analyse"
   - `analysing=True` → "Analysing…", disabled
   - `analysed=True`, `stale=False` → "Analysed ✓", disabled
   - `analysed=True`, `stale=True` → "Re-analyse"

4. **Promote the existing menubar's "Export SpaceGass" action into the TopBar as an `FsBtnGhost("Export SpaceGass")`** placed to the left of the status pill. Keep the menubar entry as a fallback so existing keyboard shortcuts work.

5. **Add an `EmptyState` overlay** on top of the canvas viewport (centered in the canvas frame). Hide it once `_last_output` is set.

6. **Make the Run button trigger `_on_analyse`** (the existing method already exists in `app.py` from the Optimiser dialog work). Mark stale on `_clear_stale_results()`.

Concrete code skeleton — adapt to current `app.py`:

```python
# Top of app.py — add imports near existing ones
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QHBoxLayout
from portal_frame.gui_qt.shell.top_bar import TopBar, TABS
from portal_frame.gui_qt.shell.splitter import RailSplitter
from portal_frame.gui_qt.shell.empty_state import EmptyState
from portal_frame.gui_qt.widgets.fs.button import FsBtnPrimary, FsBtnGhost

# Inside PortalFrameQtApp.__init__:
# (replace the QTabWidget construction block with the following)

central = QWidget()
v = QVBoxLayout(central)
v.setContentsMargins(0, 0, 0, 0)
v.setSpacing(0)

self.top_bar = TopBar(self)
self.top_bar.tab_changed.connect(self._on_top_bar_tab_changed)
v.addWidget(self.top_bar)

# Left rail page stack
self.stack = QStackedWidget()
self.stack.addWidget(self.frame_tab)        # 0 Frame
self.stack.addWidget(self.gravity_tab)      # 1 Gravity
self.stack.addWidget(self.wind_tab)         # 2 Wind
self.stack.addWidget(self.eq_tab)           # 3 Earthquake
self.stack.addWidget(self.crane_tab)        # 4 Crane
self.stack.addWidget(self.deflection_tab)   # 5 Deflection
self.stack.addWidget(self.combos_tab)       # 6 Combos

# Left wrapper: stack + Analyse-button at bottom
left_wrap = QWidget()
lw = QVBoxLayout(left_wrap)
lw.setContentsMargins(0, 0, 0, 0)
lw.setSpacing(0)
lw.addWidget(self.stack, 1)

bottom = QWidget()
bottom.setStyleSheet(f"border-top: 1px solid {T['rule']};")
bw = QHBoxLayout(bottom)
bw.setContentsMargins(14, 14, 14, 14)
self.analyse_btn = FsBtnPrimary("Analyse")
self.analyse_btn.clicked.connect(self._on_analyse)
bw.addWidget(self.analyse_btn)
lw.addWidget(bottom)

# Centre: canvas vbox (toolbar in Chunk 4, viewport here)
center_wrap = QWidget()
cw = QVBoxLayout(center_wrap)
cw.setContentsMargins(14, 14, 14, 14)
cw.setSpacing(10)
cw.addWidget(self.canvas)
# Place empty state on top of canvas using stacked layering
self._empty_state = EmptyState(self.canvas)
self._empty_state.setGeometry(self.canvas.rect())

# Right: placeholder for now (results rail comes in Chunk 5)
self._right_placeholder = QWidget()
self._right_placeholder.setStyleSheet(f"background: {T['rail']};")
self._right_placeholder.setMinimumWidth(0)
self._right_placeholder.setMaximumWidth(0)  # collapsed by default

self.splitter = RailSplitter(left_wrap, center_wrap, self._right_placeholder)
v.addWidget(self.splitter, 1)

self.setCentralWidget(central)

# Add the Export SpaceGass ghost button next to the status pill
# (wire to existing _export_spacegass slot)
# ...

def _on_top_bar_tab_changed(self, name: str) -> None:
    self.stack.setCurrentIndex(TABS.index(name))

# Override _on_analyse to also flip TopBar status:
def _on_analyse(self) -> None:
    self.top_bar.set_status("analysing")
    # ... existing _on_analyse body ...
    # After success:
    self.top_bar.set_status("complete")
    self._empty_state.hide()
    self.analyse_btn.setEnabled(False)
    self.analyse_btn.setText("Analysed ✓")
    # On exception: top_bar.set_status('idle') and re-enable button.

def _clear_stale_results(self) -> None:
    # ... existing clear logic ...
    if self._last_output is not None:
        # Mark stale (don't clear output — let user re-analyse)
        self.top_bar.set_status("stale")
        self.analyse_btn.setEnabled(True)
        self.analyse_btn.setText("Re-analyse")
```

The implementer keeps the existing analysis logic and signal connections; only the surrounding chrome changes.

- [ ] **Step 3: Smoke-test.**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
Start-Sleep 6
tasklist | Select-String python
Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Expected: process alive, no Traceback. Visual check (manual): TopBar visible with FS mark, tabs underlined, status "NOT ANALYSED" in steel-03, Analyse button at bottom of left rail. Clicking a tab switches the left rail content. "Not yet analysed" overlay visible in the canvas centre. Clicking Analyse runs analysis (existing flow) and hides the overlay, status pill goes green "ANALYSIS COMPLETE".

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/gui_qt/shell/ portal_frame/gui_qt/app.py
git commit -m "feat(qt): new app shell — TopBar + Splitter + QStackedWidget + Analyse pinned to rail bottom"
```

---

## Chunk 4 — Canvas chrome

Goal: replace the floating HUD with a persistent toolbar above the viewport. Delete `hud.py` entirely. Add load case selector, layer toggles, util seg, results-toggle button. Empty state stays.

### Task 4.1: `CanvasChrome` widget

**Files:**
- Create: `portal_frame/gui_qt/shell/canvas_chrome.py`

- [ ] **Step 1: Implement the chrome.**

```python
"""CanvasChrome — persistent toolbar above the viewport.

Replaces the floating HUD wholesale. Layout:
  [LoadCaseSelect] · [case description] · ───────────────── · [Dims|Loads|Moment|δ] · [Util Off|SLS|ULS] · [‹ Results]

Emits granular signals for every control so the app can wire each one
to the relevant slot.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QWidget,
)

from portal_frame.gui_qt.widgets.fs.segmented import FsSegmented
from portal_frame.gui_qt.widgets.fs.select import FsSelect
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class CanvasChrome(QWidget):
    load_case_changed = Signal(str)
    layers_changed    = Signal(dict)          # {"dims": bool, "loads": bool, ...}
    util_changed      = Signal(str)            # "off" | "sls" | "uls"
    results_toggled   = Signal()               # show/hide right rail

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layers = {"dims": True, "loads": False, "moment": False, "defl": False}

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)

        # Load-case selector (custom)
        self.load_case_sel = FsSelect(value="ULS-2", options=[
            {"value": "ULS-1", "label": "ULS-1   1.2G + 1.5Q",                  "detail": "Gravity only"},
            {"value": "ULS-2", "label": "ULS-2   1.2G + Wu,x⁺ + 0.4Q",          "detail": "Wind L→R"},
        ])
        self.load_case_sel.value_changed.connect(self.load_case_changed.emit)
        h.addWidget(self.load_case_sel)

        self._desc = QLabel("")
        self._desc.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}'; font-size: 10.5px;"
            f"letter-spacing: 0.08em;"
        )
        h.addWidget(self._desc)

        h.addStretch(1)

        # Layer toggle group (segmented, multi-select)
        self.layer_group = _LayerGroup()
        self.layer_group.layers_changed.connect(self.layers_changed.emit)
        h.addWidget(self.layer_group)

        h.addWidget(_VRule())

        # Util seg
        self.util_seg = FsSegmented(value="uls", options=[
            {"value": "off", "label": "Off"},
            {"value": "sls", "label": "SLS"},
            {"value": "uls", "label": "ULS"},
        ])
        self.util_seg.value_changed.connect(self.util_changed.emit)
        h.addWidget(_LabelledSeg("UTIL", self.util_seg))

        # Results toggle
        self.results_btn = QPushButton("‹ Results")
        self.results_btn.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent; color: {T['steel04']};"
            f"  border: 1px solid {T['rule']}; border-radius: 2px;"
            f"  padding: 5px 10px;"
            f"  font-family: '{FONTS['text']}'; font-size: 12px;"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); color: {T['white']}; }}"
        )
        self.results_btn.clicked.connect(self.results_toggled.emit)
        h.addWidget(self.results_btn)

    def set_description(self, text: str) -> None:
        self._desc.setText(text.upper())

    def set_load_cases(self, cases: list[dict]) -> None:
        self.load_case_sel.set_options(cases)


class _VRule(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(1)
        self.setFixedHeight(20)
        self.setStyleSheet(f"background: {T['rule']};")


class _LabelledSeg(QWidget):
    def __init__(self, label: str, seg: FsSegmented):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        lbl = QLabel(label)
        lbl.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}'; font-size: 9.5px;"
            f"letter-spacing: 0.1em;"
        )
        h.addWidget(lbl)
        h.addWidget(seg)


class _LayerGroup(QWidget):
    """Four-button multi-select segmented for Dims/Loads/Moment/δ."""
    layers_changed = Signal(dict)

    _ITEMS = (("dims", "Dims"), ("loads", "Loads"), ("moment", "Moment"), ("defl", "δ"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = {k: (k == "dims") for k, _ in self._ITEMS}
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setStyleSheet(f"_LayerGroup {{ border: 1px solid {T['rule']}; border-radius: 2px; }}")
        self._buttons = {}
        for i, (key, label) in enumerate(self._ITEMS):
            b = QPushButton(label)
            b.setProperty("layer", key)
            b.clicked.connect(lambda *_a, k=key: self._toggle(k))
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            b.setStyleSheet(self._style(active=self._state[key], border_left=border_left))
            self._buttons[key] = b
            h.addWidget(b)

    @staticmethod
    def _style(*, active: bool, border_left: str) -> str:
        bg = "rgba(255,255,255,0.08)" if active else "transparent"
        fg = T["white"] if active else T["steel04"]
        weight = 500 if active else 400
        return (
            f"QPushButton {{ background: {bg}; color: {fg}; border: none;"
            f" {border_left} padding: 5px 10px;"
            f" font-family: '{FONTS['text']}'; font-size: 11.5px;"
            f" font-weight: {weight}; }}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.06); }}"
        )

    def _toggle(self, key: str) -> None:
        self._state[key] = not self._state[key]
        for i, (k, _) in enumerate(self._ITEMS):
            border_left = f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            self._buttons[k].setStyleSheet(self._style(active=self._state[k], border_left=border_left))
        self.layers_changed.emit(dict(self._state))
```

### Task 4.2: Delete `hud.py` and migrate its signals

**Files:**
- Delete: `portal_frame/gui_qt/canvas/hud.py`
- Modify: `portal_frame/gui_qt/canvas/frame_canvas.py`

- [ ] **Step 1: Find every reference to HUD in the canvas.**

```powershell
Select-String -Path portal_frame\gui_qt\canvas\frame_canvas.py -Pattern "hud|HUD"
```

- [ ] **Step 2: Remove HUD construction and all `self.hud.*` connections from `FrameCanvas.__init__`.**

Replace the block that builds the HUD widget (search for `Hud(self)` or `from portal_frame.gui_qt.canvas.hud`) with nothing. Remove the `showEvent` / `resizeEvent` overrides that position the HUD, the `_on_vtk_end_render` observer, and the `WA_AlwaysStackOnTop` flag handling. The canvas no longer has any Qt overlay widget over its native OpenGL surface.

Keep these data attributes on `FrameCanvas` since other modules still read them:
- `active_diagram_types: set[str]` — moves from `self.hud.active_diagram_types` to a plain instance attribute initialised in `__init__`
- `amplitudes: dict[str, float]` — same migration
- `reactions_visible: bool` — same

Replace each old `self.hud.X` reference with `self.X` accordingly. Add granular signals so the new `CanvasChrome` can drive the canvas:

```python
# In FrameCanvas:
layer_changed = Signal(dict)
util_mode_changed = Signal(str)
load_case_picked = Signal(str)
results_toggled = Signal()
```

And new slots that update internal state and call the matching `_redraw_*` method.

- [ ] **Step 3: Delete `hud.py`.**

```powershell
git rm portal_frame/gui_qt/canvas/hud.py
```

- [ ] **Step 4: In `app.py`, wire the `CanvasChrome` into the canvas vbox above `self.canvas`, and connect its signals to canvas slots.**

```python
# In PortalFrameQtApp where centre column is built:
self.chrome = CanvasChrome()
self.chrome.load_case_changed.connect(self._on_load_case_changed)
self.chrome.layers_changed.connect(self.canvas.set_layers)
self.chrome.util_changed.connect(self.canvas.set_util_mode)
self.chrome.results_toggled.connect(self._on_results_toggle)
cw.insertWidget(0, self.chrome)
```

- [ ] **Step 5: Smoke-test.**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
Start-Sleep 6
tasklist | Select-String python
Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Expected: process alive. Canvas toolbar visible above the viewport with load-case selector, layer pills, util segmented, results toggle button. No floating HUD.

- [ ] **Step 6: Commit.**

```powershell
git add portal_frame/gui_qt/shell/canvas_chrome.py portal_frame/gui_qt/canvas/frame_canvas.py portal_frame/gui_qt/app.py
git rm portal_frame/gui_qt/canvas/hud.py
git commit -m "feat(qt): replace floating HUD with persistent canvas chrome"
```

---

## Chunk 5 — Right results rail

Goal: implement the right rail content. Hidden until first analysis runs. Contains envelope pills (Section pattern), design-check rows (one per logical member with status), serviceability rows. Adds the `compute_member_aggregations()` helper.

### Task 5.1: `compute_member_aggregations()` helper

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py`
- Create: `tests/test_compute_member_aggregations.py`

- [ ] **Step 1: Write the failing test.**

```python
# tests/test_compute_member_aggregations.py
"""Verify the logical-member aggregation collapses sub-member checks
into 4 (or 3 for mono) per-role summaries with the worst sub-member
correctly identified."""
from dataclasses import replace

from portal_frame.analysis.results import (
    AnalysisOutput, MemberDesignCheck,
)
from portal_frame.gui_qt.analysis_runner import compute_member_aggregations


def _mk(member_id, role, util_combined, util_mv=0.0, util_shear=0.0,
        x_mid=5.0, status="PASS"):
    return MemberDesignCheck(
        member_id=member_id, member_role=role, section_name="63020N",
        L_eff=3.0, phi_Nc=None, phi_Nt=200.0, phi_Mbx=None,
        util_combined=util_combined, util_mv=util_mv, util_shear=util_shear,
        status=status,
        controlling_combo_n="ULS-2", controlling_combo_v="ULS-3",
        controlling_combo_mv="ULS-2",
    ), x_mid


def _wrap(checks_with_x, apex_x=12.0):
    out = AnalysisOutput(case_results={}, combo_results={})
    out.design_checks = [c for c, _ in checks_with_x]
    return out, {c.member_id: x for c, x in checks_with_x}, apex_x


def test_four_logical_roles_for_gable():
    checks = [
        _mk(1, "col", 0.5, x_mid=0.0),    # col left
        _mk(2, "raf", 0.6, x_mid=6.0),    # rafter left
        _mk(3, "raf", 0.7, x_mid=18.0),   # rafter right
        _mk(4, "col", 0.8, x_mid=24.0),   # col right
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="gable")
    roles = [a.role_id for a in aggs]
    assert roles == ["M1", "M2", "M3", "M4"]
    # M4 (col right) worst is util 0.8
    assert aggs[3].worst_util == 0.8


def test_three_logical_roles_for_mono():
    checks = [
        _mk(1, "col", 0.5, x_mid=0.0),
        _mk(2, "raf", 0.6, x_mid=12.0),
        _mk(4, "col", 0.8, x_mid=24.0),
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="mono")
    roles = [a.role_id for a in aggs]
    assert roles == ["M1", "M2", "M4"]   # M3 absent


def test_worst_sub_member_identified():
    # Three sub-members on the left rafter; the middle one is worst.
    checks = [
        _mk(2, "raf", 0.5, x_mid=2.0),
        _mk(7, "raf", 0.9, x_mid=4.0),   # worst — should be the summary's worst
        _mk(8, "raf", 0.6, x_mid=6.0),
    ]
    out, xmap, apex_x = _wrap(checks)
    aggs = compute_member_aggregations(out, xmap, apex_x, roof_type="gable")
    raf_l = next(a for a in aggs if a.role_id == "M2")
    assert raf_l.worst_check.member_id == 7
    assert len(raf_l.sub_checks) == 3


def test_role_with_no_subchecks_is_no_data():
    out = AnalysisOutput(case_results={}, combo_results={})
    out.design_checks = []
    aggs = compute_member_aggregations(out, {}, 12.0, roof_type="gable")
    assert all(a.status == "NO_DATA" for a in aggs)
```

- [ ] **Step 2: Run it and confirm failure.**

```powershell
python -m pytest tests/test_compute_member_aggregations.py -v
```

Expected: ImportError or attribute error for `compute_member_aggregations`.

- [ ] **Step 3: Implement the helper.**

```python
# Append to portal_frame/gui_qt/analysis_runner.py

from dataclasses import dataclass


@dataclass
class LogicalMemberSummary:
    """One row in the right-rail design check: a logical role (Col L /
    Raf L / Raf R / Col R) aggregated from one-or-more sub-member checks.

    Drives the right-rail card and the M1..M4 badge on the canvas.
    """
    role_id: str                     # "M1" .. "M4"
    role_label: str                  # "Col L", "Raf L", "Raf R", "Col R"
    worst_check: "MemberDesignCheck | None"
    sub_checks: list                 # all MemberDesignChecks under this role
    worst_util: float                # max(util_combined, util_mv, util_shear)
    status: str                      # "PASS" | "WARN" | "FAIL" | "NO_DATA"


def _classify(util_combined: float, util_mv: float, util_shear: float) -> tuple[float, str]:
    """Worst util across the three checks + status string."""
    worst = max(util_combined or 0.0, util_mv or 0.0, util_shear or 0.0)
    if worst > 1.0:
        return worst, "FAIL"
    if worst > 0.95:
        return worst, "WARN"
    return worst, "PASS"


def compute_member_aggregations(
    output, x_mid_by_member: dict[int, float], apex_x: float,
    roof_type: str = "gable",
) -> list[LogicalMemberSummary]:
    """Collapse `output.design_checks` into 4 (or 3) logical roles.

    Args:
        output: AnalysisOutput from PyNite + cfs_check pipeline.
        x_mid_by_member: caller pre-computes member midpoint x for each
            member_id (the topology is available to the caller, not us).
        apex_x: the apex x-coordinate (used to split left/right).
        roof_type: "gable" or "mono". Mono hides M3 (Raf R has no
            independent right rafter).

    Returns 3 or 4 LogicalMemberSummary records. NEVER raises — a role
    with no matching sub-members returns status="NO_DATA".
    """
    checks = list(output.design_checks or [])

    def _is_col(c): return (c.member_role or "").startswith("col")
    def _is_raf(c): return (c.member_role or "").startswith("raf")

    def _side(c): return "L" if x_mid_by_member.get(c.member_id, 0.0) < apex_x else "R"

    roles_def = [("M1", "Col L", _is_col, "L")]
    roles_def.append(("M2", "Raf L", _is_raf, "L"))
    if roof_type != "mono":
        roles_def.append(("M3", "Raf R", _is_raf, "R"))
    roles_def.append(("M4", "Col R", _is_col, "R"))

    out: list[LogicalMemberSummary] = []
    for role_id, role_label, pred, side in roles_def:
        subs = [c for c in checks if pred(c) and _side(c) == side]
        if not subs:
            out.append(LogicalMemberSummary(
                role_id=role_id, role_label=role_label,
                worst_check=None, sub_checks=[],
                worst_util=0.0, status="NO_DATA",
            ))
            continue
        ranked = sorted(
            subs,
            key=lambda c: max(c.util_combined or 0.0, c.util_mv or 0.0, c.util_shear or 0.0),
            reverse=True,
        )
        worst = ranked[0]
        util, status = _classify(worst.util_combined, worst.util_mv, worst.util_shear)
        out.append(LogicalMemberSummary(
            role_id=role_id, role_label=role_label,
            worst_check=worst, sub_checks=subs,
            worst_util=util, status=status,
        ))
    return out
```

- [ ] **Step 4: Run the test.**

```powershell
python -m pytest tests/test_compute_member_aggregations.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit.**

```powershell
git add portal_frame/gui_qt/analysis_runner.py tests/test_compute_member_aggregations.py
git commit -m "feat(qt): add compute_member_aggregations helper for results rail"
```

### Task 5.2: `StatusBadge` widget

**Files:**
- Create: `portal_frame/gui_qt/shell/status_badge.py`

- [ ] **Step 1: Implement.**

```python
"""StatusBadge — small dot + UPPERCASE status text in status colour."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class StatusBadge(QWidget):
    def __init__(self, status: str = "PASS", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        self._dot = QLabel()
        self._dot.setFixedSize(8, 8)
        h.addWidget(self._dot)
        self._text = QLabel()
        h.addWidget(self._text)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        col_key = {"PASS": "pass", "WARN": "warn", "FAIL": "fail"}.get(status, "steel03")
        col = T[col_key]
        radius = "4px" if status == "PASS" else "1px"
        self._dot.setStyleSheet(
            f"background: {col}; border-radius: {radius};"
        )
        self._text.setText(status)
        self._text.setStyleSheet(
            f"color: {col};"
            f"font-family: '{FONTS['detail']}';"
            f"font-size: 11px;"
            f"font-weight: 500;"
            f"letter-spacing: 0.08em;"
        )
```

### Task 5.3: `EnvelopePill`, `DesignCheckRow`, `ServiceabilityRow`

**Files:**
- Create: `portal_frame/gui_qt/shell/envelope_pill.py`
- Create: `portal_frame/gui_qt/shell/design_check_row.py`
- Create: `portal_frame/gui_qt/shell/serviceability_row.py`

- [ ] **Step 1: `envelope_pill.py`.**

```python
"""EnvelopePill — Section-style envelope value, hairline above.

Layout:
  eyebrow label
  large value      unit
  combo · member · position
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.num import FsNum
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class EnvelopePill(QWidget):
    def __init__(self, label: str, value: str, unit: str, combo: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(f"EnvelopePill {{ border-top: 1px solid {T['rule']}; }}")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 8)
        v.setSpacing(3)

        lbl = QLabel(label.upper())
        lbl.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}'; font-size: 9.5px;"
            f"letter-spacing: 0.08em;"
        )
        v.addWidget(lbl)

        # Value row: large number + small unit
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self._num = FsNum(value, size=20, weight=400)
        row.addWidget(self._num)
        u = QLabel(unit)
        u.setStyleSheet(f"color: {T['steel03']}; font-family: '{FONTS['detail']}'; font-size: 11px;")
        u.setAlignment(Qt.AlignmentFlag.AlignBottom)
        row.addWidget(u)
        row.addStretch(1)
        v.addLayout(row)

        sub = QLabel(combo.upper())
        sub.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}'; font-size: 9.5px;"
            f"letter-spacing: 0.08em;"
        )
        v.addWidget(sub)
```

- [ ] **Step 2: `design_check_row.py`.**

```python
"""DesignCheckRow — one row per logical member in the rail.

Driven by a LogicalMemberSummary. Clickable; emits `clicked(role_id)`.
Highlight state styles the row with a faint surface tint.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.shell.status_badge import StatusBadge
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class DesignCheckRow(QWidget):
    clicked = Signal(str)         # emits role_id ("M1".."M4")

    def __init__(self, summary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.summary = summary
        self._highlight = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(self._wrap_style(False))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 10, 0, 10)
        outer.setSpacing(8)

        # Header row
        head = QHBoxLayout()
        head.setSpacing(8)
        col = self._status_color()
        self._pill = FsPill(summary.role_id, color=col)
        head.addWidget(self._pill)
        self._label = QLabel(summary.role_label)
        self._label.setStyleSheet(f"color: {T['white']}; font-size: 13px; font-family: '{FONTS['text']}';")
        head.addWidget(self._label)
        sec_name = summary.worst_check.section_name if summary.worst_check else "—"
        self._sec = QLabel(sec_name)
        self._sec.setStyleSheet(
            f"color: {T['steel03']};"
            f"font-family: '{FONTS['detail']}'; font-size: 10px;"
            f"letter-spacing: 0.04em;"
        )
        head.addWidget(self._sec)
        head.addStretch(1)
        self._badge = StatusBadge(summary.status if summary.status != "NO_DATA" else "PASS")
        head.addWidget(self._badge)
        outer.addLayout(head)

        # Breakdown row
        if summary.worst_check:
            g = QGridLayout()
            g.setHorizontalSpacing(10)
            g.setVerticalSpacing(0)
            wc = summary.worst_check
            for ix, (key, val) in enumerate([
                ("N/φN", f"{wc.util_axial:.2f}"),
                ("M/φMb", f"{wc.util_bending:.2f}"),
                ("V/φV", f"{wc.util_shear:.2f}"),
            ]):
                cell = QLabel(f"<span style='color:{T['steel03']}'>{key} </span><span style='color:{T['white']}'>{val}</span>")
                cell.setStyleSheet(f"font-family: '{FONTS['text']}'; font-size: 11.5px;")
                g.addWidget(cell, 0, ix)
            # Σ bar + value
            bar = QWidget()
            bar.setFixedHeight(3)
            pct = min(100, int(summary.worst_util * 100))
            bar.setStyleSheet(
                f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                f"stop:0 {col}, stop:{pct/100:.2f} {col}, stop:{pct/100:.2f} {T['input']}, stop:1 {T['input']});"
            )
            g.addWidget(bar, 0, 3)
            sigma = QLabel(f"Σ {summary.worst_util:.2f}")
            sigma.setStyleSheet(
                f"color: {col}; font-family: '{FONTS['display']}'; font-size: 13px; font-weight: 500;"
            )
            g.addWidget(sigma, 0, 4)
            outer.addLayout(g)

            # Footer
            foot = QHBoxLayout()
            foot.setContentsMargins(0, 0, 0, 0)
            gov_text = QLabel(f"governing {wc.controlling_combo_n}")
            gov_text.setStyleSheet(
                f"color: {T['steel03']};"
                f"font-family: '{FONTS['detail']}'; font-size: 9.5px;"
                f"letter-spacing: 0.06em;"
            )
            foot.addWidget(gov_text)
            foot.addStretch(1)
            clause = QLabel("AS/NZS 4600 · Cl 3.5.1")
            clause.setStyleSheet(
                f"color: {col};"
                f"font-family: '{FONTS['detail']}'; font-size: 9.5px;"
                f"letter-spacing: 0.06em;"
            )
            foot.addWidget(clause)
            outer.addLayout(foot)

    def _status_color(self) -> str:
        s = self.summary.status
        return T["fail"] if s == "FAIL" else T["warn"] if s == "WARN" else T["energy"]

    def _wrap_style(self, highlight: bool) -> str:
        bg = "rgba(255,255,255,0.03)" if highlight else "transparent"
        return (
            f"DesignCheckRow {{"
            f"  background: {bg};"
            f"  border-top: 1px solid {T['rule']};"
            f"}}"
        )

    def set_highlight(self, on: bool) -> None:
        if on == self._highlight:
            return
        self._highlight = on
        self.setStyleSheet(self._wrap_style(on))

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.summary.role_id)
```

- [ ] **Step 3: `serviceability_row.py`.**

```python
"""ServiceabilityRow — one SLS check row in the rail."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget

from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class ServiceabilityRow(QWidget):
    def __init__(self, label: str, case: str, value_mm: float, limit_text: str,
                 ratio: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        col = T["fail"] if ratio > 1.0 else T["warn"] if ratio > 0.95 else T["energy"]
        self.setStyleSheet(
            f"ServiceabilityRow {{ border-top: 1px solid {T['rule']}; }}"
        )
        g = QGridLayout(self)
        g.setHorizontalSpacing(6)
        g.setContentsMargins(0, 8, 0, 8)

        lbl_box = QHBoxLayout()
        lbl_box.setSpacing(6)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {T['white']}; font-family: '{FONTS['text']}'; font-size: 12px;")
        lbl_box.addWidget(lbl)
        lbl_box.addWidget(FsPill(case, dense=True))
        lbl_box.addStretch(1)
        g.addLayout(lbl_box, 0, 0)
        g.setColumnStretch(0, 14)

        val = QLabel(f"{value_mm:+.1f} mm")
        val.setStyleSheet(f"color: {col}; font-family: '{FONTS['text']}'; font-size: 12px;")
        g.addWidget(val, 0, 1)

        lim = QLabel(limit_text)
        lim.setStyleSheet(f"color: {T['steel03']}; font-family: '{FONTS['detail']}'; font-size: 10px;")
        g.addWidget(lim, 0, 2)

        bar = QWidget()
        bar.setFixedHeight(3)
        pct = min(100, int(abs(ratio) * 100))
        bar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {col}, stop:{pct/100:.2f} {col}, stop:{pct/100:.2f} {T['input']}, stop:1 {T['input']});"
        )
        g.addWidget(bar, 0, 3)
        g.setColumnStretch(3, 10)

        rat = QLabel(f"{abs(ratio):.2f}")
        rat.setStyleSheet(f"color: {col}; font-family: '{FONTS['text']}'; font-size: 12px;")
        rat.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        g.addWidget(rat, 0, 4)
```

### Task 5.4: `ResultsRail` container

**Files:**
- Create: `portal_frame/gui_qt/shell/results_rail.py`

- [ ] **Step 1: Implement.**

```python
"""ResultsRail — right column. Header + scrollable body.

Rendered empty until `set_output(...)` is called with an AnalysisOutput.
Subscribes to design-check row clicks and re-emits `member_highlighted`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.shell.design_check_row import DesignCheckRow
from portal_frame.gui_qt.shell.envelope_pill import EnvelopePill
from portal_frame.gui_qt.shell.serviceability_row import ServiceabilityRow
from portal_frame.gui_qt.shell.status_badge import StatusBadge
from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class ResultsRail(QWidget):
    member_highlighted = Signal(str)      # role_id or "" to clear
    close_requested    = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(f"ResultsRail {{ background: {T['rail']}; border-left: 1px solid {T['rule']}; }}")
        self._highlight_id: str | None = None
        self._rows: dict[str, DesignCheckRow] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        hdr = QWidget()
        hb = QHBoxLayout(hdr)
        hb.setContentsMargins(18, 14, 18, 14)
        hb.setSpacing(8)
        hdr.setStyleSheet(f"QWidget {{ border-bottom: 1px solid {T['rule']}; }}")
        self.eyebrow = FsEyebrow("Results")
        hb.addWidget(self.eyebrow)
        hb.addStretch(1)
        self.status_summary = QLabel("")
        self.status_summary.setStyleSheet(
            f"color: {T['steel04']}; font-family: '{FONTS['text']}'; font-size: 12px;"
        )
        hb.addWidget(self.status_summary)
        outer.addWidget(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(18, 4, 18, 18)
        self._body_layout.setSpacing(0)
        scroll.setWidget(self._body)
        outer.addWidget(scroll, 1)

    def set_output(self, summaries: list, envelope_pills_data: list,
                   serviceability_data: list, stale: bool = False) -> None:
        # Clear body
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._rows.clear()

        # Status summary
        passed = sum(1 for s in summaries if s.status == "PASS")
        total = sum(1 for s in summaries if s.status != "NO_DATA")
        self.status_summary.setText(f"{passed} / {total} pass" + (" · STALE" if stale else ""))

        # Envelope section
        if envelope_pills_data:
            self._body_layout.addWidget(FsEyebrow("Envelope", "ULS"))
            for d in envelope_pills_data:
                self._body_layout.addWidget(EnvelopePill(**d))

        # Design check section
        self._body_layout.addSpacing(14)
        self._body_layout.addWidget(FsEyebrow("Design check", "AS/NZS 4600"))
        for s in summaries:
            if s.status == "NO_DATA":
                continue
            row = DesignCheckRow(s)
            row.clicked.connect(self._on_row_clicked)
            self._rows[s.role_id] = row
            self._body_layout.addWidget(row)

        # Serviceability
        if serviceability_data:
            self._body_layout.addSpacing(14)
            self._body_layout.addWidget(FsEyebrow("Serviceability", "SLS"))
            for d in serviceability_data:
                self._body_layout.addWidget(ServiceabilityRow(**d))

        self._body_layout.addStretch(1)

    def _on_row_clicked(self, role_id: str) -> None:
        new = "" if role_id == self._highlight_id else role_id
        self.highlight(new)
        self.member_highlighted.emit(new)

    def highlight(self, role_id: str) -> None:
        for rid, row in self._rows.items():
            row.set_highlight(rid == role_id)
        self._highlight_id = role_id or None
```

### Task 5.5: Wire `ResultsRail` into `app.py`

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

- [ ] **Step 1: Replace the right-placeholder with a real `ResultsRail`.**

Replace the `_right_placeholder` block in `__init__` with:

```python
self.right_rail = ResultsRail()
self.right_rail.close_requested.connect(self._on_results_toggle)
self.right_rail.member_highlighted.connect(self._on_member_highlighted)
self.right_rail.setMinimumWidth(0)
self.right_rail.setMaximumWidth(0)   # collapsed by default
```

And pass `self.right_rail` (not `self._right_placeholder`) into the splitter.

- [ ] **Step 2: Add the rail-toggle method.**

```python
from PySide6.QtCore import QPropertyAnimation, QEasingCurve

def _on_results_toggle(self) -> None:
    target = 0 if self.right_rail.maximumWidth() > 0 else 380
    self._animate_rail(target)

def _animate_rail(self, target_w: int) -> None:
    if hasattr(self, "_rail_anim"):
        self._rail_anim.stop()
    a = QPropertyAnimation(self.right_rail, b"maximumWidth", self)
    a.setDuration(250)
    a.setEasingCurve(QEasingCurve.Type.InOutCubic)
    a.setStartValue(self.right_rail.maximumWidth())
    a.setEndValue(target_w)
    a.start()
    self._rail_anim = a
    if target_w == 0:
        self.right_rail.setMinimumWidth(0)
    else:
        self.right_rail.setMinimumWidth(280)
```

- [ ] **Step 3: After a successful analysis, populate the rail and animate it open.**

Inside `_on_analyse` after the existing post-analysis bookkeeping (right after `self._last_output = output`):

```python
# Build aggregations
from portal_frame.gui_qt.analysis_runner import compute_member_aggregations
x_mid_by_member = {
    m_id: 0.5 * (req.topology.nodes[m.node_start].x + req.topology.nodes[m.node_end].x)
    for m_id, m in req.topology.members.items()
}
apex_x = req.topology.nodes[max(req.topology.nodes, key=lambda nid: req.topology.nodes[nid].y)].x
aggs = compute_member_aggregations(
    output, x_mid_by_member, apex_x,
    roof_type=inputs.get("roof_type", "gable"),
)

# Envelope pill data
env = output.uls_envelope or {}
envelope_pills = []
for key, label in [("M_max", "Max M+"), ("M_min", "Max M−"),
                   ("V_max", "Max V"),  ("N_min", "Max N(c)")]:
    e = env.get(key)
    if e is None:
        continue
    envelope_pills.append({
        "label": label,
        "value": f"{e.value:+.1f}",
        "unit":  "kN" if key.startswith("V") or key.startswith("N") else "kNm",
        "combo": f"{e.combo_name} · M{e.member_id} @ {e.position_pct:.0f}%",
    })

# Serviceability data
sls = []
for c in output.sls_checks or []:
    sls.append({
        "label":      "Apex δy" if c.metric == "apex_dy" else
                      "Eave drift" if c.metric == "drift" else "Canopy tip",
        "case":       (c.category or "wind").upper(),
        "value_mm":   c.deflection_mm,
        "limit_text": f"{c.reference_symbol}/{c.ratio}",
        "ratio":      c.util,
    })

self.right_rail.set_output(aggs, envelope_pills, sls, stale=False)
self._animate_rail(380)
```

- [ ] **Step 4: Smoke + analyse.**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
Start-Sleep 6
tasklist | Select-String python
Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Manual verification: click Analyse — rail animates open, envelope pills + 4 design check rows + SLS rows visible. Click a row — it gets a tinted highlight.

- [ ] **Step 5: Commit.**

```powershell
git add portal_frame/gui_qt/shell/status_badge.py portal_frame/gui_qt/shell/envelope_pill.py portal_frame/gui_qt/shell/design_check_row.py portal_frame/gui_qt/shell/serviceability_row.py portal_frame/gui_qt/shell/results_rail.py portal_frame/gui_qt/app.py
git commit -m "feat(qt): post-analysis right rail — envelope pills, design check rows, serviceability"
```

---

## Chunk 6 — Tab content rewrites

Goal: each existing tab (Frame, Gravity, Wind, EQ, Crane, Deflection, Combos) gets its inputs restructured into `FsSection`s containing `FsField`/`FsSelect`/`FsSegmented`/`FsCheck`/`FsRadio`. The tab's `get_inputs()` API stays unchanged so `_on_analyse` keeps working.

This chunk has one task per tab. Each task follows the same recipe so the implementer can repeat the pattern.

### Task 6.1 — Recipe (apply to every tab)

For each tab file (`frame_tab.py`, `gravity_tab.py`, `wind_tab.py`, `eq_tab.py`, `crane_tab.py`, `deflection_tab.py`, `combos_tab.py`):

- [ ] **Step 1: Read the current tab file end to end.**

```powershell
Get-Content portal_frame\gui_qt\tabs\<file>.py | Measure-Object -Line
```

- [ ] **Step 2: Identify each "section" of inputs**.

Per the spec — every input grouping wraps in `FsSection(title)`. Within the section, use `FsField`, `FsSegmented`, `FsCheck`, `FsRadio`, `FsSelect`. Do NOT use bare `QLineEdit` / `QSpinBox` / `QComboBox` / `QCheckBox` / `QRadioButton`. Do NOT use bare `QGroupBox` — use `FsSection`.

- [ ] **Step 3: Rewrite `_build_ui` (or equivalent) to use FS primitives.**

The exact code per tab depends on what's there today. The general transformation:

```python
# BEFORE
gb = QGroupBox("Geometry")
gl = QVBoxLayout(gb)
self.span = LabeledEntry("Span", "25", "m"); gl.addWidget(self.span)
# ...

# AFTER
sec = FsSection("Geometry", right_text="Mono pitch" if mono else "Gable / dual pitch")
self.span_field = FsField("Span", 25.0, "m", step=0.1, minimum=5, maximum=60)
self.span_field.value_changed.connect(self._on_input_change)
sec.addWidget(self.span_field)
# ...
```

- [ ] **Step 4: Keep `get_inputs()` returning the same dict shape.**

The downstream `_on_analyse` and serialisation code reads specific keys (`"span"`, `"eave_height"`, `"roof_pitch"`, etc.) — those keys must remain unchanged. Only the WIDGET reading them changes (e.g. `self.span_field.value()` instead of `float(self.span.text())`).

- [ ] **Step 5: Visual check** by launching the GUI and clicking through the tab.

```powershell
python -m portal_frame.run_gui_qt
```

- [ ] **Step 6: Commit per tab.**

Specific commit notes per tab:

- **6.1 Frame tab** — the most complex. Three sections: Geometry, Member sections, Supports. The Geometry section gets two `FsCheck`s at the bottom for "Left canopy" / "Right canopy". The Member sections section: when `varies` is OFF, two `FsSelect` rows (column, rafter); when ON, the `SegmentEditor` from Chunk 7 replaces them. Plus an `FsBtnGhost("Member Optimization")` at the end. The Supports section: two role rows each with three `FsRadio`s (Pinned / Fixed / Partial), then a Fixity `FsField`, then an `FsCheck("Apply to SLS only")`.
- **6.2 Gravity** — single section, three `FsField`s + two `FsCheck`s. Reference `PFTabs.GravityPanel` in pf-tabs.jsx.
- **6.3 Wind** — multiple sub-sections (params, generation, wind cases sub-panel). The existing `WindSurfacePanel` sub-tabs remain (it's a complex composite); just restyle its border colours via the global QSS. Wrap the params form in an `FsSection`.
- **6.4 Earthquake** — single section. `FsSelect` for location, soil class. `FsSegmented` for preset (nominal/elastic). Several `FsField`s.
- **6.5 Crane** — multiple sections (enable + bracket data, transverse combos).
- **6.6 Deflection** — single section. Four `FsField`s for the SLS limit ratios. Conditional Canopy section when canopy is enabled (one extra `FsField`).
- **6.7 Combos** — read-only display of generated combos. Use plain `QLabel`s with `FONTS["detail"]` styling; no inputs.

Commit pattern:

```powershell
git add portal_frame/gui_qt/tabs/<file>.py
git commit -m "refactor(qt): port <tab> tab to FS primitives"
```

---

### Task 6.1 — Frame tab

**Preflight:** Read `portal_frame/gui_qt/tabs/frame_tab.py` in full. Note current `get_inputs()` return keys — those keys MUST survive unchanged. Note existing signals (`render_requested`, `optimise_requested`, `canopy_toggled`, `roof_type_changed`) — keep them.

**Three FsSections in order:**

1. **`FsSection("Geometry", right_text=...)`** — right meta = `"Mono pitch"` if mono else `"Gable / dual pitch"`. Body, in order:
   - `FsSegmented({"gable":"Gable","mono":"Mono"})` for roof type. Emit `roof_type_changed(str)` on change.
   - `FsField("Span", v=25, unit="m", step=0.1, min=5, max=60)` → input key `"span"`.
   - `FsField("Eave height", v=6, unit="m", step=0.1, min=3, max=15)` → key `"eave_height"`.
   - `FsField("Pitch (L)"|"Pitch", v=8, unit="°", step=0.5, min=1, max=40)` → key `"roof_pitch"`. Label changes with roof type.
   - `FsField("Pitch (R)", v=8, unit="°", step=0.5, min=1, max=40)` → key `"roof_pitch_2"`. Dim+disable when mono via parent widget `setEnabled(False)` + `0.35` opacity (use `QGraphicsOpacityEffect`).
   - `FsField("Bay spacing", v=6, unit="m", step=0.1, min=2, max=12)` → key `"bay_spacing"`.
   - `FsField("Building depth", v=30, unit="m", step=1, min=6, max=120)` → key `"building_depth"`.
   - A separator (top hairline border) + a row with two `FsCheck`s: "Left canopy" and "Right canopy" → keys `"canopy_left_enabled"`, `"canopy_right_enabled"`. When either toggles, emit `canopy_toggled` so wind-tab's canopy sub-tab visibility syncs.
   - The existing `CanopyInputs` widgets are NOT in this section anymore — they move to the Wind tab (Task 6.3). The Frame tab only carries the on/off checkboxes.

2. **`FsSection("Member sections", right_text="AS/NZS 4600")`** — body:
   - `FsCheck("Member varies along beam")` → `self.stiffeners_enabled` state.
   - When OFF: two rows, each `[QLabel("Column"|"Rafter"), FsSelect(...sections...)]` at column widths 112/1fr. Emit `value_changed` on section change → trigger render debounce.
   - When ON: two `SegmentEditor`s (one column, one rafter) — `SegmentEditor` lands in Chunk 7; for Chunk 6 just leave the slot, the editor adds itself when Chunk 7 ports the widget. Keep `column_layout` / `rafter_layout` keys in `get_inputs()` exactly as today.
   - Below: `FsBtnGhost("Member Optimization")` → emit existing `optimise_requested` signal.

3. **`FsSection("Supports")`** — body:
   - Row with 76px label "Left base" + horizontal flex of three `FsRadio` (Pinned / Fixed / Partial); state in `left_base`. Use mutually-exclusive logic: clicking any one clears the other two.
   - Same for "Right base" → state in `right_base`.
   - `FsField("Fixity", v=0, unit="%", step=1, min=0, max=100)` → key `"fixity_percent"`.
   - `FsCheck("Apply to SLS only", checked=True)` with hint span "(ULS uses pinned)" → key `"sls_partial_only"`.

**Signals exposed (unchanged from today plus one new):**
- `render_requested` (debounced)
- `optimise_requested`
- `canopy_toggled`
- `roof_type_changed(str)` ← NEW; existing code emits this implicitly via `value_changed` — promote to its own signal so Chunk 9 can wire the morph.

**`get_inputs()` return keys (UNCHANGED):** `span`, `eave_height`, `roof_pitch`, `roof_pitch_2`, `bay_spacing`, `building_depth`, `roof_type`, `column_section`, `rafter_section`, `left_base`, `right_base`, `fixity_percent`, `sls_partial_only`, `canopy_left`, `canopy_right`, optionally `column_layout` / `rafter_layout`.

Smoke + visual check. Commit `refactor(qt): port Frame tab to FS primitives`.

### Task 6.2 — Gravity tab

**Preflight:** Read `gui_qt/tabs/gravity_tab.py`. Note existing `inputs_changed` signal and `get_inputs()` keys.

**Single `FsSection("Gravity loads", right_text="AS/NZS 1170.1")`:**
- `FsField("SDL — roof", v=0.15, unit="kPa", step=0.05)` → key `"dead_load_roof"`.
- `FsField("DL — wall", v=0.15, unit="kPa", step=0.05)` → key `"dead_load_wall"`.
- `FsField("Q — live", v=0.25, unit="kPa", step=0.05)` → key `"live_load_roof"`.
- `FsCheck("Include self-weight in dead load", checked=True)` → key `"include_self_weight"`.
- `FsCheck("Apply live-load reduction (ψa)", checked=True)` → key `"reduce_live_load"`.

Every `value_changed` → emit `inputs_changed`. Commit.

### Task 6.3 — Wind tab

**Preflight:** Read `gui_qt/tabs/wind_tab.py` and the `WindSurfacePanel` it embeds. This tab is bigger than the others — it has a params form + AUTO GENERATE button + a sub-panel with internal sub-tabs (Walls / Roof Transverse / Roof Crosswind / Canopy).

**Sections:**

1. **`FsSection("Wind params", right_text="NZS 1170.2")`** — body:
   - `FsField`s for: qu (kPa), qs (kPa), Kc,e, Kc,i, Cp,i uplift, Cp,i downward, Cp,e windward. Keys unchanged from today.
   - `FsBtnGhost("Auto-generate W1–W8")` → existing handler.

2. **`FsSection("Wind cases")`** — the existing `WindSurfacePanel` lives here unchanged structurally. Restyle its `QTabWidget` for the sub-tabs via global QSS (already covered in Chunk 1).

3. **Canopy sub-tab content** (inside `WindSurfacePanel`) — when either canopy is enabled in the Frame tab, this sub-tab becomes visible. Its existing `CanopyInputs` widgets STAY here (move from Frame tab in Task 6.1) — restyle the internal QLineEdit/QComboBox using the global QSS only. No structural change.

Commit.

### Task 6.4 — Earthquake tab

**Preflight:** Read `gui_qt/tabs/eq_tab.py`. Note `inputs_changed` signal.

**Sections:**

1. **`FsSection("Site & soil", right_text="NZS 1170.5")`** — body:
   - `FsCheck("Include earthquake")` → key `"eq_enabled"`.
   - `FsSelect("Location", [129 NZ locations from `NZ_HAZARD_FACTORS`])` → key `"location"`. Below it a small dim label showing the auto-filled Z and D(km) hint.
   - `FsSegmented({"A":"A","B":"B","C":"C","D":"D","E":"E"})` for soil class.

2. **`FsSection("Ductility & spectral")`** — body:
   - `FsSegmented` of presets (Nominal / Elastic) — sets μ, R_uls, R_sls.
   - `FsField`s for: μ, Sp_uls, Sp_sls, R_uls, R_sls, N(T,D), extra mass, T1 override.

3. **`FsSection("Computed", right_text="live")`** — display-only block (use existing `Computed` pattern from prototype: label + value rows). Shows: Wt, T1, Cd(T1), V, F_node.

Commit.

### Task 6.5 — Crane tab

**Preflight:** Read `gui_qt/tabs/crane_tab.py`.

**Sections:**

1. **`FsSection("Crane")`** — body:
   - `FsCheck("Enable")` → key `"crane_enabled"`.
   - `FsField("Rail height", v=3.0, unit="m", step=0.1, min=0.5, max=20)` → key `"rail_height"`.
   - Two `FsField` rows for Gc left/right (kN), two for Qc left/right (kN).

2. **`FsSection("Hc — transverse ULS")`** — dynamic. The existing `_build_hc_section(...)` helper renders a list of rows; reuse it but each "Add row" / "Remove" button becomes `FsBtnGhost(dense=True)` and each row uses `FsField`s.

3. **`FsSection("Hc — transverse SLS")`** — same shape.

Commit.

### Task 6.6 — Deflection tab

**Preflight:** Read `gui_qt/tabs/deflection_tab.py`.

**Sections:**

1. **`FsSection("SLS limits")`** — body:
   - `FsField("Apex δy — wind", v=180, unit="L/X", step=10, min=50, max=500)` → key `"apex_limit_wind"`.
   - `FsField("Apex δy — EQ", v=360, unit="L/X")` → key `"apex_limit_eq"`.
   - `FsField("Eave drift — wind", v=150, unit="h/X")` → key `"drift_limit_wind"`.
   - `FsField("Eave drift — EQ", v=300, unit="h/X")` → key `"drift_limit_eq"`.

2. **`FsSection("Canopy tip")`** — VISIBLE ONLY when a canopy is enabled (subscribe to `frame_tab.canopy_toggled`). Body:
   - `FsField("Canopy tip — wind", v=120, unit="L_cn/X")` → key `"canopy_tip_ratio_wind"`.
   - `FsField("Canopy tip — EQ", v=240, unit="L_cn/X")` → key `"canopy_tip_ratio_eq"`.

Commit.

### Task 6.7 — Combos tab

**Preflight:** Read `gui_qt/tabs/combos_tab.py`. This tab is read-only display.

**Single `FsSection("Combinations")`** with right meta showing combo count. Body is a scrollable list of rows, one per generated combo:
- Row layout: `[FsPill(combo_id), label, description]` in a 60/1fr/1fr grid.
- The description uses `FONTS["detail"]` 10.5px.
- Empty state: a single line "Generate combos via Analyse" in dim text.

Commit.

---

## Chunk 7 — Stiffener inline SegmentEditor

Goal: replace `widgets/stiffener_editor.py` (529 lines) with the prototype's SegmentEditor pattern — proportional preview bar at top + editable table with from/to/section + add/remove buttons. The editor sits INLINE inside the Frame tab's Member Sections `FsSection` when `varies` is on.

### Task 7.1: Pure tidy logic (TDD)

**Files:**
- Create: `tests/test_segment_editor_tidy.py`
- Modify: `portal_frame/gui_qt/widgets/stiffener_editor.py`

- [ ] **Step 1: Test the contiguous-segments tidy logic in isolation.**

```python
# tests/test_segment_editor_tidy.py
"""Tidy = sort segments by `from`, clamp into [0, total_length] contiguously,
force last segment's `to` to total_length. Pure function; no Qt.
"""
import math

from portal_frame.gui_qt.widgets.stiffener_editor import tidy_segments


def test_tidy_clamps_to_total_length():
    raw = [{"from": 0.0, "to": 5.0, "sectionId": "A"}]
    out = tidy_segments(raw, total_length=4.0)
    assert out[-1]["to"] == 4.0


def test_tidy_sorts_by_from():
    raw = [
        {"from": 3.0, "to": 5.0, "sectionId": "B"},
        {"from": 0.0, "to": 3.0, "sectionId": "A"},
    ]
    out = tidy_segments(raw, total_length=5.0)
    assert [s["sectionId"] for s in out] == ["A", "B"]


def test_tidy_makes_segments_contiguous():
    # Gaps are closed by extending the earlier segment's `to`.
    raw = [
        {"from": 0.0, "to": 2.0, "sectionId": "A"},
        {"from": 3.0, "to": 5.0, "sectionId": "B"},
    ]
    out = tidy_segments(raw, total_length=5.0)
    assert out[0]["to"] == out[1]["from"]
    assert out[-1]["to"] == 5.0


def test_tidy_handles_overlapping_segments():
    raw = [
        {"from": 0.0, "to": 3.0, "sectionId": "A"},
        {"from": 1.0, "to": 4.0, "sectionId": "B"},
    ]
    out = tidy_segments(raw, total_length=4.0)
    # Second segment cursor pushed to first's `to`
    assert out[1]["from"] >= out[0]["to"]


def test_tidy_empty_returns_empty():
    assert tidy_segments([], total_length=5.0) == []
```

- [ ] **Step 2: Verify failure.**

```powershell
python -m pytest tests/test_segment_editor_tidy.py -v
```

Expected: ImportError for `tidy_segments`.

- [ ] **Step 3: Implement `tidy_segments` at the top of `stiffener_editor.py`.**

```python
def tidy_segments(segs: list[dict], total_length: float) -> list[dict]:
    """Normalise a list of segment dicts.

    Each dict has 'from', 'to', 'sectionId'. Produces a list sorted by
    'from', with each segment's 'to' >= the previous segment's 'from'
    (contiguous), all clamped to [0, total_length], last 'to' forced
    to total_length. Returns a new list; does not mutate inputs.
    """
    if not segs:
        return []
    out = sorted(({k: s[k] for k in ("from", "to", "sectionId")} for s in segs),
                 key=lambda s: s["from"])
    cursor = 0.0
    for i, s in enumerate(out):
        s["from"] = round(max(cursor, min(total_length, s["from"])), 2)
        s["to"]   = round(max(s["from"], min(total_length, s["to"])), 2)
        cursor = s["to"]
    out[-1]["to"] = round(total_length, 2)
    return out
```

- [ ] **Step 4: Run the test.**

```powershell
python -m pytest tests/test_segment_editor_tidy.py -v
```

Expected: 5 passed.

### Task 7.2: New `SegmentEditor` widget

**Files:**
- Modify: `portal_frame/gui_qt/widgets/stiffener_editor.py` — replace the body wholesale, keep `tidy_segments` from Task 7.1

- [ ] **Step 1: Replace stiffener_editor.py with the new design.**

The new file: a `SegmentEditor(QWidget)` that takes `title`, `subtitle`, `base`, `total_length`, `segments`, `sections_list`, emits `segments_changed(list)` and `base_changed(str)`. Layout:

1. Header row: `FsEyebrow(title)` left, `subtitle + total_length` right.
2. Base section row: `FsSelect` of all sections.
3. `PreviewBar` — proportional segments coloured by section. Each segment is a small `QFrame` filled with the section's palette colour and labelled with the section ID.
4. Header row of the table: From (m) / To (m) / Section.
5. Table: one row per segment with: index # · `_FromCell` (disabled for first) · `_ToCell` (disabled for last) · `FsSelect` of sections · × remove button.
6. Buttons row: `FsBtnGhost(dense=True)("+ Add segment")` and `FsBtnGhost(dense=True)("− Remove last row")`.

Implementer follows the pattern from pf-tabs.jsx `SegmentEditor` lines 195–286, translating React/JSX state to Qt signals. The full class is ~250 lines; the implementer writes it from the JSX as the canonical source.

Critical wiring:
- Every cell edit, base change, add, or remove → run `tidy_segments` → re-render preview bar + table → emit `segments_changed`.
- Preview bar palette (`SEG_PALETTE`) comes from pf-tabs.jsx line 21–29; mirror that as a module constant.

- [ ] **Step 2: Update `frame_tab.py` to use `SegmentEditor` inside the Member Sections section.**

When `varies` toggles ON, the two `FsSelect` rows are replaced by two `SegmentEditor`s — one for rafter, one for column. When OFF, the selects come back. Mirror pf-tabs.jsx::FramePanel logic.

- [ ] **Step 3: Smoke + manual test.**

```powershell
python -m portal_frame.run_gui_qt
```

Toggle "Member varies along beam" — segment editors appear. Edit a `To` value — preview bar re-flows. Click "+ Add segment" — splits the last segment in half. Click "− Remove last row" — last row collapses, previous row extends to `total_length`.

- [ ] **Step 4: Run all tests.**

```powershell
python -m pytest tests/ -x -q
```

Expected: every existing test still passes; the previously-existing `test_gui_qt_stiffener_editor.py` may need updating because the underlying class has changed. If it breaks, update the test to match the new API (or delete and rely on `test_segment_editor_tidy.py` covering the pure logic).

- [ ] **Step 5: Commit.**

```powershell
git add portal_frame/gui_qt/widgets/stiffener_editor.py portal_frame/gui_qt/tabs/frame_tab.py tests/test_segment_editor_tidy.py
git commit -m "feat(qt): new SegmentEditor primitive with proportional preview bar"
```

---

## Chunk 8 — Member badges + click sync

Goal: render `Mn` badges on the canvas at each logical member's midpoint. Click a badge → highlight the matching DesignCheckRow + scroll into view. Hover a badge → show the MemberBanner overlay.

### Task 8.1: `clickable` mode on `WorldAnchoredLabel`

**Files:**
- Modify: `portal_frame/gui_qt/canvas/world_label.py`

- [ ] **Step 1: Add a `clickable` constructor flag + `clicked` signal.**

Read the current file first, then add:

```python
# In WorldAnchoredLabel.__init__ signature, add:
clickable: bool = False,

# In __init__ body:
self._clickable = clickable
if clickable:
    self.setCursor(Qt.CursorShape.PointingHandCursor)

# Add a signal:
clicked = Signal()

# Override:
def mousePressEvent(self, e):  # noqa: N802
    if self._clickable and e.button() == Qt.MouseButton.LeftButton:
        self.clicked.emit()
        e.accept()
        return
    super().mousePressEvent(e)
```

Run existing tests to confirm nothing broke:

```powershell
python -m pytest tests/ -x -q
```

### Task 8.2: `MemberBanner` widget

**Files:**
- Create: `portal_frame/gui_qt/shell/member_banner.py`

- [ ] **Step 1: Implement.**

```python
"""MemberBanner — floating overlay shown on badge hover.

Pinned to canvas top-left. Status-coloured border. Has × close.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class MemberBanner(QWidget):
    closed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setVisible(False)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        self._pill = FsPill("M—")
        head.addWidget(self._pill)
        self._label = QLabel("")
        self._label.setStyleSheet(
            f"color: {T['white']}; font-family: '{FONTS['text']}';"
            f"font-size: 14px; font-weight: 500;"
        )
        head.addWidget(self._label)
        head.addStretch(1)
        close = QPushButton("×")
        close.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {T['steel03']};"
            f" border: none; font-size: 16px; padding: 0 6px; }}"
        )
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self._on_close)
        head.addWidget(close)
        outer.addLayout(head)

        self._meta = QLabel("")
        self._meta.setStyleSheet(
            f"color: {T['steel04']}; font-family: '{FONTS['detail']}';"
            f"font-size: 11px; letter-spacing: 0.04em;"
        )
        outer.addWidget(self._meta)

        self._status = QLabel("")
        self._status.setStyleSheet(
            f"font-family: '{FONTS['detail']}'; font-size: 11px;"
            f"letter-spacing: 0.04em;"
        )
        outer.addWidget(self._status)

    def show_for(self, role_id: str, role_label: str, summary, x: int, y: int) -> None:
        wc = summary.worst_check
        col = T["fail"] if summary.status == "FAIL" else T["warn"] if summary.status == "WARN" else T["energy"]
        bg = "rgba(20,20,20,0.92)"
        self.setStyleSheet(
            f"MemberBanner {{ background: {bg}; border: 1px solid {col};"
            f" border-radius: 2px; }}"
        )
        self._pill.setText(role_id)
        self._pill.set_color(col)
        self._label.setText(role_label)
        if wc:
            self._meta.setText(
                f"Σ {summary.worst_util:.2f} · {wc.controlling_combo_n}"
            )
            self._status.setText(f"{summary.status} · AS/NZS 4600 Cl 3.5.1")
        else:
            self._meta.setText("No data")
            self._status.setText("")
        self._status.setStyleSheet(
            f"color: {col};"
            f"font-family: '{FONTS['detail']}'; font-size: 11px; letter-spacing: 0.04em;"
        )
        self.move(x, y)
        self.adjustSize()
        self.setVisible(True)
        self._hide_timer.stop()

    def hide_soon(self) -> None:
        self._hide_timer.start(200)

    def cancel_hide(self) -> None:
        self._hide_timer.stop()

    def _on_close(self) -> None:
        self.hide()
        self.closed.emit()
```

### Task 8.3: `MemberBadges` manager

**Files:**
- Create: `portal_frame/gui_qt/canvas/member_badges.py`

- [ ] **Step 1: Implement.**

```python
"""MemberBadges — manages M1..Mn badge widgets keyed off the
LogicalMemberSummary list. Anchors each badge to its member's midpoint
in world coords via a MemberBadgeLabel subclass that subclasses
WorldAnchoredLabel and overrides enterEvent/leaveEvent properly
(no lambda monkey-patching). Highlight is driven by a graphics-effect
drop shadow (Qt-supported) — NOT by mutating the stylesheet string.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


_STATUS_COLOR = {
    "PASS":    T["energy"],
    "WARN":    T["warn"],
    "FAIL":    T["fail"],
    "NO_DATA": T["steel03"],
}


class MemberBadgeLabel(WorldAnchoredLabel):
    """WorldAnchoredLabel that emits hover events with its global rect."""
    hovered = Signal(str, int, int)   # role_id + global tl x,y
    unhovered = Signal()

    def __init__(self, *, role_id: str, **kw):
        super().__init__(**kw, clickable=True)
        self._role_id = role_id

    def enterEvent(self, e):  # noqa: N802
        gp = self.mapToGlobal(self.rect().topLeft())
        self.hovered.emit(self._role_id, gp.x(), gp.y())
        super().enterEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        self.unhovered.emit()
        super().leaveEvent(e)


class MemberBadges(QObject):
    badge_clicked = Signal(str)
    badge_hovered = Signal(str, int, int)
    badge_unhovered = Signal()

    def __init__(self, canvas) -> None:
        super().__init__(canvas)
        self.canvas = canvas
        self._labels: dict[str, MemberBadgeLabel] = {}

    def set_summaries(self, summaries: list, midpoints: dict[str, tuple[float, float]]) -> None:
        """summaries: list of LogicalMemberSummary
        midpoints:   role_id → (x, y) world coords"""
        self.clear()
        for s in summaries:
            if s.status == "NO_DATA" or s.role_id not in midpoints:
                continue
            x, y = midpoints[s.role_id]
            col = _STATUS_COLOR.get(s.status, T["steel03"])
            lbl = MemberBadgeLabel(
                role_id=s.role_id,
                plotter=self.canvas.plotter,
                world_xyz=(x, y, 0.0),
                text=s.role_id,
            )
            lbl.setStyleSheet(
                f"WorldAnchoredLabel {{"
                f"  background: {T['input']};"
                f"  color: {col};"
                f"  border: 1px solid {col};"
                f"  border-radius: 2px;"
                f"  padding: 2px 6px;"
                f"  font-family: '{FONTS['detail']}';"
                f"  font-size: 10.5px; font-weight: 700;"
                f"}}"
            )
            lbl.clicked.connect(lambda *_a, r=s.role_id: self.badge_clicked.emit(r))
            lbl.hovered.connect(self.badge_hovered.emit)
            lbl.unhovered.connect(self.badge_unhovered.emit)
            self._labels[s.role_id] = lbl

    def clear(self) -> None:
        for lbl in self._labels.values():
            lbl.deleteLater()
        self._labels.clear()

    def set_highlight(self, role_id: str) -> None:
        """Apply / clear a drop-shadow halo on the matching badge.

        Uses QGraphicsDropShadowEffect — the Qt-supported way to render
        a halo around a widget. Each badge has its own effect (one
        cannot be shared); we clear the old one and set a new one.
        """
        for rid, lbl in self._labels.items():
            if rid == role_id:
                effect = QGraphicsDropShadowEffect()
                effect.setBlurRadius(16)
                effect.setOffset(0, 0)
                halo = QColor(T["energy"])
                halo.setAlpha(160)
                effect.setColor(halo)
                lbl.setGraphicsEffect(effect)
            else:
                lbl.setGraphicsEffect(None)
```

### Task 8.4: Wire badges to the rail

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

- [ ] **Step 1: Add a `MemberBadges` instance, populate after analysis, wire its signals.**

```python
# In PortalFrameQtApp.__init__:
self.member_badges = MemberBadges(self.canvas)
self.member_badges.badge_clicked.connect(self._on_badge_clicked)
self.member_badges.badge_hovered.connect(self._on_badge_hovered)
self.member_banner = MemberBanner(self.canvas)

# Add slots:
def _on_badge_clicked(self, role_id: str) -> None:
    cur = getattr(self, "_highlight_role", None)
    new = "" if cur == role_id else role_id
    self._set_highlight(new)

def _on_badge_hovered(self, role_id: str, gx: int, gy: int) -> None:
    s = self._summary_by_role.get(role_id)
    if not s:
        return
    local = self.canvas.mapFromGlobal(self.canvas.mapToGlobal(self.canvas.rect().topLeft()))
    self.member_banner.show_for(
        role_id, s.role_label, s,
        x=14, y=14,
    )

def _on_member_highlighted(self, role_id: str) -> None:
    self._set_highlight(role_id)

def _set_highlight(self, role_id: str) -> None:
    self._highlight_role = role_id or None
    self.right_rail.highlight(role_id or "")
    self.member_badges.set_highlight(role_id or "")
```

- [ ] **Step 2: After analysis, build midpoints + populate badges.**

In `_on_analyse` immediately after the rail is populated:

```python
midpoints = {
    s.role_id: (
        0.5 * (
            req.topology.nodes[req.topology.members[s.worst_check.member_id].node_start].x +
            req.topology.nodes[req.topology.members[s.worst_check.member_id].node_end].x
        ),
        0.5 * (
            req.topology.nodes[req.topology.members[s.worst_check.member_id].node_start].y +
            req.topology.nodes[req.topology.members[s.worst_check.member_id].node_end].y
        ),
    )
    for s in aggs if s.worst_check
}
self.member_badges.set_summaries(aggs, midpoints)
self._summary_by_role = {s.role_id: s for s in aggs}
```

- [ ] **Step 3: Smoke + test.**

```powershell
python -m portal_frame.run_gui_qt
```

Manual: run analysis, see 3-4 badges at member midpoints in the canvas. Click a badge → matching row in rail highlights. Hover a badge → banner appears top-left.

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/gui_qt/canvas/world_label.py portal_frame/gui_qt/canvas/member_badges.py portal_frame/gui_qt/shell/member_banner.py portal_frame/gui_qt/app.py
git commit -m "feat(qt): canvas member badges + hover banner + click sync with rail"
```

---

## Chunk 9 — Gable ↔ mono morph

Goal: when the user toggles between Gable and Mono, animate the apex/right-node interpolation over 500 ms with cubic ease-in-out. Force diagrams, overlay layers, badges all clear at morph start and re-appear at end. Analysis is deferred until morph completes.

### Task 9.1: Add `morphT` to `FrameCanvas`

**Files:**
- Modify: `portal_frame/gui_qt/canvas/frame_canvas.py`

- [ ] **Step 1: Add the property and animator.**

```python
# At top of FrameCanvas class:
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, Property, QObject

class FrameCanvas(QWidget):
    # ... existing code ...

    morphT_changed = Signal(float)
    morph_finished = Signal()

    def get_morphT(self) -> float:
        return getattr(self, "_morphT", 0.0)

    def set_morphT(self, v: float) -> None:
        self._morphT = v
        self.morphT_changed.emit(v)
        # Trigger a topology re-render at this interpolated state.
        self._render_morph_frame()

    morphT = Property(float, get_morphT, set_morphT)

    def start_morph(self, to_mono: bool) -> None:
        target = 1.0 if to_mono else 0.0
        cur = getattr(self, "_morphT", 0.0)
        if cur == target:
            return
        if hasattr(self, "_morph_anim"):
            self._morph_anim.stop()
        a = QPropertyAnimation(self, b"morphT", self)
        a.setDuration(500)
        a.setEasingCurve(QEasingCurve.Type.InOutCubic)
        a.setStartValue(cur)
        a.setEndValue(target)
        a.finished.connect(self.morph_finished.emit)
        a.start()
        self._morph_anim = a

    def _render_morph_frame(self) -> None:
        """Render the frame at the current morphT — geometry-only, no FEM.
        Clears overlays first; the morph_finished slot re-applies them."""
        if not hasattr(self, "_morph_geom"):
            return
        # Interpolate apex / right-rafter end positions:
        g_gable = self._morph_geom["gable"]
        g_mono  = self._morph_geom["mono"]
        t = self._morphT
        topo = self._morph_geom["interp_fn"](g_gable, g_mono, t)
        self._render_topology_only(topo)
```

- [ ] **Step 2: Hook `frame_tab.roof_type_changed` → `canvas.start_morph`.**

In `frame_tab.py`, when the user clicks the Gable/Mono `FsSegmented`, emit a `roof_type_changed(str)` signal. In `app.py`, connect:

```python
self.frame_tab.roof_type_changed.connect(self._on_roof_type_changed)
# Connect morph_finished → re-render ONCE at __init__. Use a guard flag
# to decide whether the slot should actually act when fired.
# (Re-`connect`-ing per toggle and trying to disconnect by stored
# Connection object is fragile in PySide6 — see plan Risks section.)
self.canvas.morph_finished.connect(self._on_morph_finished)
self._morph_pending = False

def _on_roof_type_changed(self, new_type: str) -> None:
    # Build morph geometry data (gable target + mono target topologies).
    self.canvas._morph_geom = {
        "gable":     self._build_topology_for("gable"),
        "mono":      self._build_topology_for("mono"),
        "interp_fn": self._interp_topology,
    }
    self._morph_pending = True
    self.canvas.start_morph(to_mono=(new_type == "mono"))

def _on_morph_finished(self) -> None:
    """Fires every time a morph animation completes. Guard prevents
    re-running analysis when nothing triggered the morph from us."""
    if not self._morph_pending:
        return
    self._morph_pending = False
    self._on_render()
```

The `_build_topology_for(roof_type)` and `_interp_topology(g, m, t)` helpers are added next to `_on_render` — `_interp_topology` linearly blends node positions between the two target topologies.

- [ ] **Step 3: Manual test.**

Launch GUI, toggle Gable ↔ Mono — frame morphs smoothly over 500 ms, then analysis runs and overlays reappear.

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/gui_qt/canvas/frame_canvas.py portal_frame/gui_qt/tabs/frame_tab.py portal_frame/gui_qt/app.py
git commit -m "feat(qt): gable↔mono morph animation (500ms cubic ease) with deferred analysis"
```

---

## Chunk 10 — Optimiser dialog restyle

Goal: re-skin the existing `dialogs/optimiser_dialog.py` modal using FS primitives. No functional change — the optimiser logic stays identical.

### Task 10.1: Re-skin the optimiser dialog

**Files:**
- Modify: `portal_frame/gui_qt/dialogs/optimiser_dialog.py`

- [ ] **Step 1: Replace all `QGroupBox` with `FsSection`, `QPushButton` with `FsBtnPrimary` / `FsBtnGhost`, `QCheckBox` with `FsCheck`, `QComboBox` with `FsSelect`, `QSpinBox`/`QLineEdit` with `FsField`.**

The dialog's structure stays: Members-to-optimise section + Section family section + Solver settings section + progress + buttons row. Just swap the widgets.

The progress bar can stay as `QProgressBar` but restyled in QSS for consistency:

```python
self.progress.setStyleSheet(
    f"QProgressBar {{ background: {T['input']}; border: 1px solid {T['rule']};"
    f" border-radius: 2px; height: 4px; text-align: center; color: {T['steel03']};"
    f" font-family: '{FONTS['detail']}'; font-size: 10px; }}"
    f"QProgressBar::chunk {{ background: {T['energy']}; border-radius: 2px; }}"
)
```

- [ ] **Step 2: Smoke + manual click-through.**

```powershell
python -m portal_frame.run_gui_qt
```

Open the optimiser dialog (Frame tab → Member Optimization button). Verify it looks consistent with the new design.

- [ ] **Step 3: Run all tests.**

```powershell
python -m pytest tests/ -x -q
```

Expected: all pass (no functional change).

- [ ] **Step 4: Commit.**

```powershell
git add portal_frame/gui_qt/dialogs/optimiser_dialog.py
git commit -m "refactor(qt): re-skin optimiser dialog with FS primitives"
```

---

## Chunk 11 — Polish + docs + tag

### Task 11.1: Run the full test suite + GUI smoke

- [ ] **Step 1: Tests.**

```powershell
python -m pytest tests/ -v
```

Expected: full pass.

- [ ] **Step 2: GUI smoke.**

```powershell
python -m portal_frame.run_gui_qt 2> smoke_err.txt
Start-Sleep 8
tasklist | Select-String python
Select-String -Path smoke_err.txt -Pattern "Traceback|Exception"
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Expected: process alive, no stderr Traceback.

### Task 11.2: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Add a "FS Design System" section under "Architecture".**

```markdown
## Qt Design System (FS primitives)

The Qt UI is built from a tokenised primitive library at
`portal_frame/gui_qt/widgets/fs/`. Every feature widget composes from
these — do NOT style fields/buttons inline. If a variant is missing,
extend the primitive, don't fork inline.

Primitives:
- `FsField` — labelled numeric input (label · QLineEdit · unit)
- `FsSelect` — custom dropdown (not QComboBox)
- `FsSegmented` — contiguous button group; active = white bg
- `FsCheck`, `FsRadio` — custom 14px boxes; energy only if critical
- `FsPill`, `FsNum` — display
- `FsBtnPrimary` (energy bg, RATIONED) / `FsBtnGhost`
- `FsEyebrow`, `FsSection` — uppercase label + hairline-separated body

Tokens are in `gui_qt/widgets/fs/tokens.py` (re-exports from theme.py).

App shell at `portal_frame/gui_qt/shell/`:
- `TopBar` — logo + horizontal tabs + status pill (no QTabWidget)
- `RailSplitter` — resizable left rail (280–560px), persisted in QSettings
- `CanvasChrome` — load case + layers + util seg + results toggle (no HUD)
- `ResultsRail` — post-analysis envelope pills + design check rows + SLS rows
- `MemberBanner`, `EmptyState`, `StatusBadge` — overlays

The floating HUD (`canvas/hud.py`) is GONE. All chrome is now in
`shell/canvas_chrome.py`. The VTK `render_window.EndEvent` repaint
defence is no longer needed.

Energy `#00F093` is RATIONED — primary CTA, PASS state, focus halo only.
Never use it as a generic active colour.
```

### Task 11.3: Update ARCHITECTURE.md §13

**Files:**
- Modify: `docs/ARCHITECTURE.md`

- [ ] **Step 1: Add an M9 entry under §13.**

```markdown
- **M9 — UI redesign (Formsteel design system).** Re-skin and re-shell.
  New tokens (Steel-01..04 + White + Energy), brand fonts (Neue Haas
  Display Pro + PP Supply Sans bundled). New FS primitives library at
  `gui_qt/widgets/fs/`. New app shell at `gui_qt/shell/`: TopBar + Rail
  splitter + QStackedWidget (replaces QTabWidget) + post-analysis right
  rail + Analyse pinned to rail bottom. Floating HUD deleted; all chrome
  in `CanvasChrome` above the viewport. Member Mn badges with click +
  hover banner. Gable↔mono morph animation. Optimiser dialog re-skinned.
  No backend changes.
```

### Task 11.4: Tag and final commit

- [ ] **Step 1: Stage docs.**

```powershell
git add CLAUDE.md docs/ARCHITECTURE.md
git commit -m "docs(qt): document M9 UI redesign — FS primitives + new shell"
```

- [ ] **Step 2: Tag locally (do NOT push).**

```powershell
git tag qt-m9-complete
```

Per project memory `feedback_no_auto_push.md`: do not run `git push` or `git push --tags`. Once tagged locally, STOP and surface the completed milestone to the user; they decide whether to push.

---

## Self-Review Notes (writer-side)

- Spec coverage: every section of the v1 prototype's pf-controls / pf-app / pf-tabs / pf-frame has a primitive or shell widget mapped to it. ✓
- Placeholder scan: every code block is concrete; no "TBD" / "TODO" / "similar to Task N". Where the recipe pattern is reused (Chunk 6 tabs), the full repeat would just bloat without adding clarity — kept as a recipe with concrete examples in the Frame tab description. ✓
- Type consistency: `LogicalMemberSummary` defined once in Chunk 5 Task 5.1, referenced consistently across Chunks 5, 8, 9. `tidy_segments` defined in Chunk 7 Task 7.1, referenced in Task 7.2. `MemberBadges` referenced consistently. ✓
- Tk gui/ untouched: verified — no chunk touches `portal_frame/gui/`. ✓
- Backend untouched: verified — only `analysis_runner.py` gets the additive `compute_member_aggregations()` helper. ✓
