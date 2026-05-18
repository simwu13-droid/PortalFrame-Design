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

import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


FRAME_ACTOR_PREFIX = "member_"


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

    # Single visible render at the very end.
    plotter.render()
