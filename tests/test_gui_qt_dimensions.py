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
