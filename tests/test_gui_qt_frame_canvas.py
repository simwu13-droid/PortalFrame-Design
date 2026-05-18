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
    for lbl in c._node_labels:
        assert not lbl._observer_attached


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_re_render_replaces_old_topology(qtbot):
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.show()
    qtbot.waitExposed(c)
    geom1 = PortalFrameGeometry(span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0)
    geom2 = PortalFrameGeometry(span=30.0, eave_height=7.0, roof_pitch=15.0, bay_spacing=6.0)
    t1 = geom1.to_topology_with_sections("colA", "rafA")
    t2 = geom2.to_topology_with_sections("colA", "rafA")
    c.render_topology(t1)
    n1 = sum(1 for k in c.plotter.renderer.actors if k.startswith("member_"))
    c.render_topology(t2)
    n2 = sum(1 for k in c.plotter.renderer.actors if k.startswith("member_"))
    assert n1 == n2  # same member count, not accumulated


@pytest.mark.usefixtures("qtbot")
def test_frame_canvas_has_hud(qtbot):
    from portal_frame.gui_qt.canvas.hud import Hud
    c = FrameCanvas()
    qtbot.addWidget(c)
    c.resize(1000, 700)
    c.show()
    qtbot.waitExposed(c)
    assert isinstance(c.hud, Hud)
    # HUD right edge is in the right half of the canvas
    assert c.hud.x() + c.hud.width() > c.width() // 2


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
