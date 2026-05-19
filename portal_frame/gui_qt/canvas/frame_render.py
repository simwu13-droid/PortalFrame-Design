"""Render a FrameTopology onto a pyvistaqt QtInteractor as line actors.

Each Member becomes one pv.Line actor named
``f"{FRAME_ACTOR_PREFIX}{member_id}"`` so subsequent code (picker, overlays)
can look up actors by member id.

Actor management strategy: ``add_mesh(name=...)`` replaces in place, so we
only remove actors whose member IDs are no longer present in the new topology.
This avoids the visible "blank frame" gap that occurs when you remove-then-add
(each ``remove_actor`` without ``render=False`` would trigger an intermediate
VTK render, producing progressive "frame disappearing" frames).
"""
from __future__ import annotations

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


FRAME_ACTOR_PREFIX = "member_"
NODE_ACTOR = "frame_all_nodes"
SUPPORT_ACTOR_PREFIX = "support_"


def render_frame(
    plotter: QtInteractor,
    topology: FrameTopology,
    *,
    column_color: str | None = None,
    rafter_color: str | None = None,
    line_width: float = 3.0,
) -> None:
    """Draw every member of topology as a coloured line on plotter.

    Actor management strategy: ``add_mesh(name=...)`` replaces in place,
    so we only remove actors whose member IDs are no longer present in
    the new topology. This avoids the visible "blank frame" gap that
    occurs when you remove-then-add (each ``remove_actor`` would otherwise
    trigger an intermediate render).
    """
    col_color = column_color or COLORS["frame_col"]
    raf_color = rafter_color or COLORS["frame_raf"]

    # IDs we'll have after this call.
    new_names = {
        f"{FRAME_ACTOR_PREFIX}{m.id}" for m in topology.members.values()
    }

    # Remove only stale member actors (not present in new topology).
    # render=False prevents intermediate renders during cleanup.
    existing = [
        name for name in list(plotter.renderer.actors.keys())
        if name.startswith(FRAME_ACTOR_PREFIX) and name not in new_names
    ]
    for name in existing:
        plotter.remove_actor(name, render=False)

    # Add (or replace) one actor per member, all silent.
    for member in topology.members.values():
        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        line = pv.Line((a.x, a.y, a.z), (b.x, b.y, b.z))

        if member.role == "column":
            color = col_color
        elif member.role == "rafter":
            color = raf_color
        elif abs(a.x - b.x) < 1e-6:
            color = col_color
        else:
            color = raf_color

        actor_name = f"{FRAME_ACTOR_PREFIX}{member.id}"
        plotter.add_mesh(
            line,
            color=color,
            line_width=line_width,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

    _draw_node_markers(plotter, topology)
    _draw_support_icons(plotter, topology)

    # Single visible render at the very end.
    plotter.render()


def _draw_node_markers(plotter: QtInteractor, topology: FrameTopology) -> None:
    """Draw a solid sphere at every node using glyphs (single actor, replaced in-place)."""
    points = np.array(
        [[n.x, n.y, n.z] for n in topology.nodes.values()],
        dtype=float,
    )
    cloud = pv.PolyData(points)
    sphere_template = pv.Sphere(radius=0.15)
    glyphs = cloud.glyph(geom=sphere_template, scale=False, orient=False)
    plotter.add_mesh(
        glyphs,
        color=COLORS["frame_node"],
        name=NODE_ACTOR,
        reset_camera=False,
        render=False,
    )


def _draw_support_icons(plotter: QtInteractor, topology: FrameTopology) -> None:
    """Draw a pin-support triangle below each base node."""
    base_nodes = topology.get_base_nodes()

    # Size relative to a typical frame — 0.3 m wide, 0.25 m tall.
    half_w = 0.30
    h = 0.25

    new_support_names = {f"{SUPPORT_ACTOR_PREFIX}{n.id}" for n in base_nodes}
    existing = [
        name for name in list(plotter.renderer.actors.keys())
        if name.startswith(SUPPORT_ACTOR_PREFIX) and name not in new_support_names
    ]
    for name in existing:
        plotter.remove_actor(name, render=False)

    for node in base_nodes:
        x, y, z = node.x, node.y, node.z
        # Triangle tip at node, base extending downward.
        pts = np.array([
            [x,          y,       z],
            [x - half_w, y - h,   z],
            [x + half_w, y - h,   z],
        ], dtype=float)
        # Ground line below the triangle.
        ground_pts = np.array([
            [x - half_w * 1.5, y - h,   z],
            [x + half_w * 1.5, y - h,   z],
        ], dtype=float)

        # Filled triangle.
        faces = np.array([3, 0, 1, 2], dtype=int)
        tri = pv.PolyData(pts, faces)
        plotter.add_mesh(
            tri,
            color=COLORS["frame_support"],
            style="surface",
            show_edges=False,
            name=f"{SUPPORT_ACTOR_PREFIX}{node.id}",
            reset_camera=False,
            render=False,
        )

        # Ground line as a separate actor.
        ground_line = pv.Line(
            (ground_pts[0, 0], ground_pts[0, 1], ground_pts[0, 2]),
            (ground_pts[1, 0], ground_pts[1, 1], ground_pts[1, 2]),
        )
        plotter.add_mesh(
            ground_line,
            color=COLORS["frame_support"],
            line_width=2.0,
            name=f"{SUPPORT_ACTOR_PREFIX}{node.id}_ground",
            reset_camera=False,
            render=False,
        )
