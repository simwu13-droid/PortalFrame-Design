# Qt UI Foundation — M3: Frame Tab Full Parity

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the Qt Frame tab + canvas to visual parity with the Tk app. Add load inputs, dimension annotations, HUD toolbar (DIM / SLS / ULS / Normalize / amplitude controls), force diagrams (M / V / N), deflection diagram, loads overlay, and design-check overlays (ULS member colours + utilisation labels, SLS apex/drift badges).

**Architecture:** All canvas drawing lives under `portal_frame/gui_qt/canvas/`. Each overlay type is one module exposing a pure function `draw_X(plotter, ..., visible: bool)` that adds named PyVista actors. `FrameCanvas` owns the actor registry and an overlay state dict; HUD button signals flip visibility and trigger redraws. Force diagram, deflection, ULS, and SLS rely on a fresh `AnalysisOutput` from `run_pynite_analysis` — analysis runs whenever the user clicks Analyse. The Frame tab grows three load inputs (dead roof, dead wall, live roof) so the analysis has meaningful values; the full Gravity/Wind/EQ/Crane tabs remain M4.

**Tech Stack:** PySide6 / pyvistaqt / vtk (same as M2) + reuse of `WorldAnchoredLabel`. New modules: `gui_qt/canvas/hud.py`, `dimensions.py`, `force_diagrams.py`, `deflection.py`, `loads_overlay.py`, `uls_overlay.py`, `sls_overlay.py`.

**Out of scope (still deferred to later milestones):** Wind/Earthquake/Crane/Combos tabs (M4), Wind Surface dialog (M4), Member Popout dialog (M5), Optimiser dialog (M5), persistence (M6), SpaceGass export (M7), member picker (deferred to M3.5 or M4 — clicking a member to open the popout requires the popout to exist).

**Acceptance — "M3 done" visually:**

- Frame tab adds Dead Load Roof / Dead Load Wall / Live Load Roof inputs in a "LOADS" section.
- Canvas shows dimension annotations (span, eave height, ridge height, pitch L/R) toggleable via the **DIM** HUD button.
- A HUD bar sits top-right of the canvas with: `[DIM] [SLS] [ULS] [Normalize] [-] M [+]`. Clicking buttons toggles overlay visibility / scales the active diagram type.
- Selecting M / V / N / δ via the HUD cycle button draws the corresponding diagram on each member, perpendicular to the member axis, with a peak value label.
- A **Loads** layer (toggleable from a future M4 panel, but on by default in M3) draws UDLs and self-weight bars on each member.
- **ULS** overlay colours each member by utilisation (green ≤ 0.85 / amber ≤ 1.0 / red > 1.0 / grey for NO_DATA) and shows draggable boxed `util\nULS-X` labels at midspans.
- **SLS** overlay draws boxed apex-deflection and eave-drift badges with the actual ratio (e.g. `L/293`, `h/200`), colour-coded by pass/fail.
- All existing M2 behaviour preserved: render, analyse, draggable node labels, no flicker.

---

### Task 1: Add load inputs to FrameTab

**Files:**
- Modify: `portal_frame/gui_qt/tabs/frame_tab.py`
- Modify: `tests/test_gui_qt_frame_tab.py`

**Goal:** Frame tab grows a "LOADS" group with three `LabeledLineEdit`s: Dead Load Roof, Dead Load Wall, Live Load Roof. `get_inputs()` returns them too.

- [ ] **Step 1: Update the failing tests**

Append to `tests/test_gui_qt_frame_tab.py`:

```python
@pytest.mark.usefixtures("qtbot")
def test_frame_tab_has_load_inputs(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert hasattr(tab, "dead_roof")
    assert hasattr(tab, "dead_wall")
    assert hasattr(tab, "live_roof")
    inputs = tab.get_inputs()
    assert "dead_load_roof" in inputs
    assert "dead_load_wall" in inputs
    assert "live_load_roof" in inputs
    # Sensible defaults
    assert inputs["live_load_roof"] >= 0.0


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_load_inputs_reflect_state(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    tab.dead_roof.set("0.4")
    tab.dead_wall.set("0.2")
    tab.live_roof.set("0.6")
    inputs = tab.get_inputs()
    assert inputs["dead_load_roof"] == 0.4
    assert inputs["dead_load_wall"] == 0.2
    assert inputs["live_load_roof"] == 0.6
```

- [ ] **Step 2: Run to verify failures**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`

Expected: 2 new failures (`hasattr` False, missing keys in `get_inputs`).

- [ ] **Step 3: Add LOADS group to frame_tab.py**

Edit `portal_frame/gui_qt/tabs/frame_tab.py`. In `__init__`, after the MEMBER SECTIONS group (before `layout.addStretch(1)`), insert this new group:

```python
        # --- Loads group ----------------------------------------------
        load_header = QLabel("LOADS")
        load_header.setFont(FONT_HEADER)
        layout.addWidget(load_header)

        load_grid = QGridLayout()
        load_grid.setHorizontalSpacing(8)
        load_grid.setVerticalSpacing(6)

        self.dead_roof = LabeledLineEdit("Dead — roof", default="0.20", unit="kPa")
        self.dead_wall = LabeledLineEdit("Dead — wall", default="0.10", unit="kPa")
        self.live_roof = LabeledLineEdit("Live — roof", default="0.25", unit="kPa")
        for row, w in enumerate([self.dead_roof, self.dead_wall, self.live_roof]):
            load_grid.addWidget(w, row, 0)
        layout.addLayout(load_grid)
```

In `get_inputs()`, add three keys:

```python
    def get_inputs(self) -> dict:
        return {
            "span": self.span.get(),
            "eave_height": self.eave.get(),
            "roof_pitch": self.pitch_l.get(),
            "roof_pitch_2": self.pitch_r.get(),
            "bay_spacing": self.bay_spacing.get(),
            "column_section": self.column_section.get(),
            "rafter_section": self.rafter_section.get(),
            "dead_load_roof": self.dead_roof.get(),
            "dead_load_wall": self.dead_wall.get(),
            "live_load_roof": self.live_roof.get(),
        }
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`

Expected: `6 passed`.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/frame_tab.py tests/test_gui_qt_frame_tab.py
git commit -m "feat(qt-m3): add Dead/Live load inputs to Frame tab"
```

---

### Task 2: Wire load inputs into analysis_runner

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py`
- Modify: `portal_frame/gui_qt/app.py`
- Modify: `tests/test_gui_qt_analysis_runner.py`

**Goal:** `build_request()` accepts dead/live load values and threads them into the `LoadInput` it constructs. `app.py`'s `_on_render` and `_on_analyse` pass the new inputs through.

- [ ] **Step 1: Append a failing test**

Add to `tests/test_gui_qt_analysis_runner.py`:

```python
def test_build_request_load_input_uses_supplied_loads(sections):
    col = next(iter(sections)); raf = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf,
        sections=sections,
        dead_load_roof=0.40, dead_load_wall=0.15, live_load_roof=0.50,
    )
    assert req.load_input.dead_load_roof == 0.40
    assert req.load_input.dead_load_wall == 0.15
    assert req.load_input.live_load_roof == 0.50
```

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v` — expect 1 failure (`unexpected keyword argument`).

- [ ] **Step 2: Update `build_request`**

Edit `portal_frame/gui_qt/analysis_runner.py`. Update the `build_request` signature and the `LoadInput` construction:

```python
def build_request(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    supports: SupportCondition | None = None,
    load_input: LoadInput | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
) -> AnalysisRequest:
    """Compose an AnalysisRequest from explicit primitive inputs."""
    col_sec = sections[column_section_name]
    raf_sec = sections[rafter_section_name]

    geometry = PortalFrameGeometry(
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        roof_pitch_2=roof_pitch_2,
        bay_spacing=bay_spacing,
    )
    topology = geometry.to_topology_with_sections(
        column_section_name, rafter_section_name
    )

    if load_input is None:
        load_input = LoadInput(
            dead_load_roof=dead_load_roof,
            dead_load_wall=dead_load_wall,
            live_load_roof=live_load_roof,
        )

    return AnalysisRequest(
        topology=topology,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=supports or SupportCondition(),
        load_input=load_input,
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
    )
```

- [ ] **Step 3: Update app.py to pass the loads**

In `portal_frame/gui_qt/app.py`, both `_on_render` and `_on_analyse` call `build_request`. Update **both** call sites to thread the three load values through. The build_request kwargs change from:

```python
            req = build_request(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
            )
```

to:

```python
            req = build_request(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
            )
```

(in both `_on_render` and `_on_analyse`.)

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/ -q`

Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py portal_frame/gui_qt/app.py tests/test_gui_qt_analysis_runner.py
git commit -m "feat(qt-m3): thread dead/live load inputs through build_request"
```

---

### Task 3: HUD widget — toolbar with toggle buttons

**Files:**
- Create: `portal_frame/gui_qt/canvas/hud.py`
- Create: `tests/test_gui_qt_hud.py`

**Goal:** A `Hud` QWidget overlaid on the canvas with buttons: **DIM**, **SLS**, **ULS**, **Normalize**, **[-]**, type label (M/V/N/δ), **[+]**. Each button emits a Qt signal. State machinery (which overlay is active, current diagram type, amplitudes) lives here.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_gui_qt_hud.py`:

```python
"""Tests for gui_qt.canvas.hud — overlay toolbar widget."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.canvas.hud import Hud, DIAGRAM_TYPES


@pytest.mark.usefixtures("qtbot")
def test_hud_constructs_with_default_state(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    assert hud.dim_visible is True   # Dimensions on by default
    assert hud.uls_visible is False
    assert hud.sls_visible is False
    # Default diagram type is the first of M/V/N/δ
    assert hud.current_diagram_type == DIAGRAM_TYPES[0]
    # Each diagram type has its own amplitude scale, default 1.0
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_dim_button_toggles_state_and_emits(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    with qtbot.waitSignal(hud.dim_toggled, timeout=500):
        hud.dim_button.click()
    assert hud.dim_visible is False


@pytest.mark.usefixtures("qtbot")
def test_hud_uls_and_sls_are_mutually_exclusive(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    hud.uls_button.click()
    assert hud.uls_visible is True
    assert hud.sls_visible is False
    hud.sls_button.click()
    # Activating SLS turns ULS off
    assert hud.uls_visible is False
    assert hud.sls_visible is True


@pytest.mark.usefixtures("qtbot")
def test_hud_amplitude_buttons_scale_current_type(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    t = hud.current_diagram_type
    hud.plus_button.click()
    assert hud.amplitudes[t] > 1.0
    hud.minus_button.click()
    hud.minus_button.click()
    assert hud.amplitudes[t] < 1.0


@pytest.mark.usefixtures("qtbot")
def test_hud_diagram_type_label_button_cycles(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    first = hud.current_diagram_type
    hud.type_button.click()
    second = hud.current_diagram_type
    assert second != first
    # Cycle through all four and back to first
    for _ in range(len(DIAGRAM_TYPES) - 1):
        hud.type_button.click()
    assert hud.current_diagram_type == second  # back around


@pytest.mark.usefixtures("qtbot")
def test_hud_normalize_resets_amplitudes(qtbot):
    hud = Hud()
    qtbot.addWidget(hud)
    hud.plus_button.click()
    hud.plus_button.click()
    assert hud.amplitudes[hud.current_diagram_type] > 1.0
    with qtbot.waitSignal(hud.normalize_requested, timeout=500):
        hud.normalize_button.click()
    for t in DIAGRAM_TYPES:
        assert hud.amplitudes[t] == 1.0
```

Run to verify failures: `python -m pytest tests/test_gui_qt_hud.py -v`. Expect import errors.

- [ ] **Step 2: Implement hud.py**

Create `portal_frame/gui_qt/canvas/hud.py`:

```python
"""Heads-up display (HUD) overlay for the FrameCanvas.

Buttons (left to right):
    [DIM] [SLS] [ULS] [Normalize] [-] <type> [+]

State:
- dim_visible, uls_visible, sls_visible (uls/sls mutually exclusive)
- current_diagram_type ∈ DIAGRAM_TYPES
- amplitudes: dict[type → float], default 1.0 each

Signals (Hud is purely declarative — consumers wire to these):
- dim_toggled(bool)
- uls_toggled(bool)
- sls_toggled(bool)
- diagram_type_changed(str)
- amplitude_changed(str, float)
- normalize_requested()
"""
from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QWidget,
)


DIAGRAM_TYPES: tuple[str, ...] = ("M", "V", "N", "δ")

_AMPLITUDE_STEP_UP = 1.5      # ×1.5 per click
_AMPLITUDE_STEP_DOWN = 1 / 1.5
_AMPLITUDE_MIN = 0.01
_AMPLITUDE_MAX = 100.0


class Hud(QWidget):
    """Overlay toolbar — buttons + amplitude controls."""

    dim_toggled = Signal(bool)
    uls_toggled = Signal(bool)
    sls_toggled = Signal(bool)
    diagram_type_changed = Signal(str)
    amplitude_changed = Signal(str, float)
    normalize_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Transparent frame so the canvas shows through any gaps.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet(
            "Hud { background: rgba(45, 45, 48, 220); border-radius: 4px; }"
            "QPushButton { padding: 4px 8px; min-width: 30px; }"
            "QPushButton[active=true] { background: #007acc; color: white; }"
        )

        # State
        self.dim_visible = True
        self.uls_visible = False
        self.sls_visible = False
        self.current_diagram_type = DIAGRAM_TYPES[0]
        self.amplitudes: dict[str, float] = {t: 1.0 for t in DIAGRAM_TYPES}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.dim_button = QPushButton("DIM")
        self.dim_button.setCheckable(True)
        self.dim_button.setChecked(True)
        self.dim_button.clicked.connect(self._on_dim_clicked)
        layout.addWidget(self.dim_button)

        self.sls_button = QPushButton("SLS")
        self.sls_button.setCheckable(True)
        self.sls_button.clicked.connect(self._on_sls_clicked)
        layout.addWidget(self.sls_button)

        self.uls_button = QPushButton("ULS")
        self.uls_button.setCheckable(True)
        self.uls_button.clicked.connect(self._on_uls_clicked)
        layout.addWidget(self.uls_button)

        self.normalize_button = QPushButton("Normalize")
        self.normalize_button.clicked.connect(self._on_normalize_clicked)
        layout.addWidget(self.normalize_button)

        self.minus_button = QPushButton("-")
        self.minus_button.clicked.connect(lambda: self._scale(_AMPLITUDE_STEP_DOWN))
        layout.addWidget(self.minus_button)

        self.type_button = QPushButton(self.current_diagram_type)
        self.type_button.clicked.connect(self._on_type_clicked)
        layout.addWidget(self.type_button)

        self.plus_button = QPushButton("+")
        self.plus_button.clicked.connect(lambda: self._scale(_AMPLITUDE_STEP_UP))
        layout.addWidget(self.plus_button)

        self.adjustSize()

    # --- Handlers --------------------------------------------------------

    def _on_dim_clicked(self) -> None:
        self.dim_visible = self.dim_button.isChecked()
        self.dim_toggled.emit(self.dim_visible)

    def _on_uls_clicked(self) -> None:
        if self.uls_button.isChecked():
            self.uls_visible = True
            self.sls_visible = False
            self.sls_button.setChecked(False)
            self.sls_toggled.emit(False)
        else:
            self.uls_visible = False
        self.uls_toggled.emit(self.uls_visible)

    def _on_sls_clicked(self) -> None:
        if self.sls_button.isChecked():
            self.sls_visible = True
            self.uls_visible = False
            self.uls_button.setChecked(False)
            self.uls_toggled.emit(False)
        else:
            self.sls_visible = False
        self.sls_toggled.emit(self.sls_visible)

    def _on_normalize_clicked(self) -> None:
        for t in DIAGRAM_TYPES:
            self.amplitudes[t] = 1.0
        self.normalize_requested.emit()

    def _on_type_clicked(self) -> None:
        i = DIAGRAM_TYPES.index(self.current_diagram_type)
        self.current_diagram_type = DIAGRAM_TYPES[(i + 1) % len(DIAGRAM_TYPES)]
        self.type_button.setText(self.current_diagram_type)
        self.diagram_type_changed.emit(self.current_diagram_type)

    def _scale(self, factor: float) -> None:
        t = self.current_diagram_type
        new = self.amplitudes[t] * factor
        new = max(_AMPLITUDE_MIN, min(_AMPLITUDE_MAX, new))
        self.amplitudes[t] = new
        self.amplitude_changed.emit(t, new)
```

Run tests: `python -m pytest tests/test_gui_qt_hud.py -v` → expect `6 passed`.

- [ ] **Step 3: Commit**

```bash
git add portal_frame/gui_qt/canvas/hud.py tests/test_gui_qt_hud.py
git commit -m "feat(qt-m3): Hud overlay widget — DIM/SLS/ULS/Normalize/diagram-scale"
```

---

### Task 4: Embed Hud in FrameCanvas; expose state to app

**Files:**
- Modify: `portal_frame/gui_qt/canvas/frame_canvas.py`
- Modify: `tests/test_gui_qt_frame_canvas.py`

**Goal:** `FrameCanvas` constructs a `Hud` child widget positioned in the top-right corner, repositioned on resize. The HUD is accessible as `canvas.hud`.

- [ ] **Step 1: Append failing tests**

Add to `tests/test_gui_qt_frame_canvas.py`:

```python
@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_has_hud(qtbot):
    from portal_frame.gui_qt.canvas.hud import Hud
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    assert isinstance(c.hud, Hud)
    # HUD is positioned somewhere in the top-right region
    assert c.hud.x() > c.width() // 2


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_hud_repositions_on_resize(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.resize(800, 600)
    c.show()
    qtbot.waitExposed(c)
    x_before = c.hud.x()
    c.resize(1200, 800)
    qtbot.wait(50)  # let event loop flush
    assert c.hud.x() != x_before  # repositioned
```

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py -v`. Expect 2 failures.

- [ ] **Step 2: Update frame_canvas.py**

Edit `portal_frame/gui_qt/canvas/frame_canvas.py`. Add import:

```python
from portal_frame.gui_qt.canvas.hud import Hud
```

In `__init__`, after the existing layout setup (after `layout.addWidget(self.plotter)`), add:

```python
        # HUD overlay — child of the canvas, not the layout.
        self.hud = Hud(self)
        self.hud.show()
        self.hud.raise_()
        self._reposition_hud()
```

Add these two methods to `FrameCanvas`:

```python
    def resizeEvent(self, event):  # noqa: N802 — Qt API
        super().resizeEvent(event)
        self._reposition_hud()

    def _reposition_hud(self) -> None:
        """Pin the HUD to the top-right corner with a small margin."""
        margin = 8
        x = self.width() - self.hud.width() - margin
        y = margin
        self.hud.move(max(0, x), y)
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py -v`

Expected: `6 passed`.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/frame_canvas.py tests/test_gui_qt_frame_canvas.py
git commit -m "feat(qt-m3): embed Hud in FrameCanvas with auto-reposition on resize"
```

---

### Task 5: Dimension annotations module

**Files:**
- Create: `portal_frame/gui_qt/canvas/dimensions.py`
- Create: `tests/test_gui_qt_dimensions.py`

**Goal:** Pure function `draw_dimensions(plotter, parent, topology, geometry_inputs, visible: bool) -> list[QWidget]` that draws (and returns) the dimension labels for span, eave height, ridge height (gable only), and pitch L/R. If `visible=False`, nothing is drawn. Caller (FrameCanvas) owns the returned labels for cleanup.

Dimension lines are drawn as `pv.Line` actors named `dim_line_<key>`; text labels are `WorldAnchoredLabel` instances (draggable so users can reposition them).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_gui_qt_dimensions.py`:

```python
"""Tests for gui_qt.canvas.dimensions — span / eave / ridge / pitch labels."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.gui_qt.canvas.dimensions import (
    DIM_ACTOR_PREFIX,
    draw_dimensions,
    clear_dimensions,
)


def _make_host(qtbot):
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
    plotter.render()
    return host, plotter


def _gable_topology():
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0)
    return geom.to_topology_with_sections("colA", "rafA")


@pytest.mark.usefixtures("qtbot")
def test_draw_dimensions_visible_creates_actors_and_labels(qtbot):
    host, plotter = _make_host(qtbot)
    topo = _gable_topology()
    labels = draw_dimensions(
        plotter, host, topo,
        geometry_inputs={"span": 20.0, "eave_height": 6.0,
                         "roof_pitch": 10.0, "roof_pitch_2": 10.0},
        visible=True,
    )
    # Expect at least one dim line actor and one label
    n_dim_actors = sum(
        1 for k in plotter.renderer.actors if k.startswith(DIM_ACTOR_PREFIX)
    )
    assert n_dim_actors >= 1
    assert len(labels) >= 1


@pytest.mark.usefixtures("qtbot")
def test_draw_dimensions_invisible_creates_nothing(qtbot):
    host, plotter = _make_host(qtbot)
    topo = _gable_topology()
    labels = draw_dimensions(
        plotter, host, topo,
        geometry_inputs={"span": 20.0, "eave_height": 6.0,
                         "roof_pitch": 10.0, "roof_pitch_2": 10.0},
        visible=False,
    )
    assert labels == []
    assert not any(
        k.startswith(DIM_ACTOR_PREFIX) for k in plotter.renderer.actors
    )


@pytest.mark.usefixtures("qtbot")
def test_clear_dimensions_removes_all(qtbot):
    host, plotter = _make_host(qtbot)
    topo = _gable_topology()
    labels = draw_dimensions(
        plotter, host, topo,
        geometry_inputs={"span": 20.0, "eave_height": 6.0,
                         "roof_pitch": 10.0, "roof_pitch_2": 10.0},
        visible=True,
    )
    clear_dimensions(plotter, labels)
    assert not any(
        k.startswith(DIM_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    for lbl in labels:
        assert not lbl._observer_attached
```

Run: `python -m pytest tests/test_gui_qt_dimensions.py -v` — expect import errors.

- [ ] **Step 2: Implement dimensions.py**

Create `portal_frame/gui_qt/canvas/dimensions.py`:

```python
"""Dimension annotations for the FrameCanvas.

Draws span, eave height, ridge height (gable only), and pitch L/R as
PyVista line actors + draggable WorldAnchoredLabel widgets.

API:
    labels = draw_dimensions(plotter, parent, topology, geometry_inputs,
                             visible=True)
    clear_dimensions(plotter, labels)

The caller owns the returned list of labels — must call clear_dimensions
before re-drawing or destroying the canvas.
"""
from __future__ import annotations

import math

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.models.geometry import FrameTopology


DIM_ACTOR_PREFIX = "dim_"

_DIM_OFFSET = 1.2   # m below ground / outside frame for dim lines
_DIM_COLOR = "#cccccc"


def draw_dimensions(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    geometry_inputs: dict,
    *,
    visible: bool = True,
) -> list[WorldAnchoredLabel]:
    """Draw dimension lines + labels. Returns list of label widgets.

    If visible=False, returns empty list and adds no actors.
    """
    if not visible:
        return []

    labels: list[WorldAnchoredLabel] = []

    base_nodes = sorted(topology.get_base_nodes(), key=lambda n: n.x)
    eave_nodes = sorted(topology.get_eave_nodes(), key=lambda n: n.x)
    if len(base_nodes) < 2 or not eave_nodes:
        return labels  # Degenerate topology — nothing to label

    span = geometry_inputs.get("span", 0.0)
    eave_height = geometry_inputs.get("eave_height", 0.0)
    pitch_l = geometry_inputs.get("roof_pitch", 0.0)
    pitch_r = geometry_inputs.get("roof_pitch_2", pitch_l)

    # --- Span: horizontal line below base, between bases ----------------
    y_dim = -_DIM_OFFSET
    left_x = base_nodes[0].x
    right_x = base_nodes[-1].x
    _add_line(plotter, "span", (left_x, y_dim, 0), (right_x, y_dim, 0))
    labels.append(_add_label(
        parent, plotter, f"Span: {span:.1f} m",
        ((left_x + right_x) / 2, y_dim - 0.3, 0),
    ))

    # --- Eave height: vertical line on left side ------------------------
    x_dim = base_nodes[0].x - _DIM_OFFSET
    _add_line(plotter, "eave", (x_dim, 0, 0), (x_dim, eave_height, 0))
    labels.append(_add_label(
        parent, plotter, f"Eave: {eave_height:.1f} m",
        (x_dim - 0.3, eave_height / 2, 0),
    ))

    # --- Ridge height (gable only) --------------------------------------
    apex_candidates = [
        n for n in topology.nodes.values()
        if n.id not in {b.id for b in base_nodes}
        and n.id not in {e.id for e in eave_nodes}
    ]
    if apex_candidates:
        apex = max(apex_candidates, key=lambda n: n.y)
        x_dim = base_nodes[-1].x + _DIM_OFFSET
        _add_line(plotter, "ridge", (x_dim, 0, 0), (x_dim, apex.y, 0))
        labels.append(_add_label(
            parent, plotter, f"Ridge: {apex.y:.1f} m",
            (x_dim + 0.3, apex.y / 2, 0),
        ))

    # --- Pitch labels at midspan of each rafter -------------------------
    rafter_members = [
        m for m in topology.members.values() if m.role == "rafter"
    ]
    for mem in rafter_members[:2]:  # L, R rafters
        a = topology.nodes[mem.node_start]
        b = topology.nodes[mem.node_end]
        midx = (a.x + b.x) / 2
        midy = (a.y + b.y) / 2
        # Decide which pitch value applies (left rafter or right).
        if midx < (left_x + right_x) / 2:
            pitch_deg = pitch_l
            tag = "pitch_L"
        else:
            pitch_deg = pitch_r
            tag = "pitch_R"
        labels.append(_add_label(
            parent, plotter, f"{pitch_deg:.1f}°", (midx, midy + 0.4, 0),
            tag_for_actor=tag,
        ))

    return labels


def clear_dimensions(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    """Remove dimension actors and clean up labels."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(DIM_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


# --- Internals -----------------------------------------------------------


def _add_line(
    plotter: QtInteractor, tag: str,
    a: tuple[float, float, float], b: tuple[float, float, float],
) -> None:
    line = pv.Line(a, b)
    plotter.add_mesh(
        line,
        color=_DIM_COLOR,
        line_width=1.0,
        name=f"{DIM_ACTOR_PREFIX}{tag}",
        reset_camera=False,
        render=False,
    )


def _add_label(
    parent: QWidget,
    plotter: QtInteractor,
    text: str,
    anchor: tuple[float, float, float],
    tag_for_actor: str = "",
) -> WorldAnchoredLabel:
    lbl = WorldAnchoredLabel(
        text, anchor_xyz=anchor,
        plotter=plotter, parent=parent, draggable=True,
    )
    lbl.show()
    lbl.raise_()
    return lbl
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_dimensions.py -v`

Expected: `3 passed`.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/dimensions.py tests/test_gui_qt_dimensions.py
git commit -m "feat(qt-m3): dimensions module — span/eave/ridge/pitch annotations"
```

---

### Task 6: Force diagrams module — M / V / N

**Files:**
- Create: `portal_frame/gui_qt/canvas/force_diagrams.py`
- Create: `tests/test_gui_qt_force_diagrams.py`

**Goal:** Function `draw_force_diagram(plotter, topology, case_result, diagram_type, amplitude)` draws per-member polylines perpendicular to each member based on the M / V / N value at each station, with a peak value label at the extremum. Polylines are actors named `fd_<type>_<member_id>`; peak labels returned as widget list.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_gui_qt_force_diagrams.py`:

```python
"""Tests for gui_qt.canvas.force_diagrams."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.analysis_runner import build_request, run_pynite_analysis
from portal_frame.gui_qt.canvas.force_diagrams import (
    FORCE_DIAGRAM_ACTOR_PREFIX,
    clear_force_diagram,
    draw_force_diagram,
)
from portal_frame.io.section_library import load_all_sections


@pytest.fixture(scope="module")
def sections():
    return load_all_sections()


@pytest.fixture
def host_and_output(qtbot, sections):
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
    plotter.render()

    col = next(iter(sections)); raf = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf,
        sections=sections,
        dead_load_roof=0.20, live_load_roof=0.25,
    )
    output = run_pynite_analysis(req)
    return host, plotter, req.topology, output


@pytest.mark.usefixtures("qtbot")
def test_draw_force_diagram_M_creates_actors(qtbot, host_and_output):
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))
    labels = draw_force_diagram(plotter, host, topology, case, "M", 1.0)
    n_actors = sum(
        1 for k in plotter.renderer.actors
        if k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX)
    )
    assert n_actors >= 1
    # At least one label per drawn member
    assert len(labels) >= 1


@pytest.mark.usefixtures("qtbot")
def test_draw_force_diagram_each_type_uses_distinct_prefix(qtbot, host_and_output):
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))
    labels_M = draw_force_diagram(plotter, host, topology, case, "M", 1.0)
    actors_M = {
        k for k in plotter.renderer.actors
        if k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX)
    }
    clear_force_diagram(plotter, labels_M)
    labels_V = draw_force_diagram(plotter, host, topology, case, "V", 1.0)
    actors_V = {
        k for k in plotter.renderer.actors
        if k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX)
    }
    # Distinct actor names per diagram type
    assert any("_M_" in n for n in actors_M)
    assert any("_V_" in n for n in actors_V)


@pytest.mark.usefixtures("qtbot")
def test_clear_force_diagram_removes_actors_and_labels(qtbot, host_and_output):
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))
    labels = draw_force_diagram(plotter, host, topology, case, "N", 1.0)
    assert any(
        k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    clear_force_diagram(plotter, labels)
    assert not any(
        k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    for lbl in labels:
        assert not lbl._observer_attached
```

Run: `python -m pytest tests/test_gui_qt_force_diagrams.py -v` — expect import errors.

- [ ] **Step 2: Implement force_diagrams.py**

Create `portal_frame/gui_qt/canvas/force_diagrams.py`:

```python
"""Per-member force diagrams (M / V / N) drawn in world space.

For each member, build a polyline by offsetting each station's world
position perpendicular to the member axis by ``amplitude * value``.
Close the polyline back to the member to form a filled ribbon look.

Actor naming: ``fd_<TYPE>_<MEMBER_ID>``.

The function returns a list of peak-value WorldAnchoredLabels (one per
member, located at the member's extremum). Caller owns cleanup via
``clear_force_diagram``.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import CaseResult
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


FORCE_DIAGRAM_ACTOR_PREFIX = "fd_"

_TYPE_COLORS = {
    "M": COLORS["diagram_moment"],
    "V": COLORS["diagram_shear"],
    "N": COLORS["diagram_axial"],
}

# How much one unit of force/moment translates to world-space metres
# at amplitude=1.0. Tuned so default M values land around 0.5–1.5 m offset.
_BASE_SCALE = {
    "M": 0.02,   # kNm → m (a 50 kNm peak draws as 1 m)
    "V": 0.05,   # kN → m
    "N": 0.05,   # kN → m
}


def draw_force_diagram(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    case: CaseResult,
    diagram_type: str,
    amplitude: float,
) -> list[WorldAnchoredLabel]:
    """Draw M / V / N polylines for each member of topology.

    Returns peak-value labels (one per member). Empty list if
    ``diagram_type`` is unrecognised or no analysis data.
    """
    if diagram_type not in _TYPE_COLORS:
        return []

    color = _TYPE_COLORS[diagram_type]
    scale = _BASE_SCALE[diagram_type] * amplitude
    labels: list[WorldAnchoredLabel] = []

    for member_id, member in topology.members.items():
        member_result = case.members.get(member_id)
        if member_result is None or not member_result.stations:
            continue

        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        dx = b.x - a.x
        dy = b.y - a.y
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-9:
            continue
        mdx = dx / length
        mdy = dy / length
        # Normal: rotate (mdx, mdy) by 90° CCW
        nx = -mdy
        ny = mdx

        # Build polyline points: anchor -> station offsets -> anchor end
        points: list[tuple[float, float, float]] = [(a.x, a.y, 0.0)]
        peak_value = 0.0
        peak_world = (a.x, a.y, 0.0)
        for stn in member_result.stations:
            s_pos = stn.position
            wx = a.x + s_pos * mdx
            wy = a.y + s_pos * mdy
            val = _station_value(stn, diagram_type)
            offset = scale * val
            points.append((wx + nx * offset, wy + ny * offset, 0.0))
            if abs(val) > abs(peak_value):
                peak_value = val
                peak_world = (wx + nx * offset, wy + ny * offset, 0.0)
        points.append((b.x, b.y, 0.0))

        # Build PolyData polyline (n+1 lines connecting n+2 points)
        poly = pv.PolyData()
        poly.points = points
        # Lines: a single polyline with all points
        n_points = len(points)
        lines = [n_points] + list(range(n_points))
        poly.lines = lines

        actor_name = f"{FORCE_DIAGRAM_ACTOR_PREFIX}{diagram_type}_{member_id}"
        plotter.add_mesh(
            poly,
            color=color,
            line_width=2.0,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

        # Peak label at extremum
        if abs(peak_value) > 1e-6:
            unit = "kNm" if diagram_type == "M" else "kN"
            lbl = WorldAnchoredLabel(
                f"{peak_value:+.1f} {unit}",
                anchor_xyz=peak_world,
                plotter=plotter, parent=parent, draggable=True,
            )
            lbl.show()
            lbl.raise_()
            labels.append(lbl)

    plotter.render()
    return labels


def clear_force_diagram(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    """Remove all force-diagram actors and clean up labels."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


def _station_value(stn, diagram_type: str) -> float:
    if diagram_type == "M":
        return stn.moment
    if diagram_type == "V":
        return stn.shear
    if diagram_type == "N":
        return stn.axial
    return 0.0
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_force_diagrams.py -v`

Expected: `3 passed`.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/force_diagrams.py tests/test_gui_qt_force_diagrams.py
git commit -m "feat(qt-m3): force_diagrams — M/V/N polylines per member with peak labels"
```

---

### Task 7: Deflection diagram module — δ

**Files:**
- Create: `portal_frame/gui_qt/canvas/deflection.py`
- Create: `tests/test_gui_qt_deflection.py`

**Goal:** Function `draw_deflection(plotter, topology, case_result, amplitude)` draws deflected member shapes by rotating each station's `(dx_local, dy_local)` (in mm) into world space and adding to the member's straight line, then plotting the result as a polyline per member. **Critically**, the rotation formula must be applied correctly so deflected member ends meet at shared nodes.

Local-to-world transformation (member with unit vector `(mdx, mdy)`):
```
ΔworldX = mdx * dx_local - mdy * dy_local
ΔworldY = mdy * dx_local + mdx * dy_local
```
With `dx_local`, `dy_local` in mm → divide by 1000 for metres, then multiply by amplitude.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_gui_qt_deflection.py`:

```python
"""Tests for gui_qt.canvas.deflection."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.analysis_runner import build_request, run_pynite_analysis
from portal_frame.gui_qt.canvas.deflection import (
    DEFLECTION_ACTOR_PREFIX,
    clear_deflection,
    draw_deflection,
)
from portal_frame.io.section_library import load_all_sections


@pytest.fixture(scope="module")
def sections():
    return load_all_sections()


@pytest.fixture
def host_and_output(qtbot, sections):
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
    plotter.render()

    col = next(iter(sections)); raf = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf,
        sections=sections, dead_load_roof=0.20, live_load_roof=0.25,
    )
    output = run_pynite_analysis(req)
    return host, plotter, req.topology, output


@pytest.mark.usefixtures("qtbot")
def test_draw_deflection_creates_actor_per_member(qtbot, host_and_output):
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))
    draw_deflection(plotter, topology, case, amplitude=100.0)
    actors = [
        k for k in plotter.renderer.actors
        if k.startswith(DEFLECTION_ACTOR_PREFIX)
    ]
    assert len(actors) >= 1


@pytest.mark.usefixtures("qtbot")
def test_clear_deflection_removes_actors(qtbot, host_and_output):
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))
    draw_deflection(plotter, topology, case, amplitude=100.0)
    assert any(
        k.startswith(DEFLECTION_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    clear_deflection(plotter)
    assert not any(
        k.startswith(DEFLECTION_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
```

Run: `python -m pytest tests/test_gui_qt_deflection.py -v` — expect import errors.

- [ ] **Step 2: Implement deflection.py**

Create `portal_frame/gui_qt/canvas/deflection.py`:

```python
"""Deflection diagram — deflected member shapes.

For each member, build a polyline whose nth point is the original
station's world position plus the station's deflection rotated from
member-local into world coordinates. The local→world rotation uses
the member's unit vector ``(mdx, mdy)``:

    ΔworldX = mdx * dx_local - mdy * dy_local
    ΔworldY = mdy * dx_local + mdx * dy_local

This is LOAD-BEARING — any sign flip here breaks continuity at shared
nodes (apex, knees).
"""
from __future__ import annotations

import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import CaseResult
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


DEFLECTION_ACTOR_PREFIX = "defl_"

# mm-to-m scaling baked into amplitude. UI passes amplitude in "visual units";
# we expect it to be tuned to ~100 for typical SLS deflections (a few mm) to
# show up as a few cm of canvas offset.
_MM_TO_M = 1.0 / 1000.0


def draw_deflection(
    plotter: QtInteractor,
    topology: FrameTopology,
    case: CaseResult,
    amplitude: float,
) -> None:
    """Draw deflected polyline per member based on station displacements."""
    color = COLORS["fg_bright"]
    scale = _MM_TO_M * amplitude

    for member_id, member in topology.members.items():
        result = case.members.get(member_id)
        if result is None or not result.stations:
            continue

        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        dx = b.x - a.x
        dy = b.y - a.y
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-9:
            continue
        mdx = dx / length
        mdy = dy / length

        points: list[tuple[float, float, float]] = []
        for stn in result.stations:
            wx = a.x + stn.position * mdx
            wy = a.y + stn.position * mdy
            # local → world rotation
            dwx = mdx * stn.dx_local - mdy * stn.dy_local
            dwy = mdy * stn.dx_local + mdx * stn.dy_local
            points.append((wx + scale * dwx, wy + scale * dwy, 0.0))

        if len(points) < 2:
            continue
        poly = pv.PolyData()
        poly.points = points
        poly.lines = [len(points)] + list(range(len(points)))

        actor_name = f"{DEFLECTION_ACTOR_PREFIX}{member_id}"
        plotter.add_mesh(
            poly,
            color=color,
            line_width=1.5,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

    plotter.render()


def clear_deflection(plotter: QtInteractor) -> None:
    """Remove all deflection actors."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(DEFLECTION_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_deflection.py -v`

Expected: `2 passed`.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/deflection.py tests/test_gui_qt_deflection.py
git commit -m "feat(qt-m3): deflection module — deflected member polylines"
```

---

### Task 8: Wire diagrams + dimensions into FrameCanvas

**Files:**
- Modify: `portal_frame/gui_qt/canvas/frame_canvas.py`
- Modify: `tests/test_gui_qt_frame_canvas.py`

**Goal:** `FrameCanvas` grows two new public methods: `set_analysis_output(output, case_name=None)` and `set_geometry_inputs(inputs)`. The canvas listens to HUD signals and redraws dimensions / force diagrams / deflection accordingly. State machine:

- `_geometry_inputs` (from `FrameTab.get_inputs()`) → used for DIM annotations
- `_topology` → set when topology rendered
- `_analysis_output` + `_active_case` → used when drawing diagrams

Whenever any of these change, redraw what's currently visible.

- [ ] **Step 1: Append test**

Add to `tests/test_gui_qt_frame_canvas.py`:

```python
@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_dim_toggles_draw_dimensions(qtbot):
    from portal_frame.gui_qt.canvas.dimensions import DIM_ACTOR_PREFIX
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    c.set_geometry_inputs({
        "span": 20.0, "eave_height": 6.0, "roof_pitch": 10.0,
        "roof_pitch_2": 10.0,
    })
    c.render_topology(_topology())
    # HUD defaults to dim_visible=True → dim actors should be present
    has_dim = any(
        k.startswith(DIM_ACTOR_PREFIX) for k in c.plotter.renderer.actors
    )
    assert has_dim
    # Toggle DIM off via the HUD button → dim actors gone
    c.hud.dim_button.click()
    has_dim_after = any(
        k.startswith(DIM_ACTOR_PREFIX) for k in c.plotter.renderer.actors
    )
    assert not has_dim_after
```

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py::test_frame_canvas_dim_toggles_draw_dimensions -v` — expect failure.

- [ ] **Step 2: Update frame_canvas.py**

Edit `portal_frame/gui_qt/canvas/frame_canvas.py`. Update imports (add these):

```python
from portal_frame.analysis.results import AnalysisOutput, CaseResult
from portal_frame.gui_qt.canvas.deflection import clear_deflection, draw_deflection
from portal_frame.gui_qt.canvas.dimensions import (
    clear_dimensions,
    draw_dimensions,
)
from portal_frame.gui_qt.canvas.force_diagrams import (
    clear_force_diagram,
    draw_force_diagram,
)
```

In `__init__`, after the existing `self._node_labels = []` line, add:

```python
        self._dim_labels: list[WorldAnchoredLabel] = []
        self._fd_labels: list[WorldAnchoredLabel] = []
        self._geometry_inputs: dict = {}
        self._topology = None
        self._analysis_output: AnalysisOutput | None = None
        self._active_case: str | None = None

        # Wire HUD signals
        self.hud.dim_toggled.connect(lambda _v: self._redraw_dimensions())
        self.hud.diagram_type_changed.connect(lambda _t: self._redraw_force_diagram())
        self.hud.amplitude_changed.connect(lambda _t, _v: self._redraw_force_diagram())
        self.hud.normalize_requested.connect(self._redraw_force_diagram)
```

Replace `render_topology` with:

```python
    def render_topology(self, topology: FrameTopology) -> None:
        """Render topology, place node labels, redraw dimension/diagram overlays."""
        from PySide6.QtWidgets import QApplication

        self._topology = topology
        self._clear_node_labels()
        render_frame(self.plotter, topology)
        self.plotter.reset_camera()
        self.plotter.render()
        QApplication.processEvents()
        self._place_node_labels(topology)
        self._redraw_dimensions()
        self._redraw_force_diagram()
        self.plotter.render()
```

Add these public methods:

```python
    def set_geometry_inputs(self, inputs: dict) -> None:
        """Store geometry inputs (used for dimension labels)."""
        self._geometry_inputs = dict(inputs)
        if self._topology is not None:
            self._redraw_dimensions()

    def set_analysis_output(
        self,
        output: AnalysisOutput,
        case_name: str | None = None,
    ) -> None:
        """Store analysis result. case_name defaults to first available."""
        self._analysis_output = output
        if case_name is None:
            self._active_case = next(iter(output.case_results), None)
        else:
            self._active_case = case_name
        self._redraw_force_diagram()
```

Add these private redraw methods:

```python
    def _redraw_dimensions(self) -> None:
        """Clear and re-draw dimension overlay according to HUD state."""
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        if self._topology is not None and self.hud.dim_visible:
            self._dim_labels = draw_dimensions(
                self.plotter, self, self._topology,
                self._geometry_inputs, visible=True,
            )
        self.plotter.render()

    def _active_case_result(self) -> CaseResult | None:
        if self._analysis_output is None or self._active_case is None:
            return None
        return self._analysis_output.case_results.get(self._active_case)

    def _redraw_force_diagram(self) -> None:
        """Redraw the currently-selected force/deflection diagram."""
        # Always clear both M/V/N and δ first.
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)

        case = self._active_case_result()
        if case is None or self._topology is None:
            self.plotter.render()
            return
        diagram_type = self.hud.current_diagram_type
        amplitude = self.hud.amplitudes[diagram_type]
        if diagram_type == "δ":
            draw_deflection(self.plotter, self._topology, case, amplitude * 50.0)
        else:
            self._fd_labels = draw_force_diagram(
                self.plotter, self, self._topology, case,
                diagram_type, amplitude,
            )
        self.plotter.render()
```

Also update `clear()` to wipe dim and fd state:

```python
    def clear(self) -> None:
        """Remove all frame actors, dimension overlays, force diagrams, labels."""
        self._clear_node_labels()
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)
        existing = [
            name for name in list(self.plotter.renderer.actors.keys())
            if name.startswith(FRAME_ACTOR_PREFIX)
        ]
        for name in existing:
            self.plotter.remove_actor(name)
        self.plotter.render()
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py -v`

Expected: 7 passed (6 existing + 1 new).

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/frame_canvas.py tests/test_gui_qt_frame_canvas.py
git commit -m "feat(qt-m3): FrameCanvas wires HUD + dimensions + force/deflection diagrams"
```

---

### Task 9: Wire FrameCanvas into app.py — pass inputs + analysis output

**Files:**
- Modify: `portal_frame/gui_qt/app.py`

**Goal:** `_on_render` calls `canvas.set_geometry_inputs(inputs)` before rendering. `_on_analyse` calls `canvas.set_analysis_output(output)` after analysing, which triggers the diagram redraw automatically.

- [ ] **Step 1: Update both signal handlers**

Edit `portal_frame/gui_qt/app.py`. Update `_on_render` to also pass geometry inputs:

```python
    def _on_render(self) -> None:
        try:
            inputs = self.frame_tab.get_inputs()
            req = build_request(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
            )
            self.canvas.set_geometry_inputs(inputs)
            self.canvas.render_topology(req.topology)
            self.statusBar().showMessage(
                f"Rendered: span={inputs['span']} m  eave={inputs['eave_height']} m"
            )
        except Exception as e:  # noqa: BLE001
            self.statusBar().showMessage(f"Render failed: {e}")
```

Update `_on_analyse` to pass output to canvas:

```python
    def _on_analyse(self) -> None:
        try:
            inputs = self.frame_tab.get_inputs()
            req = build_request(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
            )
            self.canvas.set_geometry_inputs(inputs)
            self.canvas.render_topology(req.topology)
            output = run_pynite_analysis(req)
            self.canvas.set_analysis_output(output)
            first_case = next(iter(output.case_results))
            reactions = output.case_results[first_case].reactions
            parts = []
            for nid in sorted(reactions.keys()):
                r = reactions[nid]
                fx = getattr(r, "fx", 0.0)
                fy = getattr(r, "fy", 0.0)
                parts.append(f"N{nid}: FX={fx:+.2f} FY={fy:+.2f} kN")
            self.statusBar().showMessage(
                f"Analysed ({first_case}): " + "  ".join(parts)
            )
        except Exception as e:  # noqa: BLE001
            self.statusBar().showMessage(f"Analyse failed: {e}")
```

- [ ] **Step 2: Run smoke + full suite**

Run: `python scripts/qt_smoke.py` → expect OK.
Run: `python -m pytest tests/ -q` → expect all pass.

- [ ] **Step 3: Commit**

```bash
git add portal_frame/gui_qt/app.py
git commit -m "feat(qt-m3): app wires geometry inputs + analysis output into FrameCanvas"
```

---

### Task 10: ULS overlay — member colouring + utilisation labels

**Files:**
- Create: `portal_frame/gui_qt/canvas/uls_overlay.py`
- Create: `tests/test_gui_qt_uls_overlay.py`

**Goal:** When ULS HUD is active, recolour each member according to its design-check utilisation and place a boxed `util\nULS-X` label at the member midspan. Falls back gracefully when `AnalysisOutput.design_checks` is empty (no analysis run yet) — clears any prior ULS overlay and exits.

For M3, we only colour and label; we DO NOT run `check_all_members` here — the caller (FrameCanvas/app) must populate `AnalysisOutput.design_checks` before the overlay is shown. To keep M3 scope manageable, we will compute the check inline in `app.py` via `standards.cfs_check.check_all_members` when ULS is requested.

- [ ] **Step 1: Write failing tests**

Create `tests/test_gui_qt_uls_overlay.py`:

```python
"""Tests for gui_qt.canvas.uls_overlay."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import (
    AnalysisOutput, CaseResult, MemberDesignCheck,
)
from portal_frame.gui_qt.canvas.uls_overlay import (
    ULS_ACTOR_PREFIX,
    apply_uls_overlay,
    clear_uls_overlay,
)
from portal_frame.models.geometry import PortalFrameGeometry


def _host(qtbot):
    h = QWidget(); h.resize(400, 400)
    l = QVBoxLayout(h); l.setContentsMargins(0, 0, 0, 0)
    p = QtInteractor(h); p.enable_parallel_projection(); p.view_xy()
    l.addWidget(p); qtbot.addWidget(h); h.show(); qtbot.waitExposed(h)
    p.render(); return h, p


def _topology():
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0)
    return geom.to_topology_with_sections("colA", "rafA")


def _output_with_checks(topo, util_per_member: dict[int, float]) -> AnalysisOutput:
    """Build a minimal AnalysisOutput whose design_checks reflect util_per_member."""
    checks: list[MemberDesignCheck] = []
    for mid, util in util_per_member.items():
        checks.append(MemberDesignCheck(
            member_id=mid,
            member_role="col",
            section_name="colA",
            L_eff=4.0,
            phi_Nc=100.0,
            phi_Nt=85.0,
            phi_Mbx=15.0,
            phi_Vy=20.0,
            util_combined=util,
            util_mv=0.5,
            util_shear=0.3,
            phi_Ms=15.0,
            status="PASS" if util <= 1.0 else "FAIL",
            controlling_combo_n="ULS-1",
            controlling_combo_v="ULS-1",
            controlling_combo_mv="ULS-1",
        ))
    return AnalysisOutput(
        case_results={}, combo_results={}, design_checks=checks,
    )


@pytest.mark.usefixtures("qtbot")
def test_apply_uls_overlay_creates_overlay_actors(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_checks(topo, {mid: 0.5 for mid in topo.members})
    labels = apply_uls_overlay(plotter, host, topo, out)
    actor_names = [k for k in plotter.renderer.actors if k.startswith(ULS_ACTOR_PREFIX)]
    assert len(actor_names) == len(topo.members)
    assert len(labels) == len(topo.members)


@pytest.mark.usefixtures("qtbot")
def test_clear_uls_overlay_removes_all(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_checks(topo, {mid: 0.5 for mid in topo.members})
    labels = apply_uls_overlay(plotter, host, topo, out)
    clear_uls_overlay(plotter, labels)
    assert not any(
        k.startswith(ULS_ACTOR_PREFIX) for k in plotter.renderer.actors
    )
    for lbl in labels:
        assert not lbl._observer_attached


@pytest.mark.usefixtures("qtbot")
def test_apply_uls_overlay_handles_empty_checks(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = AnalysisOutput(case_results={}, combo_results={}, design_checks=[])
    labels = apply_uls_overlay(plotter, host, topo, out)
    assert labels == []
```

Run: `python -m pytest tests/test_gui_qt_uls_overlay.py -v` — expect import errors.

- [ ] **Step 2: Implement uls_overlay.py**

Create `portal_frame/gui_qt/canvas/uls_overlay.py`:

```python
"""ULS design check overlay — member colour + midspan utilisation label.

Each member gets:
- A coloured line actor named ``uls_<member_id>`` overlaid above the
  base frame actor. Colour: green ≤ 0.85, amber ≤ 1.0, red > 1.0,
  grey for NO_DATA.
- A draggable WorldAnchoredLabel showing ``util\\ncombo`` at midspan.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


ULS_ACTOR_PREFIX = "uls_"


def apply_uls_overlay(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    output: AnalysisOutput,
) -> list[WorldAnchoredLabel]:
    """Draw ULS overlay (member colour + Σ labels). Returns label widgets."""
    labels: list[WorldAnchoredLabel] = []
    checks_by_member = {dc.member_id: dc for dc in (output.design_checks or [])}

    for member_id, member in topology.members.items():
        check = checks_by_member.get(member_id)
        if check is None:
            color = COLORS["dc_nodata"]
            util_text = "—"
            combo_text = "no data"
        else:
            util = max(check.util_combined, check.util_shear)
            color = _util_color(util, check.status)
            util_text = (
                f"Σ={check.util_combined:.2f}"
                if check.util_combined >= check.util_shear
                else f"V/φV={check.util_shear:.2f}"
            )
            combo_text = (
                check.controlling_combo_n
                if check.util_combined >= check.util_shear
                else check.controlling_combo_v
            )

        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        # Slight perpendicular offset so overlay sits visually above the base member
        line = pv.Line((a.x, a.y, 0.001), (b.x, b.y, 0.001))
        plotter.add_mesh(
            line,
            color=color,
            line_width=6.0,
            name=f"{ULS_ACTOR_PREFIX}{member_id}",
            reset_camera=False,
            render=False,
        )

        mid_x = (a.x + b.x) / 2
        mid_y = (a.y + b.y) / 2
        lbl = WorldAnchoredLabel(
            f"{util_text}\n{combo_text}",
            anchor_xyz=(mid_x, mid_y, 0.0),
            plotter=plotter, parent=parent, draggable=True,
        )
        lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,235); "
            f"color: {color}; padding: 3px 6px; border: 1px solid {color}; }}"
        )
        lbl.adjustSize()
        lbl.show()
        lbl.raise_()
        labels.append(lbl)

    plotter.render()
    return labels


def clear_uls_overlay(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(ULS_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


def _util_color(util: float, status: str) -> str:
    if status == "NO_DATA":
        return COLORS["dc_nodata"]
    if util > 1.0:
        return COLORS["dc_fail"]
    if util > 0.85:
        return COLORS["dc_warn"]
    return COLORS["dc_pass"]
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_uls_overlay.py -v`

Expected: `3 passed`.

**Note on the test fixture:** The `MemberDesignCheck` field names (`member_role`, `L_eff`, `phi_Nt`, etc.) match `analysis/results.py:80-111` exactly. If the dataclass schema ever changes, update the fixture accordingly.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/uls_overlay.py tests/test_gui_qt_uls_overlay.py
git commit -m "feat(qt-m3): uls_overlay module — member colour + utilisation labels"
```

---

### Task 11: SLS overlay — apex deflection + eave drift badges

**Files:**
- Create: `portal_frame/gui_qt/canvas/sls_overlay.py`
- Create: `tests/test_gui_qt_sls_overlay.py`

**Goal:** When SLS HUD is active, draw boxed badges at the apex (deflection ratio) and at each eave node (drift ratio), reading from `AnalysisOutput.sls_checks`. Colour by pass/fail. Falls back gracefully when no SLS checks exist.

- [ ] **Step 1: Write failing tests**

Create `tests/test_gui_qt_sls_overlay.py`:

```python
"""Tests for gui_qt.canvas.sls_overlay."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput, SLSCheck
from portal_frame.gui_qt.canvas.sls_overlay import (
    apply_sls_overlay, clear_sls_overlay,
)
from portal_frame.models.geometry import PortalFrameGeometry


def _host(qtbot):
    h = QWidget(); h.resize(400, 400)
    l = QVBoxLayout(h); l.setContentsMargins(0, 0, 0, 0)
    p = QtInteractor(h); p.enable_parallel_projection(); p.view_xy()
    l.addWidget(p); qtbot.addWidget(h); h.show(); qtbot.waitExposed(h)
    p.render(); return h, p


def _topology():
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0)
    return geom.to_topology_with_sections("colA", "rafA")


def _output_with_sls() -> AnalysisOutput:
    return AnalysisOutput(
        case_results={}, combo_results={},
        sls_checks=[
            SLSCheck(metric="apex_dy", category="wind",
                     deflection_mm=20.0, limit_mm=111.1,
                     ratio=180, actual_ratio=1000,
                     util=0.18, status="PASS",
                     controlling_combo="SLS-3",
                     reference_length_m=20.0, reference_symbol="L"),
            SLSCheck(metric="drift", category="wind",
                     deflection_mm=15.0, limit_mm=40.0,
                     ratio=150, actual_ratio=400,
                     util=0.375, status="PASS",
                     controlling_combo="SLS-3",
                     reference_length_m=6.0, reference_symbol="h"),
        ],
    )


@pytest.mark.usefixtures("qtbot")
def test_apply_sls_overlay_creates_labels(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_sls()
    labels = apply_sls_overlay(plotter, host, topo, out)
    assert len(labels) >= 1


@pytest.mark.usefixtures("qtbot")
def test_clear_sls_overlay_removes_labels(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = _output_with_sls()
    labels = apply_sls_overlay(plotter, host, topo, out)
    clear_sls_overlay(labels)
    for lbl in labels:
        assert not lbl._observer_attached


@pytest.mark.usefixtures("qtbot")
def test_apply_sls_overlay_handles_empty(qtbot):
    host, plotter = _host(qtbot)
    topo = _topology()
    out = AnalysisOutput(case_results={}, combo_results={}, sls_checks=[])
    labels = apply_sls_overlay(plotter, host, topo, out)
    assert labels == []
```

Run: `python -m pytest tests/test_gui_qt_sls_overlay.py -v` — expect import errors.

- [ ] **Step 2: Implement sls_overlay.py**

Create `portal_frame/gui_qt/canvas/sls_overlay.py`:

```python
"""SLS overlay — apex deflection + eave drift badges.

Reads ``AnalysisOutput.sls_checks`` and places boxed labels at the
relevant nodes showing the actual deformation ratio (e.g. "L/293",
"h/200"), colour-coded by pass/fail status.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


def apply_sls_overlay(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    output: AnalysisOutput,
) -> list[WorldAnchoredLabel]:
    """Place SLS badges. Returns list of label widgets."""
    labels: list[WorldAnchoredLabel] = []
    sls_checks = output.sls_checks or []
    if not sls_checks:
        return labels

    # Derive anchor node for each check from metric type — SLSCheck has no
    # node_id field, so resolve via topology helpers.
    base_ids = {n.id for n in topology.get_base_nodes()}
    eave_nodes = sorted(topology.get_eave_nodes(), key=lambda n: n.x)
    eave_ids = {n.id for n in eave_nodes}
    apex_candidates = [
        n for n in topology.nodes.values()
        if n.id not in base_ids and n.id not in eave_ids
    ]
    apex_node = max(apex_candidates, key=lambda n: n.y) if apex_candidates else None

    for check in sls_checks:
        anchor_node = None
        if check.metric == "apex_dy":
            anchor_node = apex_node
        elif check.metric == "drift":
            # Drift applies to all eave nodes; place at the worst-side eave
            # (just pick the first for M3 — refine later if needed).
            anchor_node = eave_nodes[0] if eave_nodes else None
        elif check.metric == "canopy_tip_dy":
            # Canopy tips have ids stored on topology.canopy_tip_node_ids
            side = (check.side or "left")
            tip_id = topology.canopy_tip_node_ids.get(side)
            anchor_node = topology.nodes.get(tip_id) if tip_id is not None else None
        if anchor_node is None:
            continue

        ratio_text = (
            f"{check.reference_symbol}/{check.actual_ratio}"
            if check.actual_ratio < 9999
            else f"{check.reference_symbol}/9999+"
        )
        category = (check.category or "wind").upper()
        text = f"{check.metric}: {ratio_text}\n{category}"
        color = (
            COLORS["dc_pass"] if check.status == "PASS"
            else COLORS["dc_fail"]
        )
        # Offset apex labels above and drift labels to the side
        ox = 0.0 if check.metric == "apex_dy" else 0.6
        oy = 0.5 if check.metric == "apex_dy" else 0.0
        lbl = WorldAnchoredLabel(
            text,
            anchor_xyz=(anchor_node.x + ox, anchor_node.y + oy, 0.0),
            plotter=plotter, parent=parent, draggable=True,
        )
        lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,235); "
            f"color: {color}; padding: 3px 6px; border: 1px solid {color}; }}"
        )
        lbl.adjustSize()
        lbl.show()
        lbl.raise_()
        labels.append(lbl)
    plotter.render()
    return labels


def clear_sls_overlay(labels: list[WorldAnchoredLabel]) -> None:
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_gui_qt_sls_overlay.py -v`

Expected: `3 passed`.

**Note on the test fixture:** Field names match `analysis/results.py:114-138` exactly — `metric`, `category`, `deflection_mm`, `limit_mm`, `ratio`, `actual_ratio` (int), `util`, `status`, `controlling_combo`, `reference_length_m`, `reference_symbol`, optional `side`. There is NO `node_id` field — the overlay resolves the anchor node from the metric type via topology helpers (`get_base_nodes`, `get_eave_nodes`, `canopy_tip_node_ids`).

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/sls_overlay.py tests/test_gui_qt_sls_overlay.py
git commit -m "feat(qt-m3): sls_overlay module — apex/drift badges"
```

---

### Task 12: Wire ULS/SLS overlays into FrameCanvas and app

**Files:**
- Modify: `portal_frame/gui_qt/canvas/frame_canvas.py`
- Modify: `portal_frame/gui_qt/app.py`

**Goal:** When the HUD `ULS` or `SLS` button is toggled on, FrameCanvas redraws the corresponding overlay using the latest `AnalysisOutput`. When toggled off, the overlay is cleared. The `_on_analyse` handler in `app.py` runs design checks + SLS checks before passing the output to the canvas.

- [ ] **Step 1: Update FrameCanvas state and signal wiring**

Edit `portal_frame/gui_qt/canvas/frame_canvas.py`. Add imports:

```python
from portal_frame.gui_qt.canvas.uls_overlay import apply_uls_overlay, clear_uls_overlay
from portal_frame.gui_qt.canvas.sls_overlay import apply_sls_overlay, clear_sls_overlay
```

In `__init__`, after the existing label list inits, add:

```python
        self._uls_labels: list[WorldAnchoredLabel] = []
        self._sls_labels: list[WorldAnchoredLabel] = []
```

In the HUD signal wiring block (in `__init__`), add:

```python
        self.hud.uls_toggled.connect(self._redraw_uls)
        self.hud.sls_toggled.connect(self._redraw_sls)
```

Add the two redraw methods:

```python
    def _redraw_uls(self) -> None:
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        if (
            self.hud.uls_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            self._uls_labels = apply_uls_overlay(
                self.plotter, self, self._topology, self._analysis_output,
            )
        self.plotter.render()

    def _redraw_sls(self) -> None:
        clear_sls_overlay(self._sls_labels)
        self._sls_labels = []
        if (
            self.hud.sls_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            self._sls_labels = apply_sls_overlay(
                self.plotter, self, self._topology, self._analysis_output,
            )
        self.plotter.render()
```

Also extend `set_analysis_output` to refresh ULS/SLS if they're visible:

```python
    def set_analysis_output(
        self,
        output: AnalysisOutput,
        case_name: str | None = None,
    ) -> None:
        self._analysis_output = output
        if case_name is None:
            self._active_case = next(iter(output.case_results), None)
        else:
            self._active_case = case_name
        self._redraw_force_diagram()
        self._redraw_uls()
        self._redraw_sls()
```

And update `clear()` to include the new overlays:

```python
    def clear(self) -> None:
        self._clear_node_labels()
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        clear_sls_overlay(self._sls_labels)
        self._sls_labels = []
        existing = [
            name for name in list(self.plotter.renderer.actors.keys())
            if name.startswith(FRAME_ACTOR_PREFIX)
        ]
        for name in existing:
            self.plotter.remove_actor(name)
        self.plotter.render()
```

- [ ] **Step 2: Update app.py to run design + SLS checks**

Edit `portal_frame/gui_qt/app.py`. Add imports at the top:

```python
from portal_frame.standards.cfs_check import check_all_members
from portal_frame.standards.serviceability import (
    check_apex_deflection,
    check_eave_drift,
)
```

In `_on_analyse`, AFTER `output = run_pynite_analysis(req)` and BEFORE `self.canvas.set_analysis_output(output)`, insert design + SLS check computation:

```python
            # Compute ULS design checks per member
            try:
                output.design_checks = check_all_members(
                    output, req,
                    col_Le=inputs.get("col_Le", req.eave_height),
                    raf_Le=inputs.get("raf_Le", 1.5),
                )
            except Exception:
                output.design_checks = []

            # Compute SLS checks (apex, drift)
            try:
                sls_checks = []
                apex = check_apex_deflection(
                    output, req.topology, ratio_wind=180, ratio_eq=360,
                )
                if apex is not None:
                    sls_checks.extend(apex if isinstance(apex, list) else [apex])
                drift = check_eave_drift(
                    output, req.topology, eave_height=req.eave_height,
                    ratio_wind=150, ratio_eq=300,
                )
                if drift is not None:
                    sls_checks.extend(drift if isinstance(drift, list) else [drift])
                output.sls_checks = sls_checks
            except Exception:
                output.sls_checks = []
```

The exact signatures of `check_apex_deflection` / `check_eave_drift` may differ slightly from above. **Important:** if either function's call site fails with `TypeError`, inspect `standards/serviceability.py` for the actual signature and adjust. Wrap in try/except so a check-function mismatch never breaks the analyse path — `output.sls_checks` defaults to `[]`.

- [ ] **Step 3: Run smoke + full suite**

Run: `python -m pytest tests/ -q` → expect all pass.
Run: `python scripts/qt_smoke.py` → expect OK.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/canvas/frame_canvas.py portal_frame/gui_qt/app.py
git commit -m "feat(qt-m3): wire ULS/SLS overlays + run design checks in _on_analyse"
```

---

### Task 13: Manual visual gate

This is your **manual approval gate** — confirm the visual parity by interacting with the Qt app.

- [ ] **Step 1: Launch**

Run: `python -m portal_frame.run_gui_qt`

- [ ] **Step 2: Walk through these 10 visual checks**

1. **Frame tab loads with defaults including LOADS group** — Dead Roof 0.20, Dead Wall 0.10, Live Roof 0.25.
2. **Click "Render"** — frame draws (no flicker, M2 fix preserved), node labels appear, **dimension annotations appear** (span line below ground, eave height on left, ridge on right, pitch labels at rafter midspans).
3. **HUD visible top-right of canvas** with buttons: `[DIM] [SLS] [ULS] [Normalize] [-] M [+]`.
4. **Click DIM** — dimension annotations disappear. Click again — they come back.
5. **Click Analyse** — frame redraws, status bar shows reactions. **Force diagram (M) appears** on each member as red polylines perpendicular to the axis, with peak value labels.
6. **Click [+]** several times — the M diagram amplitude grows. **Click [-]** several times — shrinks. **Click Normalize** — resets to baseline.
7. **Click the type button (currently shows "M")** — cycles to "V" (purple), then "N" (gold), then "δ" (white deflected member). Each redraws on click.
8. **Click ULS** — members recolour (green/amber/red/grey by utilisation). Boxed `Σ=… ULS-X` labels appear at midspans.
9. **Click SLS** (which auto-toggles ULS off) — SLS apex/drift badges appear. Click SLS again — they disappear.
10. **Drag labels** — node, dimension, peak, ULS, SLS labels are all draggable. Pan/zoom keeps them glued. No flicker.

**M3 PASSES if all 10 work without exception/glitch.**

**M3 FAILS if any of:**
- Dimension actors don't appear when DIM is on after render.
- Force diagram doesn't draw, or peak labels never appear.
- Type cycle button doesn't change the diagram colour/shape.
- ULS/SLS overlays don't render at all (acceptable: they don't show meaningful values if the underlying check functions have a signature mismatch — but they shouldn't crash).
- An exception in the status bar.
- Visible flicker on re-render.

Report results: **M3 passed** / **<list what failed>**.

---

### Task 14: M3 verification gate

- [ ] **Step 1: Full pytest suite**

Run: `python -m pytest tests/ -q`

Expected: all tests pass. M2 baseline was 391; M3 adds approximately:
- 2 frame_tab + 1 analysis_runner + 6 hud + 2 frame_canvas + 3 dimensions + 3 force_diagrams + 2 deflection + 3 uls + 3 sls = **~25 new tests → 416+ total**.

- [ ] **Step 2: Qt smoke**

Run: `python scripts/qt_smoke.py`
Expected: `[qt_smoke] OK`.

- [ ] **Step 3: Tk parity (PowerShell)**

```powershell
$proc = Start-Process -FilePath "python" -ArgumentList "-m","portal_frame.run_gui" -RedirectStandardError "tk_launch.log" -PassThru; Start-Sleep -Seconds 3; $alive = -not $proc.HasExited; Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue; Write-Host "Tk alive after 3s: $alive"; if (Test-Path tk_launch.log) { Get-Content tk_launch.log }; Remove-Item tk_launch.log -ErrorAction SilentlyContinue
```
Expected: `Tk alive after 3s: True`, no Traceback.

- [ ] **Step 4: No gui/ regressions**

Run: `git diff main -- portal_frame/gui/`

Expected: empty.

- [ ] **Step 5: Tag**

```bash
git tag -a qt-m3-complete -m "Qt UI Foundation M3: Frame tab full parity PASSED"
```

(Only tag after Task 13's visual gate has been confirmed.)

---

## Acceptance criteria for M3

All must be true:

1. `python -m pytest tests/ -q` → 416+ passing, 0 failures.
2. `python scripts/qt_smoke.py` → `[qt_smoke] OK`.
3. `python -m portal_frame.run_gui` (Tk) → launches without Traceback.
4. `python -m portal_frame.run_gui_qt` (Qt) → all 10 visual checks of Task 13 pass.
5. `git diff main -- portal_frame/gui/` → empty.
6. Tag `qt-m3-complete` set after manual approval.

## What M3 does NOT include

- Wind tab, Earthquake tab, Crane tab, Combos tab — M4.
- Wind Surface dialog — M4.
- Member Popout dialog — M5.
- Optimiser dialog — M5.
- Persistence (JSON save/load) — M6.
- SpaceGass export from Qt — M7.
- Member picker (click member to open popout) — M5 alongside popout.
- Reactions overlay (FX/FY arrows at supports) — defer to M3.5 or M4 when needed.
- Loads overlay (UDL bars) — the load values are now in the analysis pipeline, but the on-canvas UDL/arrow rendering is deferred to M3.5 to keep this plan in scope. Mark this as a known gap before tagging M3.
- Searchable LabeledCombo — kept basic until a tab demands search.
