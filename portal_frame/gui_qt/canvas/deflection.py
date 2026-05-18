"""Deflection diagram — deflected member shapes.

For each member, build a polyline whose nth point is the original
station's world position plus the station's deflection rotated from
member-local into world coordinates. The local→world rotation uses
the member's unit vector ``(mdx, mdy)``:

    ΔworldX = mdx * dx_local - mdy * dy_local
    ΔworldY = mdy * dx_local + mdx * dy_local

This is LOAD-BEARING — any sign flip here breaks continuity at shared
nodes (apex, knees).
"""
from __future__ import annotations

import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import CaseResult
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


DEFLECTION_ACTOR_PREFIX = "defl_"

_MM_TO_M = 1.0 / 1000.0


def draw_deflection(
    plotter: QtInteractor,
    topology: FrameTopology,
    case: CaseResult,
    amplitude: float,
) -> None:
    """Draw deflected polyline per member based on station displacements."""
    color = COLORS["fg_bright"]
    scale = _MM_TO_M * amplitude

    for member_id, member in topology.members.items():
        result = case.members.get(member_id)
        if result is None or not result.stations:
            continue

        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        dx = b.x - a.x
        dy = b.y - a.y
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-9:
            continue
        mdx = dx / length
        mdy = dy / length

        points: list[tuple[float, float, float]] = []
        for stn in result.stations:
            wx = a.x + stn.position * mdx
            wy = a.y + stn.position * mdy
            # local → world rotation (LOAD-BEARING formula)
            dwx = mdx * stn.dx_local - mdy * stn.dy_local
            dwy = mdy * stn.dx_local + mdx * stn.dy_local
            points.append((wx + scale * dwx, wy + scale * dwy, 0.0))

        if len(points) < 2:
            continue
        poly = pv.PolyData()
        poly.points = points
        poly.lines = [len(points)] + list(range(len(points)))

        actor_name = f"{DEFLECTION_ACTOR_PREFIX}{member_id}"
        plotter.add_mesh(
            poly,
            color=color,
            line_width=1.5,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

    plotter.render()


def clear_deflection(plotter: QtInteractor) -> None:
    """Remove all deflection actors."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(DEFLECTION_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
