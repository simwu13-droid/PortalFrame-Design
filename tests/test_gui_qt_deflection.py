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
