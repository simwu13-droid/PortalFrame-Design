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

from portal_frame.gui_qt.section_colors import (
    color_for_section as _color_for_section,
    set_active_sections as _set_active_sections,
)


def _member_color(section_name: str) -> str:
    """Resolve a member's line colour from its section name alone.

    Colour is driven entirely by section identity — same section ⇒ same
    colour, different section ⇒ different colour — applied uniformly to
    columns, rafters, canopy, varying-section sub-members, and any future
    element type. Members with no resolvable section fall back to a neutral
    grey. The actual hue comes from the model-scoped, collision-free map
    published by ``set_active_sections`` (see ``render_frame``).
    """
    # Placeholder names from the bare to_topology() path ("<column>"/"<rafter>")
    # carry no real section identity — treat them as unset.
    if not section_name or section_name.startswith("<"):
        return COLORS["frame_col"]
    return _color_for_section(section_name)


def render_frame(
    plotter: QtInteractor,
    topology: FrameTopology,
    *,
    column_color: str | None = None,
    rafter_color: str | None = None,
    line_width: float = 3.0,
    supports=None,  # SupportCondition | None — Fix 9
) -> None:
    """Draw every member of topology as a coloured line on plotter.

    Actor management strategy: ``add_mesh(name=...)`` replaces in place,
    so we only remove actors whose member IDs are no longer present in
    the new topology. This avoids the visible "blank frame" gap that
    occurs when you remove-then-add (each ``remove_actor`` would otherwise
    trigger an intermediate render).
    """
    # Section assignments drive every member's colour (column_color /
    # rafter_color are retained in the signature for backward compatibility
    # but no longer affect section-coloured members).
    sec_assignments = topology.section_assignments or {}   # dict[int, str]

    # Publish this model's distinct sections so the colour map is collision-free
    # across the whole frame and every consumer (canvas, editor, chips) agrees.
    _set_active_sections(sec_assignments.values())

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

        section_name = sec_assignments.get(member.section_id, "")
        color = _member_color(section_name)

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
    _draw_support_icons(plotter, topology, supports=supports)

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
        lighting=False,  # Fix 10: flat rendering, no shading
    )


def _draw_support_icons(
    plotter: QtInteractor,
    topology: FrameTopology,
    *,
    supports=None,  # SupportCondition | None — Fix 9
) -> None:
    """Draw structural support symbols below each base node.

    Fix 9: distinct icons per support type:
    - Pinned: filled triangle + ground line
    - Fixed: filled rectangle + ground line
    - Partial: filled triangle + zigzag spring + ground line
    """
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

    # Determine x range for left/right distinction.
    if base_nodes:
        xs = [n.x for n in base_nodes]
        x_min = min(xs)
        x_max = max(xs)
    else:
        x_min = x_max = 0.0

    for node in base_nodes:
        x, y, z = node.x, node.y, node.z

        # Determine support type for this specific node.
        support_type = "pinned"  # default
        if supports is not None:
            # Left node = smaller x, right node = larger x.
            if len(base_nodes) == 1:
                # Single node — use left_base.
                support_type = getattr(supports, "left_base", "pinned")
            else:
                is_left = abs(x - x_min) <= abs(x - x_max)
                if is_left:
                    support_type = getattr(supports, "left_base", "pinned")
                else:
                    support_type = getattr(supports, "right_base", "pinned")

        actor_prefix = f"{SUPPORT_ACTOR_PREFIX}{node.id}"

        if support_type == "fixed":
            # Filled solid rectangle (no rotation, no translation).
            pts = np.array([
                [x - half_w, y - h,   z],
                [x + half_w, y - h,   z],
                [x + half_w, y,       z],
                [x - half_w, y,       z],
            ], dtype=float)
            faces = np.array([4, 0, 1, 2, 3], dtype=int)
            rect = pv.PolyData(pts, faces)
            plotter.add_mesh(
                rect,
                color=COLORS["frame_support"],
                style="surface",
                show_edges=False,
                name=f"{actor_prefix}",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
        elif support_type == "partial":
            # Triangle (same as pinned) + zigzag spring below it.
            tri_pts = np.array([
                [x,          y,       z],
                [x - half_w, y - h,   z],
                [x + half_w, y - h,   z],
            ], dtype=float)
            faces = np.array([3, 0, 1, 2], dtype=int)
            tri = pv.PolyData(tri_pts, faces)
            plotter.add_mesh(
                tri,
                color=COLORS["frame_support"],
                style="surface",
                show_edges=False,
                name=f"{actor_prefix}",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
            # Zigzag spring below the triangle.
            spring_pts = np.array([
                [x,          y - h,        z],
                [x - half_w, y - h * 1.4,  z],
                [x + half_w, y - h * 1.8,  z],
                [x - half_w, y - h * 2.2,  z],
                [x + half_w, y - h * 2.6,  z],
                [x,          y - h * 3.0,  z],
            ], dtype=float)
            n_spring = len(spring_pts)
            spring_poly = pv.PolyData()
            spring_poly.points = spring_pts
            spring_poly.lines = [n_spring] + list(range(n_spring))
            plotter.add_mesh(
                spring_poly,
                color=COLORS["frame_support"],
                line_width=2.0,
                name=f"{actor_prefix}_spring",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
            # Ground line at the bottom of the spring.
            ground_y = y - h * 3.0
            ground_pts_spring = np.array([
                [x - half_w * 1.5, ground_y, z],
                [x + half_w * 1.5, ground_y, z],
            ], dtype=float)
            ground_line = pv.Line(
                tuple(ground_pts_spring[0]),
                tuple(ground_pts_spring[1]),
            )
            plotter.add_mesh(
                ground_line,
                color=COLORS["frame_support"],
                line_width=2.0,
                name=f"{actor_prefix}_ground",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
        else:
            # Pinned: filled triangle + ground line (original code).
            pts = np.array([
                [x,          y,       z],
                [x - half_w, y - h,   z],
                [x + half_w, y - h,   z],
            ], dtype=float)
            ground_pts = np.array([
                [x - half_w * 1.5, y - h,   z],
                [x + half_w * 1.5, y - h,   z],
            ], dtype=float)
            faces = np.array([3, 0, 1, 2], dtype=int)
            tri = pv.PolyData(pts, faces)
            plotter.add_mesh(
                tri,
                color=COLORS["frame_support"],
                style="surface",
                show_edges=False,
                name=f"{actor_prefix}",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
            ground_line = pv.Line(
                (ground_pts[0, 0], ground_pts[0, 1], ground_pts[0, 2]),
                (ground_pts[1, 0], ground_pts[1, 1], ground_pts[1, 2]),
            )
            plotter.add_mesh(
                ground_line,
                color=COLORS["frame_support"],
                line_width=2.0,
                name=f"{actor_prefix}_ground",
                reset_camera=False,
                render=False,
                lighting=False,  # Fix 10
            )
