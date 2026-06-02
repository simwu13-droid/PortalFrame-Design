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
def test_deflection_curves_meet_at_shared_nodes(qtbot, host_and_output):
    """Apex and knee continuity: rotated world deltas must agree.

    Regression guard for the local→world rotation formula. If signs
    flip, the rafters/columns will pull apart at apex and knees.
    """
    host, plotter, topology, output = host_and_output
    case = next(iter(output.case_results.values()))

    def world_delta(member, stn):
        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        dx = b.x - a.x; dy = b.y - a.y
        L = (dx * dx + dy * dy) ** 0.5
        mdx = dx / L; mdy = dy / L
        dwx = mdx * stn.dx_local + mdy * stn.dy_local
        dwy = mdy * stn.dx_local - mdx * stn.dy_local
        return dwx, dwy

    # Build per-node: list of (member, station-at-that-node) world deltas.
    by_node: dict[int, list[tuple[float, float]]] = {}
    for mid, member in topology.members.items():
        r = case.members.get(mid)
        if r is None or len(r.stations) < 2:
            continue
        by_node.setdefault(member.node_start, []).append(
            world_delta(member, r.stations[0])
        )
        by_node.setdefault(member.node_end, []).append(
            world_delta(member, r.stations[-1])
        )

    for nid, deltas in by_node.items():
        if len(deltas) < 2:
            continue
        ref = deltas[0]
        for d in deltas[1:]:
            assert abs(d[0] - ref[0]) < 1e-6, f"node {nid} dwx mismatch"
            assert abs(d[1] - ref[1]) < 1e-6, f"node {nid} dwy mismatch"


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
