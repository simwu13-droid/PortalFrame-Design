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
CANOPY_COLOR = "#7bcfee"   # matches Tk ROLE_COLORS["canopy"]

# Section colour palette — matches gui_qt/widgets/stiffener_editor.py exactly
# so the segment bar in the editor and the canvas members tell the same story.
_SECTION_COLORS = {
    "S2":       "#e5c07b",   # amber
    "S1":       "#98c379",   # green
    "base":     "#7eb6ff",   # blue — section matches the member's base
    "fallback": "#888888",   # grey — any other section name
}


def _color_for_section(name: str, base_name: str) -> str:
    """Map a section name to a colour using the same rule as the editor bar."""
    if name.endswith("S2"):
        return _SECTION_COLORS["S2"]
    if name.endswith("S1"):
        return _SECTION_COLORS["S1"]
    if name == base_name:
        return _SECTION_COLORS["base"]
    return _SECTION_COLORS["fallback"]


def _member_color(
    member,
    ax: float,
    bx: float,
    col_color: str,
    raf_color: str,
    *,
    section_name: str = "",
    base_col: str = "",
    base_raf: str = "",
    use_section_palette: bool = False,
) -> str:
    """Resolve a member's line colour.

    When use_section_palette=True (stiffener layouts are active), colours are
    driven by the section name relative to the member's base section, using
    the same palette as the editor's SegmentBar. Otherwise fall back to the
    role-based colour (teal columns, blue rafters).
    """
    if member.role == "canopy":
        return CANOPY_COLOR
    is_col = member.role == "column" or abs(ax - bx) < 1e-6
    if use_section_palette and section_name:
        base_name = base_col if is_col else base_raf
        return _color_for_section(section_name, base_name)
    return col_color if is_col else raf_color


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
    col_color = column_color or COLORS["frame_col"]
    raf_color = rafter_color or COLORS["frame_raf"]

    # Section assignments — used to colour stiffener sub-members distinctly.
    # When the topology has more than the two base sections (id 1 + id 2),
    # stiffener splits are active and we switch to the section palette.
    sec_assignments = topology.section_assignments   # dict[int, str]
    base_col = sec_assignments.get(1, "")
    base_raf = sec_assignments.get(2, "")
    use_section_palette = len(sec_assignments) > 2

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
        color = _member_color(
            member, a.x, b.x, col_color, raf_color,
            section_name=section_name, base_col=base_col, base_raf=base_raf,
            use_section_palette=use_section_palette,
        )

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
