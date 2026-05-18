"""Render a FrameTopology onto a pyvistaqt QtInteractor as line actors.

Each Member becomes one pv.Line actor named
``f"{FRAME_ACTOR_PREFIX}{member_id}"`` so subsequent code (picker, overlays)
can look up actors by member id.

On each call, existing frame actors are removed first — re-rendering is the
only way to refresh after geometry changes (pull-based sync).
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

    Existing frame actors (names starting with FRAME_ACTOR_PREFIX) are
    removed first.
    """
    col_color = column_color or COLORS["frame_col"]
    raf_color = rafter_color or COLORS["frame_raf"]

    existing = [
        name for name in list(plotter.renderer.actors.keys())
        if name.startswith(FRAME_ACTOR_PREFIX)
    ]
    for name in existing:
        plotter.remove_actor(name)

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
            render=False,  # batch adds; caller renders once at end
        )

    plotter.render()
