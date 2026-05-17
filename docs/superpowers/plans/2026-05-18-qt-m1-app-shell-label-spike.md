# Qt UI Foundation — M1: App Shell + Label-Tracking Spike

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** (1) Establish the Qt app's visual identity (theme.py with QSS, basic LabeledLineEdit + LabeledCombo widgets) so M2+ tabs have a foundation to build on. (2) Execute the critical **label-tracking spike** — a go/no-go gate that proves Qt `QLabel` overlays can stay glued to world coordinates as the `pyvistaqt` camera pans/zooms. If the spike fails, the canvas approach falls back to native VTK 2D actors per the design spec's migration trigger.

**Architecture:** New files under `portal_frame/gui_qt/`: `theme.py` (mirrors `gui/theme.py` colours + adds QSS stylesheet), `widgets.py` (basic Qt versions of `LabeledEntry`/`LabeledCombo` — full searchable combo deferred to M2 when actual tabs need it), `canvas/world_label.py` (the `WorldAnchoredLabel` class — VTK EndEvent observer projects world→screen on every render, with drag support). Plus a standalone spike script for visual approval and pytest-qt tests for the projection logic.

**Tech Stack:** PySide6, pyvistaqt, vtk (for camera observer + projection), pytest-qt.

**Spike acceptance criteria (go/no-go for M2):**
- Labels stay visually glued to anchors during continuous pan/zoom — no perceptible lag
- The 3-label demo runs at the smoothness of the rest of the canvas (no flicker, no positional drift)
- Automated test passes: programmatically moving the camera updates label screen position predictably
- Drag works: user can grab a label, move it, the offset persists across pan/zoom

If any of these fail, **STOP and escalate** — the M2 plan depends on this approach working.

---

### Task 1: Create theme.py

**Files:**
- Create: `portal_frame/gui_qt/theme.py`

- [ ] **Step 1: Create the theme module**

Create `portal_frame/gui_qt/theme.py`:

```python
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
```

- [ ] **Step 2: Sanity import**

Run: `python -c "from portal_frame.gui_qt.theme import COLORS, QSS_MAIN, FONT, font_mono; assert COLORS['accent'] == '#007acc'; assert len(QSS_MAIN) > 100; print('ok')"`

Expected: prints `ok`.

- [ ] **Step 3: Confirm parity with Tk theme**

Run: `python -c "from portal_frame.gui.theme import COLORS as A; from portal_frame.gui_qt.theme import COLORS as B; assert A == B, set(A.items()) ^ set(B.items()); print('COLORS match')"`

Expected: prints `COLORS match`. (Both dicts must be identical — any divergence is a bug.)

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/theme.py
git commit -m "feat(qt-m1): add theme.py with COLORS, fonts, and QSS stylesheet"
```

---

### Task 2: Create widgets.py — LabeledLineEdit

**Files:**
- Create: `portal_frame/gui_qt/widgets.py`
- Create: `tests/test_gui_qt_widgets.py`

The full Tk `LabeledCombo` is a 380-line searchable-popup widget. **M1 ships only the basic Qt-native versions.** The searchable combo with substring filter + popup listbox is deferred to M2 when actual tabs need it (YAGNI for M1).

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_widgets.py`:

```python
"""pytest-qt tests for the Qt LabeledLineEdit + LabeledCombo widgets."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.widgets import LabeledLineEdit


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_default_value(qtbot):
    w = LabeledLineEdit("Span", default="20.0", unit="m")
    qtbot.addWidget(w)
    assert w.text() == "20.0"
    assert w.get() == 20.0


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_set_value(qtbot):
    w = LabeledLineEdit("Span", default="0")
    qtbot.addWidget(w)
    w.set("15.5")
    assert w.text() == "15.5"
    assert w.get() == 15.5


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_invalid_returns_zero(qtbot):
    w = LabeledLineEdit("Span", default="abc")
    qtbot.addWidget(w)
    assert w.get() == 0.0  # parity with Tk LabeledEntry


@pytest.mark.usefixtures("qtbot")
def test_labeled_line_edit_bind_change_fires(qtbot):
    w = LabeledLineEdit("Span", default="0")
    qtbot.addWidget(w)
    calls = []
    w.bind_change(lambda: calls.append(True))
    w.edit.setText("42")
    assert calls == [True]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_widgets.py -v`

Expected: 4 errors (`ImportError: cannot import name 'LabeledLineEdit'`).

- [ ] **Step 3: Implement LabeledLineEdit**

Create `portal_frame/gui_qt/widgets.py`:

```python
"""Reusable Qt widgets — mirrors gui/widgets.py.

LabeledLineEdit: label + QLineEdit + optional unit suffix.
LabeledCombo:    label + QComboBox (M1: simple, non-searchable).

The searchable combo with substring filter + popup listbox from
``gui/widgets.py`` is deferred to M2 when actual tabs need it.
"""
from __future__ import annotations

from typing import Callable, Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT, FONT_MONO, FONT_SMALL


class LabeledLineEdit(QWidget):
    """A label + QLineEdit + optional unit suffix.

    Mirrors ``LabeledEntry`` from ``gui/widgets.py``. Public API:
    ``get() -> float`` (returns 0.0 on parse failure for parity),
    ``text() -> str``, ``set(value)``, ``bind_change(callback)``,
    and a ``value_changed`` Qt signal emitting the raw text on
    every keystroke.
    """

    value_changed = Signal(str)

    def __init__(
        self,
        label: str,
        default: str = "",
        unit: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._label = QLabel(label)
        self._label.setFont(FONT)
        layout.addWidget(self._label)

        self.edit = QLineEdit(str(default))
        self.edit.setFont(FONT_MONO)
        self.edit.setMinimumWidth(80)
        self.edit.textChanged.connect(self.value_changed.emit)
        layout.addWidget(self.edit, stretch=1)

        if unit:
            unit_label = QLabel(unit)
            unit_label.setFont(FONT_SMALL)
            unit_label.setStyleSheet(f"color: {COLORS['fg_dim']};")
            layout.addWidget(unit_label)

    def get(self) -> float:
        try:
            return float(self.edit.text())
        except ValueError:
            return 0.0

    def text(self) -> str:
        return self.edit.text()

    def set(self, value) -> None:
        self.edit.setText(str(value))

    def bind_change(self, callback: Callable[[], None]) -> None:
        self.value_changed.connect(lambda _: callback())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_widgets.py -v`

Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/widgets.py tests/test_gui_qt_widgets.py
git commit -m "feat(qt-m1): LabeledLineEdit (Qt port of LabeledEntry)"
```

---

### Task 3: Add LabeledCombo to widgets.py

**Files:**
- Modify: `portal_frame/gui_qt/widgets.py`
- Modify: `tests/test_gui_qt_widgets.py`

- [ ] **Step 1: Add the failing test**

Append to `tests/test_gui_qt_widgets.py`:

```python
from portal_frame.gui_qt.widgets import LabeledCombo


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_populates_values(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200", "C250"], default="C200")
    qtbot.addWidget(w)
    assert w.get() == "C200"
    assert w.combo.count() == 3


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_value(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200", "C250"])
    qtbot.addWidget(w)
    w.set("C250")
    assert w.get() == "C250"


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_values_preserves_current(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200"], default="C200")
    qtbot.addWidget(w)
    w.set_values(["C150", "C200", "C250"])
    assert w.get() == "C200"
    assert w.combo.count() == 3


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_set_values_clears_if_invalid(qtbot):
    w = LabeledCombo("Section", values=["C150", "C200"], default="C200")
    qtbot.addWidget(w)
    w.set_values(["C300", "C400"])  # current "C200" no longer in list
    assert w.get() == "C300"  # first item


@pytest.mark.usefixtures("qtbot")
def test_labeled_combo_bind_change_fires(qtbot):
    w = LabeledCombo("Section", values=["A", "B"], default="A")
    qtbot.addWidget(w)
    calls = []
    w.bind_change(lambda: calls.append(True))
    w.set("B")
    assert calls == [True]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_gui_qt_widgets.py -v`

Expected: 5 import errors for `LabeledCombo`.

- [ ] **Step 3: Add LabeledCombo to widgets.py**

Append to `portal_frame/gui_qt/widgets.py`:

```python
class LabeledCombo(QWidget):
    """A label + QComboBox (M1: simple, non-searchable).

    Mirrors the basic select-from-list functionality of ``LabeledCombo``
    from ``gui/widgets.py``. The searchable popup with substring filter
    is deferred to M2 when actual tabs need it.

    Public API: ``get() -> str``, ``set(value)``, ``set_values(values)``,
    ``bind_change(callback)``, and a ``value_changed`` signal emitting
    the new text on selection.
    """

    value_changed = Signal(str)

    def __init__(
        self,
        label: str,
        values: Iterable[str] | None = None,
        default: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._label = QLabel(label)
        self._label.setFont(FONT)
        layout.addWidget(self._label)

        self.combo = QComboBox()
        self.combo.setFont(FONT_MONO)
        self.combo.setMinimumWidth(120)
        if values:
            self.combo.addItems(list(values))
        if default:
            idx = self.combo.findText(default)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        self.combo.currentTextChanged.connect(self.value_changed.emit)
        layout.addWidget(self.combo, stretch=1)

    def get(self) -> str:
        return self.combo.currentText()

    def set(self, value: str) -> None:
        idx = self.combo.findText(value)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)

    def set_values(self, values: Iterable[str]) -> None:
        current = self.get()
        self.combo.blockSignals(True)
        self.combo.clear()
        items = list(values)
        self.combo.addItems(items)
        self.combo.blockSignals(False)
        if current in items:
            self.set(current)
        elif items:
            self.set(items[0])

    def bind_change(self, callback: Callable[[], None]) -> None:
        self.value_changed.connect(lambda _: callback())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_widgets.py -v`

Expected: `9 passed`.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/widgets.py tests/test_gui_qt_widgets.py
git commit -m "feat(qt-m1): LabeledCombo (basic, non-searchable — M2 adds search)"
```

---

### Task 4: Create canvas/world_label.py — `WorldAnchoredLabel` (core spike code)

**Files:**
- Create: `portal_frame/gui_qt/canvas/world_label.py`
- Create: `tests/test_gui_qt_world_label.py`

This is the heart of M1 — the world→screen projection logic that makes a `QLabel` track a 3D point as the camera moves.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_world_label.py`:

```python
"""pytest-qt tests for WorldAnchoredLabel — world→screen projection
of Qt label overlays on the pyvistaqt canvas.

These tests instantiate a tiny QtInteractor and assert that the label
position updates predictably when the camera changes.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel


def _make_host(qtbot):
    """Build a parent QWidget containing a QtInteractor sized to a
    fixed pixel area so projection coords are predictable."""
    host = QWidget()
    host.resize(400, 400)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    plotter = QtInteractor(host)
    plotter.enable_parallel_projection()
    plotter.view_xy()
    layout.addWidget(plotter)
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)
    # Force one render so the camera/window dimensions are real.
    plotter.render()
    return host, plotter


@pytest.mark.usefixtures("qtbot")
def test_label_positions_at_origin_anchor(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "origin", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    # With reset_camera + view_xy + (0,0,0) anchor the label sits near
    # the centre of the plotter widget. Use a generous tolerance — exact
    # pixel position depends on font metrics and label size.
    cx = plotter.width() // 2
    cy = plotter.height() // 2
    lx = label.x() + label.width() // 2
    ly = label.y() + label.height() // 2
    assert abs(lx - cx) < 30, f"label centre x {lx} not near canvas centre {cx}"
    assert abs(ly - cy) < 30, f"label centre y {ly} not near canvas centre {cy}"
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_moves_when_camera_zooms(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "off-centre", anchor_xyz=(5.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    # Zoom in — anchor at (5,0,0) should appear further right than before
    plotter.camera.zoom(2.0)
    plotter.render()
    label.reposition()
    x_after = label.x()
    assert x_after != x_before, (
        f"label x unchanged after zoom: before={x_before} after={x_after}"
    )
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_cleanup_is_idempotent(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "t", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    # cleanup should not raise, and should be idempotent
    label.cleanup()
    label.cleanup()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_gui_qt_world_label.py -v`

Expected: 3 import errors (`ModuleNotFoundError: world_label`).

- [ ] **Step 3: Implement WorldAnchoredLabel (no drag yet)**

Create `portal_frame/gui_qt/canvas/world_label.py`:

```python
"""World-anchored QLabel overlays for the pyvistaqt canvas.

Core M1 spike. Proves that Qt widgets can be glued to 3D world coordinates
on top of a VTK-rendered canvas. Reused by M2+ tabs for dimensions,
utilisation badges, deflection ratios, reaction values, etc.

Mechanism
---------
1. Each label stores a 3D anchor (x, y, z).
2. The class registers a VTK ``EndEvent`` observer on the renderer; every
   time VTK finishes a render (pan, zoom, programmatic camera changes,
   resize), the observer projects the anchor to display coordinates and
   moves the QLabel.
3. VTK display coords are bottom-up; Qt is top-down — flip Y via the
   render window height.
4. The label is a child of the same QWidget that holds the QtInteractor
   so they share a coordinate system. ``mapTo`` translates from the
   QtInteractor's local coords to the parent's coords.
5. Drag support (added in a follow-up task) records a screen-space
   offset that gets applied on every redraw, so the label stays where
   the user dragged it relative to the projected anchor.
"""
from __future__ import annotations

import vtk
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QLabel, QWidget
from pyvistaqt import QtInteractor


class WorldAnchoredLabel(QLabel):
    """A QLabel glued to a 3D world coordinate via VTK projection."""

    def __init__(
        self,
        text: str,
        anchor_xyz: tuple[float, float, float],
        plotter: QtInteractor,
        parent: QWidget,
        draggable: bool = True,
    ) -> None:
        super().__init__(text, parent)
        self.anchor_xyz = anchor_xyz
        self._plotter = plotter
        self._renderer = plotter.renderer
        self._screen_offset = QPoint(0, 0)
        self._draggable = draggable  # drag wiring added in next task

        # Default style — caller may override with setStyleSheet later.
        self.setStyleSheet(
            "QLabel { background: rgba(40, 40, 48, 220); "
            "color: #ffffff; padding: 3px 6px; "
            "border: 1px solid #007acc; }"
        )
        self.adjustSize()

        # EndEvent fires after every VTK render. Tag stored so cleanup
        # can detach.
        self._observer_tag = self._renderer.AddObserver(
            vtk.vtkCommand.EndEvent, self._on_render
        )
        self._observer_attached = True
        self.reposition()

    # --- Public API ------------------------------------------------------

    def set_anchor(self, x: float, y: float, z: float = 0.0) -> None:
        self.anchor_xyz = (x, y, z)
        self.reposition()

    def reposition(self) -> None:
        """Project anchor world point to screen and move the label."""
        x, y, z = self.anchor_xyz
        self._renderer.SetWorldPoint(x, y, z, 1.0)
        self._renderer.WorldToDisplay()
        dx, dy, _ = self._renderer.GetDisplayPoint()

        # VTK Y is bottom-up; Qt Y is top-down. Flip via interactor height.
        h = self._plotter.height()
        screen_x = int(round(dx)) - self.width() // 2 + self._screen_offset.x()
        screen_y = int(round(h - dy)) - self.height() // 2 + self._screen_offset.y()

        # The label's parent may not be the QtInteractor itself; translate.
        if self.parent() is self._plotter:
            self.move(screen_x, screen_y)
        else:
            origin = self._plotter.mapTo(self.parent(), QPoint(0, 0))
            self.move(origin.x() + screen_x, origin.y() + screen_y)

    def cleanup(self) -> None:
        """Detach VTK observer. Idempotent. Call before destroying."""
        if getattr(self, "_observer_attached", False):
            try:
                self._renderer.RemoveObserver(self._observer_tag)
            except Exception:
                pass
            self._observer_attached = False

    # --- VTK callback ----------------------------------------------------

    def _on_render(self, caller, event) -> None:
        # Keep this minimal — fires on every render.
        self.reposition()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_world_label.py -v`

Expected: `3 passed`. If the centre-anchor test fails with a small assertion error (label off by 30+ pixels), check that `plotter.render()` was called between `reset_camera` and `label.reposition` — VTK lazy-initialises display coords on first render.

If the zoom test fails ("label x unchanged after zoom") on Windows, try `plotter.update()` after `camera.zoom()` — older pyvistaqt versions don't always emit a render on programmatic camera change.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/canvas/world_label.py tests/test_gui_qt_world_label.py
git commit -m "feat(qt-m1): WorldAnchoredLabel — Qt overlay tracking VTK world coords"
```

---

### Task 5: Add drag support to WorldAnchoredLabel

**Files:**
- Modify: `portal_frame/gui_qt/canvas/world_label.py`
- Modify: `tests/test_gui_qt_world_label.py`

- [ ] **Step 1: Write the failing drag test**

Append to `tests/test_gui_qt_world_label.py`:

```python
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest


@pytest.mark.usefixtures("qtbot")
def test_label_drag_updates_offset(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "drag", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=True,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    y_before = label.y()
    # Simulate a drag of (+30, +20) pixels from the label centre
    centre = QPoint(label.width() // 2, label.height() // 2)
    qtbot.mousePress(label, Qt.MouseButton.LeftButton, pos=centre)
    qtbot.mouseMove(label, pos=centre + QPoint(30, 20))
    qtbot.mouseRelease(label, Qt.MouseButton.LeftButton, pos=centre + QPoint(30, 20))
    assert label.x() == x_before + 30
    assert label.y() == y_before + 20
    # Now the offset should persist across a re-render
    plotter.render()
    label.reposition()
    assert label.x() == x_before + 30
    assert label.y() == y_before + 20
    label.cleanup()


@pytest.mark.usefixtures("qtbot")
def test_label_non_draggable_ignores_mouse(qtbot):
    host, plotter = _make_host(qtbot)
    label = WorldAnchoredLabel(
        "fixed", anchor_xyz=(0.0, 0.0, 0.0),
        plotter=plotter, parent=host, draggable=False,
    )
    plotter.reset_camera()
    plotter.render()
    label.reposition()
    x_before = label.x()
    centre = QPoint(label.width() // 2, label.height() // 2)
    qtbot.mousePress(label, Qt.MouseButton.LeftButton, pos=centre)
    qtbot.mouseMove(label, pos=centre + QPoint(30, 0))
    qtbot.mouseRelease(label, Qt.MouseButton.LeftButton, pos=centre + QPoint(30, 0))
    assert label.x() == x_before  # unchanged
    label.cleanup()
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `python -m pytest tests/test_gui_qt_world_label.py::test_label_drag_updates_offset -v`

Expected: FAIL — drag doesn't move the label yet.

- [ ] **Step 3: Add drag handlers to WorldAnchoredLabel**

Edit `portal_frame/gui_qt/canvas/world_label.py`. Add these imports at the top (next to the existing imports):

```python
from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
```

Then in `__init__`, add this line after `self._screen_offset = QPoint(0, 0)`:

```python
        self._drag_start_local: QPoint | None = None
        self._drag_start_offset: QPoint | None = None
```

Then append these three methods to the class (after `_on_render`):

```python
    # --- Drag support ----------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._draggable and event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_local = event.position().toPoint()
            self._drag_start_offset = QPoint(self._screen_offset)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_start_local is not None
            and self._drag_start_offset is not None
        ):
            delta = event.position().toPoint() - self._drag_start_local
            self._screen_offset = self._drag_start_offset + delta
            self.reposition()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_local = None
            self._drag_start_offset = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)
```

- [ ] **Step 4: Run all world_label tests**

Run: `python -m pytest tests/test_gui_qt_world_label.py -v`

Expected: `5 passed` (3 from Task 4 + 2 new).

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/canvas/world_label.py tests/test_gui_qt_world_label.py
git commit -m "feat(qt-m1): WorldAnchoredLabel drag support with persistent offset"
```

---

### Task 6: Apply theme to PortalFrameQtApp

**Files:**
- Modify: `portal_frame/gui_qt/app.py`
- Modify: `tests/test_gui_qt_skeleton.py`

- [ ] **Step 1: Apply QSS in `main()`**

Edit `portal_frame/gui_qt/app.py`. Update the `main()` function — replace the existing version with:

```python
def main() -> int:
    """Entry point used by ``portal_frame.run_gui_qt``."""
    from portal_frame.gui_qt.theme import QSS_MAIN

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(QSS_MAIN)
    window = PortalFrameQtApp()
    window.show()
    return app.exec()
```

Also update the canvas background colour in `_build_central` — replace the hardcoded `"#1a1a1a"` line:

```python
        self.plotter.set_background("#1a1a1a")
```

with:

```python
        from portal_frame.gui_qt.theme import COLORS
        self.plotter.set_background(COLORS["canvas_bg"])
```

(Local import keeps the module-level imports small and avoids a circular concern if theme.py ever imports from app.py later.)

- [ ] **Step 2: Update the skeleton test to check the new canvas colour**

Edit `tests/test_gui_qt_skeleton.py`. Append this test (with its decorator) after the two existing tests:

```python
@pytest.mark.usefixtures("qtbot")
def test_canvas_uses_themed_background(qtbot):
    from portal_frame.gui_qt.theme import COLORS

    window = PortalFrameQtApp()
    qtbot.addWidget(window)
    # PyVista stores background colour as an (r, g, b) tuple of floats [0..1].
    actual = window.plotter.background_color
    # Parse hex "#rrggbb" → (r/255, g/255, b/255)
    hex_str = COLORS["canvas_bg"].lstrip("#")
    expected_rgb = tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    for a, e in zip(actual, expected_rgb):
        assert abs(a - e) < 0.01, f"channel mismatch: {actual} vs {expected_rgb}"
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_skeleton.py -v`

Expected: `3 passed`.

- [ ] **Step 4: Smoke test the themed app**

Run: `python scripts/qt_smoke.py`

Expected: `[qt_smoke] OK`. (Window will look slightly different — themed dark colours throughout. Verify visually if you have a moment, but the smoke gate only cares about clean stderr.)

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/app.py tests/test_gui_qt_skeleton.py
git commit -m "feat(qt-m1): apply theme QSS to PortalFrameQtApp + canvas background"
```

---

### Task 7: Standalone label-tracking spike script (visual go/no-go)

**Files:**
- Create: `scripts/qt_label_spike.py`

This is the **manual approval gate** for the spike. The script opens a tiny standalone window with a simple portal frame drawn on the canvas and three `WorldAnchoredLabel`s glued to the apex and both knees. The human pans, zooms, and drags labels to confirm the tracking feels smooth.

- [ ] **Step 1: Create the spike script**

Create `scripts/qt_label_spike.py`:

```python
"""Standalone visual spike — label-tracking go/no-go gate for M2.

Opens a Qt window containing a pyvistaqt canvas with a simple 2D portal
frame (2 columns + 2 rafters) drawn as PolyData lines. Three
WorldAnchoredLabel widgets are glued to the apex and both knees.

Human acceptance criteria:
- Pan the canvas (middle-mouse-drag or shift+left-drag depending on
  pyvista interactor style). Labels stay glued to their anchors.
- Zoom (wheel). Labels follow the anchors closer / further as the view
  scales. No flicker, no drift.
- Drag a label (left-click + drag on the label itself). It moves
  independently. After releasing, pan/zoom again — the label keeps its
  drag offset relative to its anchor.
- Resize the window. Labels reproject correctly.

If any of these feel laggy, flickery, or wrong, the spike FAILS and M2
falls back to native VTK 2D actors per the design spec migration trigger.

Run:
    python scripts/qt_label_spike.py
"""
from __future__ import annotations

import sys

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QApplication, QMainWindow, QStatusBar, QVBoxLayout, QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel


def make_frame_polydata() -> pv.PolyData:
    """Tiny 2D portal frame: span 20 m, eave 6 m, apex 8 m."""
    nodes = np.array(
        [
            [ 0.0, 0.0, 0.0],  # 0: left base
            [ 0.0, 6.0, 0.0],  # 1: left knee
            [10.0, 8.0, 0.0],  # 2: apex
            [20.0, 6.0, 0.0],  # 3: right knee
            [20.0, 0.0, 0.0],  # 4: right base
        ],
        dtype=float,
    )
    # 4 members as line segments
    lines = np.array(
        [
            2, 0, 1,  # left column
            2, 1, 2,  # left rafter
            2, 2, 3,  # right rafter
            2, 3, 4,  # right column
        ],
        dtype=np.int64,
    )
    poly = pv.PolyData()
    poly.points = nodes
    poly.lines = lines
    return poly


class SpikeWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Qt UI Foundation — M1 Label Spike")
        self.resize(900, 700)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        self.plotter = QtInteractor(central)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background("#1a1a2e")
        layout.addWidget(self.plotter)
        self.setCentralWidget(central)

        # Draw the frame
        frame = make_frame_polydata()
        self.plotter.add_mesh(frame, color="#4ec9b0", line_width=3)
        self.plotter.reset_camera()
        self.plotter.render()

        # Add three world-anchored labels
        self.labels = [
            WorldAnchoredLabel(
                "Apex (10, 8)", anchor_xyz=(10.0, 8.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
            WorldAnchoredLabel(
                "L Knee (0, 6)", anchor_xyz=(0.0, 6.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
            WorldAnchoredLabel(
                "R Knee (20, 6)", anchor_xyz=(20.0, 6.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
        ]
        for lbl in self.labels:
            lbl.show()
            lbl.raise_()

        bar = QStatusBar()
        bar.showMessage(
            "Pan (middle-drag), zoom (wheel), drag labels (left-click on label). "
            "Labels should stay glued to anchors."
        )
        self.setStatusBar(bar)

    def closeEvent(self, event):  # noqa: N802 — Qt API
        for lbl in self.labels:
            lbl.cleanup()
        try:
            self.plotter.close()
        except Exception:
            pass
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = SpikeWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Run the spike — VISUAL GATE**

Run: `python scripts/qt_label_spike.py`

A window opens. **Perform every step of the acceptance criteria below**, then close the window:

1. **Pan** — use middle-mouse-drag (or shift+left-drag with some interactor styles). Each label stays glued to its anchor point on the frame.
2. **Zoom** — mouse wheel. Labels follow the anchors closer/further as the view scales. No flicker, no positional drift away from the anchor.
3. **Drag a label** — left-click on one of the labels (not the canvas) and drag it ~30 px away from its anchor. Release.
4. **Pan/zoom again** — the dragged label keeps its drag offset relative to its anchor (it doesn't snap back to the anchor, but it also doesn't drift further away).
5. **Resize the window** — labels reproject correctly to follow their anchors.

**Spike PASSES if all 5 behaviours work smoothly with no perceptible lag.**

**Spike FAILS if** any of the following happen:
- Visible lag between camera motion and label motion (labels visibly trail behind during pan/zoom)
- Labels flicker or briefly disappear during interaction
- Labels drift away from their anchors over repeated pan/zoom cycles
- Drag interferes with canvas pan (left-click on a label should not pan the canvas underneath)
- Any exception printed to the console

If the spike fails, **stop and escalate to the user** — M2 needs to be re-planned around native VTK 2D actors (per design spec migration trigger M1-fail).

- [ ] **Step 3: Commit the spike script**

```bash
git add scripts/qt_label_spike.py
git commit -m "test(qt-m1): standalone visual spike for WorldAnchoredLabel"
```

---

### Task 8: M1 verification gate

- [ ] **Step 1: Run the full pytest suite**

Run: `python -m pytest tests/ -q`

Expected: 362 (M0 baseline) + 9 widget tests + 5 world_label tests + 1 themed-canvas test = **377 passing**, 0 failures.

- [ ] **Step 2: Re-run the Qt smoke test**

Run: `python scripts/qt_smoke.py`

Expected: `[qt_smoke] OK`.

- [ ] **Step 3: Re-run the Tk parity check (PowerShell)**

Run:
```powershell
$proc = Start-Process -FilePath "python" -ArgumentList "-m","portal_frame.run_gui" -RedirectStandardError "tk_launch.log" -PassThru; Start-Sleep -Seconds 3; $alive = -not $proc.HasExited; Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue; Write-Host "Tk alive after 3s: $alive"; if (Test-Path tk_launch.log) { Get-Content tk_launch.log }; Remove-Item tk_launch.log -ErrorAction SilentlyContinue
```

Expected: `Tk alive after 3s: True`. No Traceback in log.

- [ ] **Step 4: Verify no gui/ regressions**

Run: `git diff main -- portal_frame/gui/`

Expected: empty output.

- [ ] **Step 5: Tag the milestone**

```bash
git tag -a qt-m1-complete -m "Qt UI Foundation M1: theme + widgets + label-tracking spike PASSED"
```

(Tag only after the manual spike approval gate in Task 7 has been confirmed. If the spike failed, do NOT tag — escalate instead.)

---

## Acceptance criteria for M1

All must be true:

1. `python scripts/qt_smoke.py` → `[qt_smoke] OK`.
2. `python -m pytest tests/ -q` → 377 passing, 0 failures.
3. `python -m portal_frame.run_gui` (Tk) → launches without Traceback.
4. `python -m portal_frame.run_gui_qt` (Qt) → opens with dark themed colours throughout (status bar, tabs, menu, splitter handle).
5. `python scripts/qt_label_spike.py` — visual spike PASSED all 5 acceptance behaviours.
6. `git diff main -- portal_frame/gui/` → empty.
7. All commits on `feature/qt-ui-foundation`. Tag `qt-m1-complete` set.

## What M1 does NOT include

- Searchable popup combobox (deferred to M2 when Frame tab needs it).
- Frame geometry rendering in `PortalFrameQtApp` (M2 — Frame tab vertical slice).
- HUD overlay (M3).
- Picker / member click handling (M3).
- Any tab content beyond empty placeholders (M2+).
- Member-popout dialog (M5).
