"""Tests for gui_qt.canvas.frame_render."""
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
    n1 = sum(1 for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX))
    render_frame(plotter, topo1)
    n2 = sum(1 for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX))
    assert n1 == n2, f"actor count drifted after re-render: {n1} -> {n2}"


@pytest.mark.usefixtures("qtbot")
def test_render_frame_handles_mono_topology(qtbot):
    host, plotter = _make_host(qtbot)
    geom = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0,
                               bay_spacing=6.0, roof_type="mono")
    topo = geom.to_topology_with_sections("colA", "rafA")
    render_frame(plotter, topo)
    names = [k for k in plotter.renderer.actors if k.startswith(FRAME_ACTOR_PREFIX)]
    assert len(names) == 3
