"""Tests for gui_qt.canvas.load_arrows — gravity arrows (M6.2a)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.canvas.load_arrows import (
    build_gravity_arrows,
    ArrowSpec,
)
from portal_frame.models.geometry import PortalFrameGeometry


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
