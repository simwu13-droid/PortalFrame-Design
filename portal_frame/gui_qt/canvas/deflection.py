"""Deflection diagram — deflected member shapes.

For each member, build a polyline whose nth point is the original
station's world position plus the station's deflection rotated from
member-local into world coordinates.

Derivation: PyNite's raw local-y axis is 90° CCW from local-x. With the
solver storing ``dy_local = -raw_dy`` (sign-flipped so +ve = sagging
into frame interior), the rotation back to world Y-UP coords becomes:

    ΔworldX = mdx * dx_local + mdy * dy_local
    ΔworldY = mdy * dx_local - mdx * dy_local

where ``(mdx, mdy)`` is the member unit vector. The legacy Tkinter
canvas uses the opposite sign on the dy_local terms because tkinter's
Y axis is screen-down — do NOT copy those signs here.

This is LOAD-BEARING for continuity at shared nodes (apex, knees).
"""
from __future__ import annotations

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import CaseResult
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


DEFLECTION_ACTOR_PREFIX = "defl_"

_MM_TO_M = 1.0 / 1000.0
_DEFL_COLOR = "#61afef"   # light blue — distinct from frame (teal) and M/V/N
_TARGET_FRACTION = 0.05   # max deflection displays at ~5% of frame diagonal


def _max_deflection_mm(topology: FrameTopology, case: CaseResult) -> float:
    m = 0.0
    for mid in topology.members:
        r = case.members.get(mid)
        if r is None:
            continue
        for stn in r.stations:
            mag = (stn.dx_local * stn.dx_local
                   + stn.dy_local * stn.dy_local) ** 0.5
            if mag > m:
                m = mag
    return m


def _frame_diagonal(topology: FrameTopology) -> float:
    xs = [n.x for n in topology.nodes.values()]
    ys = [n.y for n in topology.nodes.values()]
    if not xs:
        return 1.0
    return ((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2) ** 0.5


def draw_deflection(
    plotter: QtInteractor,
    topology: FrameTopology,
    case: CaseResult,
    amplitude: float,
    parent: QWidget | None = None,
    render: bool = True,
    with_labels: bool = True,
    series_tag: str = "",
) -> list[WorldAnchoredLabel]:
    """Draw deflected polyline per member based on station displacements.

    Auto-scales so the max deflection ~= TARGET_FRACTION of frame diagonal
    at amplitude=1.0; canvas scale_up/scale_down multiplies this base scale.

    ``render=False`` skips the final ``plotter.render()`` so the caller
    can batch several overlays into a single render.
    ``with_labels=False`` draws only the curve meshes and creates no
    label widgets — used for the fast live update while scroll-scaling.
    """
    labels: list[WorldAnchoredLabel] = []
    max_mm = _max_deflection_mm(topology, case)
    if max_mm < 1e-9:
        return labels
    diag = _frame_diagonal(topology)
    base = (_TARGET_FRACTION * diag) / (max_mm * _MM_TO_M)
    scale = _MM_TO_M * amplitude * base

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

        pts: list[list[float]] = []
        peak_mag = 0.0
        peak_world = (a.x, a.y, 0.0)
        for stn in result.stations:
            wx = a.x + stn.position * mdx
            wy = a.y + stn.position * mdy
            # local → world rotation (LOAD-BEARING — see module docstring)
            dwx = mdx * stn.dx_local + mdy * stn.dy_local
            dwy = mdy * stn.dx_local - mdx * stn.dy_local
            ox, oy = wx + scale * dwx, wy + scale * dwy
            pts.append([ox, oy, 0.0])
            mag = (stn.dx_local * stn.dx_local
                   + stn.dy_local * stn.dy_local) ** 0.5
            if mag > peak_mag:
                peak_mag = mag
                peak_world = (ox, oy, 0.0)

        if len(pts) < 2:
            continue

        arr = np.array(pts, dtype=float)
        poly = pv.lines_from_points(arr)

        suffix = f"_{series_tag}" if series_tag else ""
        actor_name = f"{DEFLECTION_ACTOR_PREFIX}{member_id}{suffix}"
        plotter.add_mesh(
            poly,
            color=_DEFL_COLOR,
            line_width=2.0,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

        if with_labels and parent is not None and peak_mag > 0.1:
            lbl = WorldAnchoredLabel(
                f"{peak_mag:.1f} mm",
                anchor_xyz=peak_world,
                plotter=plotter, parent=parent, draggable=True,
            )
            lbl.show(); lbl.raise_()
            labels.append(lbl)

    if render:
        plotter.render()
    return labels


def clear_deflection(plotter: QtInteractor) -> None:
    """Remove all deflection actors."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(DEFLECTION_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name, render=False)
