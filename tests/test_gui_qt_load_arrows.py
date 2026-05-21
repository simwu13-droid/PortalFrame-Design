"""Tests for gui_qt.canvas.load_arrows — gravity arrows (M6.2a)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.canvas.load_arrows import (
    build_gravity_arrows_grouped,
    build_wind_arrows_grouped,
    ArrowSpec,
)
from portal_frame.models.geometry import PortalFrameGeometry


def build_gravity_arrows(**kwargs):
    """Flat gravity arrow list. The canvas consumes build_gravity_arrows_grouped;
    these tests only assert on the flattened arrows, so unwrap the [0] element."""
    return build_gravity_arrows_grouped(**kwargs)[0]


def build_wind_arrows(**kwargs):
    """Flat wind arrow list — see build_gravity_arrows above."""
    return build_wind_arrows_grouped(**kwargs)[0]


def _ref_topology():
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        roof_pitch_2=10.0, bay_spacing=6.0, roof_type="gable",
    )
    return geom.to_topology_with_sections("S1", "S1")


def test_gravity_arrows_for_dead_load_point_down():
    topo = _ref_topology()
    arrows = build_gravity_arrows(
        topology=topo,
        dead_load_roof=0.20,
        dead_load_wall=0.10,
        live_load_roof=0.0,
        bay_spacing=6.0,
        case_name="G",
    )
    assert len(arrows) > 0
    roof_arrows = [a for a in arrows if a.category == "dead"]
    # Canvas convention: positive load = tip down = negative Y vector
    assert all(a.vector[1] < 0 for a in roof_arrows)


def test_gravity_arrows_uplift_points_up():
    topo = _ref_topology()
    arrows = build_gravity_arrows(
        topology=topo,
        dead_load_roof=-0.50,  # uplift
        dead_load_wall=0.0,
        live_load_roof=0.0,
        bay_spacing=6.0,
        case_name="G",
    )
    roof_arrows = [a for a in arrows if a.category == "dead"]
    assert all(a.vector[1] > 0 for a in roof_arrows)


def test_live_case_uses_live_load_only():
    topo = _ref_topology()
    arrows = build_gravity_arrows(
        topology=topo,
        dead_load_roof=0.20,
        dead_load_wall=0.10,
        live_load_roof=0.25,
        bay_spacing=6.0,
        case_name="Q",
    )
    cats = {a.category for a in arrows}
    assert cats == {"live"}


def test_dead_case_omits_live_arrows():
    topo = _ref_topology()
    arrows = build_gravity_arrows(
        topology=topo,
        dead_load_roof=0.20,
        dead_load_wall=0.10,
        live_load_roof=0.25,
        bay_spacing=6.0,
        case_name="G",
    )
    cats = {a.category for a in arrows}
    assert "live" not in cats
    assert "dead" in cats


def test_arrows_have_position_on_a_rafter_member():
    """Each arrow must lie on one of the rafter line segments (within 1 cm)."""
    topo = _ref_topology()
    arrows = build_gravity_arrows(
        topology=topo,
        dead_load_roof=0.20,
        dead_load_wall=0.0,
        live_load_roof=0.0,
        bay_spacing=6.0,
        case_name="G",
    )

    def _dist_to_segment(px, py, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-12:
            return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        cx, cy = ax + t * dx, ay + t * dy
        return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5

    rafter_segments = []
    for m in topo.members.values():
        if not getattr(m, "role", "").startswith("rafter"):
            continue
        a = topo.nodes[m.node_start]
        b = topo.nodes[m.node_end]
        rafter_segments.append((a.x, a.y, b.x, b.y))

    for arrow in arrows:
        px, py, _ = arrow.position
        min_dist = min(_dist_to_segment(px, py, *seg) for seg in rafter_segments)
        assert min_dist < 0.01, f"arrow at {(px, py)} is {min_dist:.3f} m off any rafter"


def test_wind_arrows_for_uplift_zone():
    """Negative roof pressure (uplift) → arrows tip UP (positive Y)."""
    from portal_frame.models.loads import WindCase, RafterZoneLoad

    topo = _ref_topology()
    case = WindCase(
        name="W1",
        description="Crosswind LR, max uplift",
        left_rafter_zones=[
            RafterZoneLoad(start_pct=0, end_pct=100, pressure=-0.5),
        ],
        right_rafter_zones=[
            RafterZoneLoad(start_pct=0, end_pct=100, pressure=-0.3),
        ],
        left_wall=0.8,
        right_wall=-0.4,
        is_crosswind=True,
        direction="crosswind_LR",
    )
    arrows = build_wind_arrows(topology=topo, case=case, bay_spacing=6.0)
    rafter_arrows = [a for a in arrows if a.category == "wind" and "rafter" in a.label]
    assert all(a.vector[1] > 0 for a in rafter_arrows)  # uplift = tip UP
    assert len(rafter_arrows) > 0
    wall_arrows = [a for a in arrows if a.category == "wind" and "wall" in a.label]
    assert len(wall_arrows) > 0


def test_wind_arrows_use_uniform_pressure_when_no_zones():
    """When no rafter zones, falls back to left_rafter/right_rafter."""
    from portal_frame.models.loads import WindCase

    topo = _ref_topology()
    case = WindCase(
        name="W5", description="Transverse",
        left_rafter=-0.3, right_rafter=-0.3,
        is_crosswind=False, direction="transverse",
    )
    arrows = build_wind_arrows(topology=topo, case=case, bay_spacing=6.0)
    rafter_arrows = [a for a in arrows if "rafter" in a.label]
    assert len(rafter_arrows) > 0


def test_wind_arrows_empty_for_none():
    topo = _ref_topology()
    assert build_wind_arrows(topology=topo, case=None, bay_spacing=6.0) == []


def test_eq_arrows_horizontal_at_eave_nodes():
    from portal_frame.gui_qt.canvas.load_arrows import build_eq_arrows
    topo = _ref_topology()
    arrows = build_eq_arrows(topology=topo, eave_force_kn=15.0)
    assert len(arrows) >= 2
    for a in arrows:
        assert a.category == "earthquake"
        assert abs(a.vector[0]) > 0   # horizontal
        assert a.vector[1] == 0       # not vertical


def test_eq_arrows_empty_when_no_force():
    from portal_frame.gui_qt.canvas.load_arrows import build_eq_arrows
    topo = _ref_topology()
    assert build_eq_arrows(topology=topo, eave_force_kn=0.0) == []


def test_crane_arrows_at_bracket_nodes():
    """Bracket nodes detected geometrically at y=rail_height on a column."""
    from portal_frame.gui_qt.canvas.load_arrows import build_crane_arrows
    from portal_frame.models.crane import CraneInputs
    from portal_frame.models.geometry import PortalFrameGeometry
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        roof_pitch_2=10.0, bay_spacing=6.0, roof_type="gable",
        crane_rail_height=3.0,
    )
    topo = geom.to_topology_with_sections("S1", "S1")
    crane = CraneInputs(rail_height=3.0, dead_left=10.0, dead_right=8.0,
                        live_left=20.0, live_right=18.0)
    arrows = build_crane_arrows(topology=topo, crane=crane, case_name="Gc")
    assert len(arrows) == 2
    assert all(a.category == "crane" and a.vector[1] < 0 for a in arrows)
    xs = sorted(a.position[0] for a in arrows)
    assert xs[0] == pytest.approx(0.0)
    assert xs[1] == pytest.approx(12.0)


def test_crane_arrows_empty_when_no_brackets():
    from portal_frame.gui_qt.canvas.load_arrows import build_crane_arrows
    from portal_frame.models.crane import CraneInputs
    topo = _ref_topology()  # no crane_rail_height
    crane = CraneInputs(rail_height=3.0, dead_left=10.0, dead_right=8.0,
                        live_left=20.0, live_right=18.0)
    arrows = build_crane_arrows(topology=topo, crane=crane, case_name="Gc")
    assert arrows == []
