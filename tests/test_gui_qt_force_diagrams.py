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
