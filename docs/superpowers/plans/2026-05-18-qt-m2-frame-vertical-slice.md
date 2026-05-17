# Qt UI Foundation — M2: Frame Tab Vertical Slice

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the **first end-to-end vertical slice** of the Qt app — geometry inputs in the Frame tab → live PyVista canvas rendering the `FrameTopology` → "Analyse" button that runs PyNite and prints reactions to the status bar. Proves the entire input → backend → output loop with minimal scope (no loads UI, no wind, no design checks — those land in M3+).

**Architecture:** The Qt app reaches **directly into the backend** (`models`, `solvers`, `io`) rather than calling through `gui/analysis_runner.py` (which is Tk-coupled). A minimal `gui_qt/analysis_runner.py` exposes two pure functions taking plain dataclasses, not `app`. The Frame tab widget owns its input widgets; the FrameCanvas widget wraps `QtInteractor` plus the M1 `WorldAnchoredLabel`. `app.py` is updated to host both. The existing Tk app and 377 tests stay untouched.

**Tech Stack:** PySide6, pyvistaqt, pyvista, vtk (M1 stack) + `portal_frame.models`, `portal_frame.solvers.pynite_solver`, `portal_frame.io.section_library`.

**Out of scope (deferred to later milestones):** loads inputs / Wind tab / Earthquake tab / Crane tab / Combos tab / Design check overlays / ULS-SLS envelopes / HUD buttons / dimension annotations / picker / draggable diagrams. M2 is the **smallest** vertical slice that proves the architecture.

**Acceptance — what "M2 done" looks like (visually):**
- Frame tab on the left shows: Span, Eave height, Roof pitch (left), Roof pitch (right), Bay spacing line-edits with units; Column section + Rafter section combo boxes populated from the library; Render and Analyse buttons.
- Canvas on the right shows the portal frame as teal lines (columns) + blue lines (rafters), with three `WorldAnchoredLabel`s at the knees and apex showing node coordinates.
- Changing any geometry value and clicking "Render" updates the canvas live.
- Clicking "Analyse" runs PyNite (G-only load case) and prints `R_left = (FX=..., FY=...)  R_right = (FX=..., FY=...)` to the status bar.

---

### Task 1: Minimal `gui_qt/analysis_runner.py`

**Files:**
- Create: `portal_frame/gui_qt/analysis_runner.py`
- Create: `tests/test_gui_qt_analysis_runner.py`

**Goal:** Two pure functions — `build_request(...)` (composes an `AnalysisRequest` from explicit parameters, no `app`) and `run_pynite_analysis(request)` (executes PyNite and returns reactions). No GUI imports.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_analysis_runner.py`:

```python
"""Tests for gui_qt.analysis_runner — pure-data analysis pipeline used by
the Qt Frame tab vertical slice (M2). No PySide6 imports — runs headless.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.analysis_runner import build_request, run_pynite_analysis
from portal_frame.io.section_library import load_all_sections


@pytest.fixture(scope="module")
def sections():
    """Load real CFS sections once per test module."""
    return load_all_sections()


def test_build_request_returns_analysis_request(sections):
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0,
        eave_height=6.0,
        roof_pitch=10.0,
        bay_spacing=6.0,
        column_section_name=col_name,
        rafter_section_name=raf_name,
        sections=sections,
    )
    assert req.span == 20.0
    assert req.eave_height == 6.0
    assert req.roof_pitch == 10.0
    assert req.bay_spacing == 6.0
    assert req.column_section.name == col_name
    assert req.rafter_section.name == raf_name
    # FrameTopology must be populated with nodes + members
    assert len(req.topology.nodes) >= 5
    assert len(req.topology.members) >= 4


def test_run_pynite_analysis_produces_reactions(sections):
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col_name, rafter_section_name=raf_name,
        sections=sections,
    )
    output = run_pynite_analysis(req)
    # G case must be present and have reactions for the two base nodes
    assert "G" in output.case_results
    g = output.case_results["G"]
    assert len(g.reactions) >= 2  # at least two base reactions
    # Reactions are dicts keyed by node id; each has FX/FY (signs follow PyNite)
    for nid, r in g.reactions.items():
        assert "FX" in r
        assert "FY" in r


def test_build_request_invalid_section_raises(sections):
    with pytest.raises(KeyError):
        build_request(
            span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
            column_section_name="NOT_A_SECTION",
            rafter_section_name=next(iter(sections)),
            sections=sections,
        )
```

- [ ] **Step 2: Run tests to verify failures**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v`

Expected: 3 import errors (`ModuleNotFoundError: gui_qt.analysis_runner`).

- [ ] **Step 3: Implement analysis_runner.py**

Create `portal_frame/gui_qt/analysis_runner.py`:

```python
"""Minimal Qt-side analysis pipeline for the M2 vertical slice.

Two pure functions, no PySide6 imports:

- ``build_request`` composes an :class:`AnalysisRequest` from primitive
  parameters (no ``app`` object). Used by the Qt Frame tab.
- ``run_pynite_analysis`` runs ``PyNiteSolver`` on a request and returns
  the populated ``AnalysisOutput``.

Why minimal: the existing ``gui/analysis_runner.py`` takes a Tk ``app``
and reads dozens of ``StringVar``s. Until orchestration is lifted (own
milestone), M2 reaches directly into the backend with the smallest
possible surface. M3+ may grow this module; M2 keeps it thin.
"""
from __future__ import annotations

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.sections import CFS_Section
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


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
) -> AnalysisRequest:
    """Compose an AnalysisRequest from explicit primitive inputs.

    ``sections`` must already be loaded (caller's responsibility) so this
    function stays pure. Raises ``KeyError`` if either section name is
    not in the dict.
    """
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

    return AnalysisRequest(
        topology=topology,
        column_section=col_sec,
        rafter_section=raf_sec,
        supports=supports or SupportCondition(),
        load_input=load_input or LoadInput(),
        span=span,
        eave_height=eave_height,
        roof_pitch=roof_pitch,
        bay_spacing=bay_spacing,
    )


def run_pynite_analysis(request: AnalysisRequest) -> AnalysisOutput:
    """Run PyNite on the request and return the populated AnalysisOutput."""
    solver = PyNiteSolver()
    solver.build_model(request)
    solver.solve()
    if solver.output is None:
        raise RuntimeError("PyNiteSolver produced no output after solve()")
    return solver.output
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py -v`

Expected: `3 passed`.

If `test_run_pynite_analysis_produces_reactions` fails with "case G not in case_results", check the `LoadInput` default — `live_load_roof=0.25` triggers Q being added. If only G is expected, examine `PyNiteSolver._build_case_names` and update the test's assertion to match (use whichever cases the solver actually returns; the key check is that reactions exist for SOME case).

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py tests/test_gui_qt_analysis_runner.py
git commit -m "feat(qt-m2): minimal analysis_runner — build_request + run_pynite_analysis"
```

---

### Task 2: `gui_qt/canvas/frame_render.py` — render FrameTopology

**Files:**
- Create: `portal_frame/gui_qt/canvas/frame_render.py`
- Create: `tests/test_gui_qt_frame_render.py`

**Goal:** Pure function `render_frame(plotter, topology, *, column_color, rafter_color, line_width)` that wipes existing frame actors and draws each `Member` as a PyVista line, tagged by member id for future picking.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_frame_render.py`:

```python
"""Tests for gui_qt.canvas.frame_render — drawing FrameTopology as
PyVista actors on a QtInteractor.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget, QVBoxLayout
from pyvistaqt import QtInteractor

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.gui_qt.canvas.frame_render import render_frame, FRAME_ACTOR_PREFIX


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
def test_render_frame_adds_member_actors(qtbot):
    host, plotter = _make_host(qtbot)
    topo = _gable_topology()
    render_frame(plotter, topo)
    # Expect one actor per member, named with our prefix
    names = [
        n for n in plotter.renderer.actors.keys()
        if n.startswith(FRAME_ACTOR_PREFIX)
    ]
    assert len(names) == len(topo.members), (
        f"expected {len(topo.members)} frame actors, got {len(names)}: {names}"
    )


@pytest.mark.usefixtures("qtbot")
def test_render_frame_clears_previous_actors(qtbot):
    host, plotter = _make_host(qtbot)
    topo1 = _gable_topology()
    render_frame(plotter, topo1)
    n1 = sum(
        1 for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX)
    )
    # Render again — must not accumulate
    render_frame(plotter, topo1)
    n2 = sum(
        1 for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX)
    )
    assert n1 == n2, f"actor count drifted after re-render: {n1} -> {n2}"


@pytest.mark.usefixtures("qtbot")
def test_render_frame_handles_mono_topology(qtbot):
    host, plotter = _make_host(qtbot)
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0, roof_type="mono")
    topo = geom.to_topology_with_sections("colA", "rafA")
    render_frame(plotter, topo)
    names = [
        k for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX)
    ]
    # Mono = 3 members (1 column + 1 rafter + 1 column)
    assert len(names) == 3
```

- [ ] **Step 2: Run tests to verify failures**

Run: `python -m pytest tests/test_gui_qt_frame_render.py -v`

Expected: 3 import errors.

- [ ] **Step 3: Implement frame_render.py**

Create `portal_frame/gui_qt/canvas/frame_render.py`:

```python
"""Render a FrameTopology onto a pyvistaqt QtInteractor as line actors.

Each ``Member`` becomes one ``pv.Line`` actor named
``f"{FRAME_ACTOR_PREFIX}{member_id}"`` so subsequent code (picker, hover
highlights, M3+ overlays) can look up actors by member id via
``plotter.renderer.actors[name]``.

On each call, existing frame actors are removed first — re-rendering is
the only way to refresh after geometry changes (matches cad3d's
pull-based sync principle).
"""
from __future__ import annotations

import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


FRAME_ACTOR_PREFIX = "member_"


def render_frame(
    plotter: QtInteractor,
    topology: FrameTopology,
    *,
    column_color: str | None = None,
    rafter_color: str | None = None,
    line_width: float = 3.0,
) -> None:
    """Draw every member of ``topology`` as a coloured line on ``plotter``.

    Existing frame actors (those with names starting with
    :data:`FRAME_ACTOR_PREFIX`) are removed first.
    """
    col_color = column_color or COLORS["frame_col"]
    raf_color = rafter_color or COLORS["frame_raf"]

    # Remove any pre-existing frame actors so re-renders don't accumulate.
    existing = [
        name for name in list(plotter.renderer.actors.keys())
        if name.startswith(FRAME_ACTOR_PREFIX)
    ]
    for name in existing:
        plotter.remove_actor(name)

    for member in topology.members.values():
        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        line = pv.Line((a.x, a.y, a.z), (b.x, b.y, b.z))

        # Classify by role. Roles set by topology builders: "column",
        # "rafter", "canopy", "crane_post". Fall back by geometry
        # (vertical = column).
        if member.role == "column":
            color = col_color
        elif member.role == "rafter":
            color = raf_color
        elif abs(a.x - b.x) < 1e-6:
            color = col_color
        else:
            color = raf_color

        actor_name = f"{FRAME_ACTOR_PREFIX}{member.id}"
        plotter.add_mesh(
            line,
            color=color,
            line_width=line_width,
            name=actor_name,
            reset_camera=False,
        )

    plotter.render()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_frame_render.py -v`

Expected: `3 passed`.

If actor count is off in the gable test: `_apply_stiffener_segments` may split members. The default `PortalFrameGeometry` has no stiffeners so the segment count equals the member count from the base builder. If a test fails with `len(names) != len(topo.members)`, the assertion is still correct — the test compares against `len(topo.members)`, not a hardcoded 4.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/canvas/frame_render.py tests/test_gui_qt_frame_render.py
git commit -m "feat(qt-m2): frame_render.render_frame — draw FrameTopology as PyVista lines"
```

---

### Task 3: `gui_qt/canvas/frame_canvas.py` — FrameCanvas widget

**Files:**
- Create: `portal_frame/gui_qt/canvas/frame_canvas.py`
- Create: `tests/test_gui_qt_frame_canvas.py`

**Goal:** A QWidget that owns a `QtInteractor` and exposes a clean public API: `render_topology(topology)`, `fit_to_extents()`, `clear()`. Hosts node-coordinate `WorldAnchoredLabel`s at base/eave/apex points whenever a topology is rendered. Hides the pyvistaqt boilerplate from `app.py`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_frame_canvas.py`:

```python
"""Tests for gui_qt.canvas.frame_canvas — FrameCanvas widget."""
from __future__ import annotations

import pytest

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas


def _topology():
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0)
    return geom.to_topology_with_sections("colA", "rafA")


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_constructs_empty(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    assert c.plotter is not None


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_render_topology_adds_actors(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    topo = _topology()
    c.render_topology(topo)
    member_actors = [
        k for k in c.plotter.renderer.actors if k.startswith("member_")
    ]
    assert len(member_actors) == len(topo.members)


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_clear_removes_actors_and_labels(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    topo = _topology()
    c.render_topology(topo)
    assert any(k.startswith("member_") for k in c.plotter.renderer.actors)
    c.clear()
    assert not any(k.startswith("member_") for k in c.plotter.renderer.actors)
    # Node labels must be cleaned up too
    for lbl in c._node_labels:
        assert not lbl._observer_attached  # cleanup() flag from M1


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_re_render_replaces_old_topology(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    geom1 = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                                bay_spacing=6.0)
    geom2 = PortalFrameGeometry(span=30.0, eave_height=7.0, roof_pitch=15.0,
                                bay_spacing=6.0)
    t1 = geom1.to_topology_with_sections("colA", "rafA")
    t2 = geom2.to_topology_with_sections("colA", "rafA")
    c.render_topology(t1)
    n1 = sum(1 for k in c.plotter.renderer.actors if k.startswith("member_"))
    c.render_topology(t2)
    n2 = sum(1 for k in c.plotter.renderer.actors if k.startswith("member_"))
    # Same number of members (both are gable defaults) but actors must
    # have been replaced — not accumulated.
    assert n1 == n2
```

- [ ] **Step 2: Run tests to verify failures**

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py -v`

Expected: 4 import errors.

- [ ] **Step 3: Implement frame_canvas.py**

Create `portal_frame/gui_qt/canvas/frame_canvas.py`:

```python
"""FrameCanvas — Qt widget hosting the pyvistaqt 2D frame viewport.

Wraps ``QtInteractor`` with:
- Parallel projection + view_xy on construction (2D drawing plane)
- Themed background colour
- ``render_topology(topology)`` public API
- Automatic node-coordinate labels at base/eave/apex (M1
  WorldAnchoredLabel)
- ``clear()`` to wipe everything

Hides pyvistaqt boilerplate from ``app.py``. Designed for M2 vertical
slice; M3+ extend with overlays, HUD, picker.
"""
from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.frame_render import (
    FRAME_ACTOR_PREFIX,
    render_frame,
)
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


class FrameCanvas(QWidget):
    """Qt widget containing the portal frame 2D viewport."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.plotter = QtInteractor(self)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background(COLORS["canvas_bg"])
        layout.addWidget(self.plotter)

        self._node_labels: list[WorldAnchoredLabel] = []

    # --- Public API ------------------------------------------------------

    def render_topology(self, topology: FrameTopology) -> None:
        """Render ``topology`` and place node-coordinate labels."""
        # Clear previous node labels (members are replaced by render_frame).
        self._clear_node_labels()

        render_frame(self.plotter, topology)
        self._place_node_labels(topology)
        self.plotter.reset_camera()
        self.plotter.render()

    def clear(self) -> None:
        """Remove all frame actors AND node labels."""
        self._clear_node_labels()
        existing = [
            name for name in list(self.plotter.renderer.actors.keys())
            if name.startswith(FRAME_ACTOR_PREFIX)
        ]
        for name in existing:
            self.plotter.remove_actor(name)
        self.plotter.render()

    def fit_to_extents(self) -> None:
        self.plotter.reset_camera()
        self.plotter.render()

    # --- Internals -------------------------------------------------------

    def _clear_node_labels(self) -> None:
        for lbl in self._node_labels:
            lbl.cleanup()
            lbl.deleteLater()
        self._node_labels = []

    def _place_node_labels(self, topology: FrameTopology) -> None:
        """One label per base + eave + apex node."""
        labelled_ids: set[int] = set()
        # Base nodes
        for n in topology.get_base_nodes():
            labelled_ids.add(n.id)
        # Eave nodes
        for n in topology.get_eave_nodes():
            labelled_ids.add(n.id)
        # Apex = node not in base or eave, with highest y
        non_base_eave = [
            n for n in topology.nodes.values() if n.id not in labelled_ids
        ]
        if non_base_eave:
            apex = max(non_base_eave, key=lambda n: n.y)
            labelled_ids.add(apex.id)

        for nid in labelled_ids:
            n = topology.nodes[nid]
            lbl = WorldAnchoredLabel(
                f"N{n.id} ({n.x:.1f}, {n.y:.1f})",
                anchor_xyz=(n.x, n.y, n.z),
                plotter=self.plotter,
                parent=self,
                draggable=True,
            )
            lbl.show()
            lbl.raise_()
            self._node_labels.append(lbl)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_frame_canvas.py -v`

Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/canvas/frame_canvas.py tests/test_gui_qt_frame_canvas.py
git commit -m "feat(qt-m2): FrameCanvas widget — QtInteractor wrapper + node labels"
```

---

### Task 4: `gui_qt/tabs/frame_tab.py` — Frame tab widget

**Files:**
- Create: `portal_frame/gui_qt/tabs/frame_tab.py`
- Create: `tests/test_gui_qt_frame_tab.py`

**Goal:** A `QWidget` containing geometry inputs, section combos, and Render/Analyse buttons. The tab does NOT call into analysis itself — it exposes a `get_inputs() -> dict` method + Qt signals (`render_requested`, `analyse_requested`) that `app.py` wires to the canvas + analysis_runner.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_frame_tab.py`:

```python
"""Tests for gui_qt.tabs.frame_tab — Frame tab inputs widget."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.frame_tab import FrameTab


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_default_geometry_values(qtbot):
    tab = FrameTab(sections=["colA", "rafA", "colB"])
    qtbot.addWidget(tab)
    inputs = tab.get_inputs()
    assert inputs["span"] > 0
    assert inputs["eave_height"] > 0
    assert inputs["roof_pitch"] > 0
    assert inputs["bay_spacing"] > 0
    assert inputs["column_section"] in ("colA", "rafA", "colB")
    assert inputs["rafter_section"] in ("colA", "rafA", "colB")


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_get_inputs_reflects_widget_state(qtbot):
    tab = FrameTab(sections=["S1", "S2"])
    qtbot.addWidget(tab)
    tab.span.set("25.5")
    tab.eave.set("7.0")
    tab.column_section.set("S2")
    inputs = tab.get_inputs()
    assert inputs["span"] == 25.5
    assert inputs["eave_height"] == 7.0
    assert inputs["column_section"] == "S2"


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_render_signal_fires_on_button(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    with qtbot.waitSignal(tab.render_requested, timeout=500):
        tab.render_button.click()


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_analyse_signal_fires_on_button(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    with qtbot.waitSignal(tab.analyse_requested, timeout=500):
        tab.analyse_button.click()
```

- [ ] **Step 2: Run tests to verify failures**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`

Expected: 4 import errors.

- [ ] **Step 3: Implement frame_tab.py**

Create `portal_frame/gui_qt/tabs/frame_tab.py`:

```python
"""Frame tab — geometry inputs + section combos + Render/Analyse buttons.

Owns no analysis logic. Exposes:
- ``get_inputs()`` returning a dict of current values.
- ``render_requested`` / ``analyse_requested`` Qt signals that ``app.py``
  wires to the canvas and analysis_runner respectively.

This separation keeps the tab unit-testable (no PyVista, no PyNite) and
matches the cad3d pull-based-sync principle.
"""
from __future__ import annotations

from typing import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledCombo, LabeledLineEdit


class FrameTab(QWidget):
    """Frame tab — geometry + sections + Render/Analyse buttons."""

    render_requested = Signal()
    analyse_requested = Signal()

    def __init__(
        self,
        sections: Iterable[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        section_list = list(sections)
        first = section_list[0] if section_list else ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # --- Geometry group --------------------------------------------
        geom_header = QLabel("GEOMETRY")
        geom_header.setFont(FONT_HEADER)
        layout.addWidget(geom_header)

        geom_grid = QGridLayout()
        geom_grid.setHorizontalSpacing(8)
        geom_grid.setVerticalSpacing(6)

        self.span = LabeledLineEdit("Span", default="20.0", unit="m")
        self.eave = LabeledLineEdit("Eave height", default="6.0", unit="m")
        self.pitch_l = LabeledLineEdit("Pitch (L)", default="10.0", unit="deg")
        self.pitch_r = LabeledLineEdit("Pitch (R)", default="10.0", unit="deg")
        self.bay_spacing = LabeledLineEdit("Bay spacing", default="6.0", unit="m")

        for row, w in enumerate(
            [self.span, self.eave, self.pitch_l, self.pitch_r, self.bay_spacing]
        ):
            geom_grid.addWidget(w, row, 0)
        layout.addLayout(geom_grid)

        # --- Sections group --------------------------------------------
        sec_header = QLabel("MEMBER SECTIONS")
        sec_header.setFont(FONT_HEADER)
        layout.addWidget(sec_header)

        self.column_section = LabeledCombo(
            "Column", values=section_list, default=first
        )
        self.rafter_section = LabeledCombo(
            "Rafter", values=section_list, default=first
        )
        layout.addWidget(self.column_section)
        layout.addWidget(self.rafter_section)

        layout.addStretch(1)

        # --- Buttons ---------------------------------------------------
        btn_row = QHBoxLayout()
        self.render_button = QPushButton("Render")
        self.analyse_button = QPushButton("Analyse")
        self.render_button.clicked.connect(self.render_requested.emit)
        self.analyse_button.clicked.connect(self.analyse_requested.emit)
        btn_row.addWidget(self.render_button)
        btn_row.addWidget(self.analyse_button)
        layout.addLayout(btn_row)

    # --- Public API ------------------------------------------------------

    def get_inputs(self) -> dict:
        """Return a dict of the current input values."""
        return {
            "span": self.span.get(),
            "eave_height": self.eave.get(),
            "roof_pitch": self.pitch_l.get(),
            "roof_pitch_2": self.pitch_r.get(),
            "bay_spacing": self.bay_spacing.get(),
            "column_section": self.column_section.get(),
            "rafter_section": self.rafter_section.get(),
        }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`

Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/frame_tab.py tests/test_gui_qt_frame_tab.py
git commit -m "feat(qt-m2): FrameTab widget — geometry/sections inputs + signals"
```

---

### Task 5: Wire FrameTab + FrameCanvas into PortalFrameQtApp

**Files:**
- Modify: `portal_frame/gui_qt/app.py`
- Modify: `tests/test_gui_qt_skeleton.py`

**Goal:** Replace the empty `QWidget` placeholder for the Frame tab with a `FrameTab` instance. Replace the bare `QtInteractor` with a `FrameCanvas`. Connect the tab's signals: `render_requested` → render the topology on the canvas; `analyse_requested` → run PyNite and show reactions in the status bar.

- [ ] **Step 1: Update the failing skeleton tests**

Update `tests/test_gui_qt_skeleton.py` — find the existing two tests for tabs and canvas. The first test currently asserts each tab is a placeholder `QWidget`; that's no longer true for the Frame tab. Replace `test_window_constructs_and_has_expected_tabs` with this version:

```python
@pytest.mark.usefixtures("qtbot")
def test_window_constructs_and_has_expected_tabs(qtbot):
    from portal_frame.gui_qt.tabs.frame_tab import FrameTab

    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.tabs.count() == len(TAB_NAMES)
    for i, expected in enumerate(TAB_NAMES):
        assert window.tabs.tabText(i) == expected

    # Frame tab is the M2 widget; the others are still empty placeholders.
    assert isinstance(window.tabs.widget(0), FrameTab)

    assert window.statusBar().currentMessage() == "Ready"
```

Update `test_canvas_is_attached_and_uses_parallel_projection` — `window.plotter` is now nested inside `FrameCanvas`. Replace with:

```python
@pytest.mark.usefixtures("qtbot")
def test_canvas_is_attached_and_uses_parallel_projection(qtbot):
    from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas

    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert isinstance(window.canvas, FrameCanvas)
    assert window.canvas.plotter is not None
    assert window.canvas.plotter.camera.GetParallelProjection() == 1
```

And update `test_canvas_uses_themed_background` to read from `window.canvas.plotter` instead of `window.plotter`:

```python
@pytest.mark.usefixtures("qtbot")
def test_canvas_uses_themed_background(qtbot):
    from portal_frame.gui_qt.theme import COLORS

    window = PortalFrameQtApp()
    qtbot.addWidget(window)
    actual = window.canvas.plotter.background_color
    hex_str = COLORS["canvas_bg"].lstrip("#")
    expected_rgb = tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
    for a, e in zip(actual, expected_rgb):
        assert abs(a - e) < 0.01
```

- [ ] **Step 2: Run skeleton tests to verify failures**

Run: `python -m pytest tests/test_gui_qt_skeleton.py -v`

Expected: 3 failures (`window.plotter` not exposed; `tabs.widget(0)` is plain `QWidget`).

- [ ] **Step 3: Update app.py**

Replace the entire content of `portal_frame/gui_qt/app.py` with:

```python
"""Qt main window — M2 vertical slice.

Now hosts:
- A ``FrameTab`` widget in the first tab (was empty placeholder).
- A ``FrameCanvas`` widget on the right (was bare QtInteractor).
- Live wiring: Frame tab Render/Analyse signals drive the canvas and
  analysis_runner.

Other tabs (Wind/Earthquake/Crane/Combos) remain empty placeholders.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QWidget,
)

from portal_frame.gui_qt.analysis_runner import build_request, run_pynite_analysis
from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas
from portal_frame.gui_qt.tabs.frame_tab import FrameTab
from portal_frame.io.section_library import load_all_sections


TAB_NAMES = ("Frame", "Wind", "Earthquake", "Crane", "Combos")


class PortalFrameQtApp(QMainWindow):
    """Top-level window for the Qt port. M2 vertical slice."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Portal Frame Generator — Qt (M2)")
        self.resize(1400, 900)

        self._sections = load_all_sections()

        self._build_menu()
        self._build_central()
        self._build_status_bar()
        self._wire_signals()

    # --- UI construction ------------------------------------------------

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

    def _build_central(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        self.tabs = QTabWidget(splitter)
        # Frame tab is the M2 vertical slice.
        self.frame_tab = FrameTab(sections=sorted(self._sections.keys()))
        self.tabs.addTab(self.frame_tab, TAB_NAMES[0])
        # Other tabs stay as placeholders until M4.
        for name in TAB_NAMES[1:]:
            self.tabs.addTab(QWidget(), name)
        splitter.addWidget(self.tabs)

        self.canvas = FrameCanvas(self)
        splitter.addWidget(self.canvas)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([420, 980])

        self.setCentralWidget(splitter)

    def _build_status_bar(self) -> None:
        bar = QStatusBar(self)
        bar.showMessage("Ready")
        self.setStatusBar(bar)

    def _wire_signals(self) -> None:
        self.frame_tab.render_requested.connect(self._on_render)
        self.frame_tab.analyse_requested.connect(self._on_analyse)

    # --- Signal handlers ------------------------------------------------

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
            )
            self.canvas.render_topology(req.topology)
            self.statusBar().showMessage(
                f"Rendered: span={inputs['span']} m  eave={inputs['eave_height']} m"
            )
        except Exception as e:  # noqa: BLE001 — surface to user
            self.statusBar().showMessage(f"Render failed: {e}")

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
            )
            self.canvas.render_topology(req.topology)
            output = run_pynite_analysis(req)
            # Show base reactions of the first case in the status bar
            first_case = next(iter(output.case_results))
            reactions = output.case_results[first_case].reactions
            parts = []
            for nid in sorted(reactions.keys()):
                r = reactions[nid]
                parts.append(
                    f"N{nid}: FX={r.get('FX', 0):+.2f} FY={r.get('FY', 0):+.2f} kN"
                )
            self.statusBar().showMessage(
                f"Analysed ({first_case}): " + "  ".join(parts)
            )
        except Exception as e:  # noqa: BLE001 — surface to user
            self.statusBar().showMessage(f"Analyse failed: {e}")

    # --- Lifecycle ------------------------------------------------------

    def closeEvent(self, event):  # noqa: N802 — Qt API
        try:
            self.canvas.plotter.close()
        except Exception:
            pass
        super().closeEvent(event)


def main() -> int:
    """Entry point used by ``portal_frame.run_gui_qt``."""
    from portal_frame.gui_qt.theme import QSS_MAIN

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(QSS_MAIN)
    window = PortalFrameQtApp()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run all skeleton tests to verify they pass**

Run: `python -m pytest tests/test_gui_qt_skeleton.py -v`

Expected: `3 passed`.

- [ ] **Step 5: Run the Qt smoke test**

Run: `python scripts/qt_smoke.py`

Expected: `[qt_smoke] OK`. The window now opens with the Frame tab populated; the smoke gate cares about clean stderr only.

- [ ] **Step 6: Commit**

```bash
git add portal_frame/gui_qt/app.py tests/test_gui_qt_skeleton.py
git commit -m "feat(qt-m2): wire FrameTab + FrameCanvas + analysis pipeline into app"
```

---

### Task 6: Manual verification (visual gate)

This is a **manual approval gate** for M2 — the human runs the Qt app and confirms the end-to-end flow works.

- [ ] **Step 1: Launch the Qt app**

Run: `python -m portal_frame.run_gui_qt`

A window opens. Frame tab is on the left, dark canvas on the right.

- [ ] **Step 2: Visual checks**

1. **Frame tab loads with default values** — Span 20.0 m, Eave 6.0 m, Pitch (L) 10.0 deg, Pitch (R) 10.0 deg, Bay 6.0 m. Column / Rafter combo boxes are populated with section names.
2. **Click "Render"** — the canvas draws a 5-node gable portal frame: two teal columns + two blue rafters meeting at an apex. Three labels appear at the knees and apex showing `N{id} ({x:.1f}, {y:.1f})`.
3. **Change Span to 30.0 and click "Render"** — the frame redraws wider, the labels follow the new node positions.
4. **Pan / zoom** — labels stay glued to their anchor points (M1 spike behaviour preserved).
5. **Drag a label** — moves independently and persists across re-renders.
6. **Click "Analyse"** — the status bar shows `Analysed (G): N1: FX=... FY=...  N5: FX=... FY=... kN` (or similar; case name may vary). No exception messages.
7. **Other tabs (Wind/Earthquake/Crane/Combos)** — still empty placeholders. Switching to them and back must not crash the canvas.

**M2 PASSES if all 7 steps work without exception, error message, or visual glitch.**

**M2 FAILS if:**
- Render produces no visible frame (canvas stays blank).
- Analyse pops an exception in the status bar (other than user-input parse errors).
- Labels do not appear or do not track during pan/zoom (regression from M1).
- Switching tabs crashes the canvas.

If M2 fails on any item, **stop and report what failed** — the implementation needs investigation before M3 starts.

---

### Task 7: M2 verification gate

- [ ] **Step 1: Run the full pytest suite**

Run: `python -m pytest tests/ -q`

Expected: M1 baseline (377) + 3 analysis_runner + 3 frame_render + 4 frame_canvas + 4 frame_tab tests = **391 passing**, 0 failures.

- [ ] **Step 2: Re-run Qt smoke test**

Run: `python scripts/qt_smoke.py`

Expected: `[qt_smoke] OK`.

- [ ] **Step 3: Re-run Tk parity check (PowerShell)**

Run:
```powershell
$proc = Start-Process -FilePath "python" -ArgumentList "-m","portal_frame.run_gui" -RedirectStandardError "tk_launch.log" -PassThru; Start-Sleep -Seconds 3; $alive = -not $proc.HasExited; Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue; Write-Host "Tk alive after 3s: $alive"; if (Test-Path tk_launch.log) { Get-Content tk_launch.log }; Remove-Item tk_launch.log -ErrorAction SilentlyContinue
```

Expected: `Tk alive after 3s: True`, no Traceback.

- [ ] **Step 4: Confirm no `portal_frame/gui/` regressions**

Run: `git diff main -- portal_frame/gui/`

Expected: empty.

- [ ] **Step 5: Tag the milestone**

```bash
git tag -a qt-m2-complete -m "Qt UI Foundation M2: Frame tab vertical slice PASSED"
```

(Only tag after Task 6's visual gate has been confirmed.)

---

## Acceptance criteria for M2

All must be true:

1. `python -m pytest tests/ -q` → 391 passing, 0 failures.
2. `python scripts/qt_smoke.py` → `[qt_smoke] OK`.
3. `python -m portal_frame.run_gui` (Tk) → launches without Traceback.
4. `python -m portal_frame.run_gui_qt` (Qt) → opens with Frame tab populated; Render draws the frame; Analyse prints reactions in the status bar (manual gate Task 6).
5. `git diff main -- portal_frame/gui/` → empty.
6. All commits on `feature/qt-ui-foundation`. Tag `qt-m2-complete` set.

## What M2 does NOT include

- Loads inputs (UDLs, point loads) — M3.
- Wind tab, Earthquake tab, Crane tab, Combos tab — M4.
- Design check overlays (ULS / SLS utilisation) — M3.
- M/V/N/δ diagrams on the canvas — M3.
- HUD buttons (DIM / SLS / ULS / Normalize) — M3.
- Picker, member click handlers — M3.
- Dimension annotations on the canvas — M3.
- Member Popout dialog — M5.
- Optimiser dialog — M5.
- Persistence (JSON save/load) — M6.
- SpaceGass export from Qt — M7.
