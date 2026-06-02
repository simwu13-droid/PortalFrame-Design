"""Integration tests: load arrows on FrameCanvas via canvas set_load_arrows_visible slot (M6.2d)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas
from portal_frame.gui_qt.canvas.load_arrows import ARROW_ACTOR_PREFIX
from portal_frame.models.geometry import PortalFrameGeometry


def _ref_topology():
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        roof_pitch_2=10.0, bay_spacing=6.0, roof_type="gable",
    )
    return geom.to_topology_with_sections("S1", "S1")


def _count_arrow_actors(canvas: FrameCanvas) -> int:
    return sum(
        1 for name in canvas.plotter.renderer.actors
        if name.startswith(ARROW_ACTOR_PREFIX)
    )


@pytest.mark.usefixtures("qtbot")
def test_arrows_render_on_case_g_when_toggle_on(qtbot):
    canvas = FrameCanvas(None)
    qtbot.addWidget(canvas)
    canvas.set_geometry_inputs({
        "dead_load_roof": 0.20, "dead_load_wall": 0.10,
        "live_load_roof": 0.25, "bay_spacing": 6.0,
    })
    canvas.render_topology(_ref_topology())
    canvas.set_load_arrows_visible(True)
    canvas.set_active_case("G")
    assert _count_arrow_actors(canvas) > 0


@pytest.mark.usefixtures("qtbot")
def test_arrows_hidden_when_toggle_off(qtbot):
    canvas = FrameCanvas(None)
    qtbot.addWidget(canvas)
    canvas.set_geometry_inputs({
        "dead_load_roof": 0.20, "dead_load_wall": 0.10,
        "live_load_roof": 0.25, "bay_spacing": 6.0,
    })
    canvas.render_topology(_ref_topology())
    canvas.set_load_arrows_visible(False)
    canvas.set_active_case("G")
    assert _count_arrow_actors(canvas) == 0


@pytest.mark.usefixtures("qtbot")
def test_arrows_swap_on_case_change(qtbot):
    canvas = FrameCanvas(None)
    qtbot.addWidget(canvas)
    canvas.set_geometry_inputs({
        "dead_load_roof": 0.20, "dead_load_wall": 0.0,
        "live_load_roof": 0.25, "bay_spacing": 6.0,
    })
    canvas.render_topology(_ref_topology())
    canvas.set_load_arrows_visible(True)
    canvas.set_active_case("G")
    qtbot.wait(50)
    g_count = _count_arrow_actors(canvas)
    canvas.set_active_case("Q")
    qtbot.wait(50)
    q_count = _count_arrow_actors(canvas)
    assert g_count > 0 and q_count > 0
    # After switching to Q, all dead_ actors should be gone.
    dead_actors = [n for n in canvas.plotter.renderer.actors
                   if n.startswith(f"{ARROW_ACTOR_PREFIX}dead_")]
    assert len(dead_actors) == 0
