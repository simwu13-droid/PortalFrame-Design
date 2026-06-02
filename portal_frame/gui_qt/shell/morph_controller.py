"""Gable ↔ mono roof morph animation helpers.

Free functions that operate on the app object so they can live outside
app.py without requiring a separate controller class. Import with an alias:

    from portal_frame.gui_qt.shell import morph_controller as _morph
    def _on_roof_type_morph(self, t): _morph.on_roof_type_morph(self, t)
"""
from __future__ import annotations

import math

from portal_frame.models.geometry import FrameTopology, Member, Node


def _build_topology_for(frame_tab, roof_type: str) -> FrameTopology:
    """Build a 5-node FrameTopology for the given roof_type using current inputs.

    For "mono", a synthetic 5-node topology is returned where node 3 (the
    apex) is placed at the same position as node 4 (right eave top), i.e.
    (span, ridge_height). This makes the gable→mono morph a clean n-to-n
    node interpolation: as t→1.0 the apex slides right and down to meet the
    right column top.
    """
    inputs = frame_tab.get_inputs()
    span = float(inputs.get("span", 20.0))
    eave = float(inputs.get("eave_height", 6.0))
    pitch_deg = float(inputs.get("roof_pitch", 10.0))
    pitch2_deg = inputs.get("roof_pitch_2")
    col_sec = inputs.get("column_section", "")
    raf_sec = inputs.get("rafter_section", "")

    if roof_type == "gable":
        p1 = math.radians(pitch_deg)
        p2 = math.radians(float(pitch2_deg) if pitch2_deg is not None else pitch_deg)
        t1, t2 = math.tan(p1), math.tan(p2)
        apex_x = span * t2 / (t1 + t2) if (t1 + t2) > 1e-9 else span / 2.0
        ridge = eave + apex_x * t1
        nodes = {
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, eave),
            3: Node(3, apex_x, ridge),
            4: Node(4, span, eave),
            5: Node(5, span, 0.0),
        }
    else:  # mono — degenerate 5-node: apex = right-eave-top so morph is clean
        p1 = math.radians(pitch_deg)
        ridge = eave + span * math.tan(p1)
        nodes = {
            1: Node(1, 0.0, 0.0),
            2: Node(2, 0.0, eave),
            3: Node(3, span, ridge),   # apex coincides with right column top
            4: Node(4, span, ridge),   # right eave top (same as apex)
            5: Node(5, span, 0.0),
        }

    members = {
        1: Member(1, 1, 2, 1, role="column"),
        2: Member(2, 2, 3, 2, role="rafter"),
        3: Member(3, 3, 4, 2, role="rafter"),
        4: Member(4, 4, 5, 1, role="column"),
    }
    topo = FrameTopology(nodes=nodes, members=members)
    topo.section_assignments = {1: col_sec, 2: raf_sec}
    return topo


def _interp_topology(
    g_gable: FrameTopology, g_mono: FrameTopology, t: float
) -> FrameTopology:
    """Return a FrameTopology whose node positions are linearly blended.

    Both topologies must have the same node IDs (5-node canonical form).
    t=0.0 → gable geometry, t=1.0 → mono geometry.
    """
    def lerp(a: float, b: float) -> float:
        return a + (b - a) * t

    blended_nodes = {}
    for nid, gn in g_gable.nodes.items():
        mn = g_mono.nodes[nid]
        blended_nodes[nid] = Node(nid, lerp(gn.x, mn.x), lerp(gn.y, mn.y), lerp(gn.z, mn.z))

    topo = FrameTopology(nodes=blended_nodes, members=dict(g_gable.members))
    topo.section_assignments = dict(g_gable.section_assignments)
    return topo


def on_roof_type_morph(app, new_type: str) -> None:
    """Handle roof type toggle by starting the morph animation.

    Clears overlays and badges immediately, then delegates geometry
    interpolation to the canvas morph engine. _on_render is deferred
    until morph_finished fires.
    """
    app.canvas.set_util_mode("off")
    app.member_badges.clear()
    app._clear_stale_results()

    try:
        app.canvas._morph_geom = {
            "gable":     _build_topology_for(app.frame_tab, "gable"),
            "mono":      _build_topology_for(app.frame_tab, "mono"),
            "interp_fn": _interp_topology,
        }
    except Exception:
        app._on_render()
        return

    app._morph_pending = True
    app.canvas.start_morph(to_mono=(new_type == "mono"))


def on_morph_finished(app) -> None:
    """Called when the morph animation completes.

    Fires _on_render to rebuild the real topology (with crane brackets,
    canopies, stiffener splits etc.) and re-populate overlays.
    Guard ensures this only acts when we triggered the morph.
    """
    if not app._morph_pending:
        return
    app._morph_pending = False
    app.canvas._morph_geom = None
    app._on_render()
