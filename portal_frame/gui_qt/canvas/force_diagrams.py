"""Per-member force diagrams (M / V / N) drawn in world space.

For each member, build a polyline by offsetting each station's world
position perpendicular to the member axis by ``amplitude * value``.

Actor naming: ``fd_<TYPE>_<MEMBER_ID>``.

The function returns a list of peak-value WorldAnchoredLabels (one per
member with non-trivial values). Caller owns cleanup via
``clear_force_diagram``.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import CaseResult
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


FORCE_DIAGRAM_ACTOR_PREFIX = "fd_"

_TYPE_COLORS = {
    "M": COLORS["diagram_moment"],
    "V": COLORS["diagram_shear"],
    "N": COLORS["diagram_axial"],
}

_BASE_SCALE = {
    "M": 0.02,   # kNm -> m (50 kNm peak draws as 1 m)
    "V": 0.05,   # kN -> m
    "N": 0.05,   # kN -> m
}


def draw_force_diagram(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    case: CaseResult,
    diagram_type: str,
    amplitude: float,
) -> list[WorldAnchoredLabel]:
    """Draw M / V / N polylines for each member of topology.

    Returns peak-value labels (one per member). Empty list if
    ``diagram_type`` is unrecognised or no analysis data.
    """
    if diagram_type not in _TYPE_COLORS:
        return []

    color = _TYPE_COLORS[diagram_type]
    scale = _BASE_SCALE[diagram_type] * amplitude
    labels: list[WorldAnchoredLabel] = []

    for member_id, member in topology.members.items():
        member_result = case.members.get(member_id)
        if member_result is None or not member_result.stations:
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
        # Normal: rotate 90 deg CCW
        nx = -mdy
        ny = mdx

        points: list[tuple[float, float, float]] = [(a.x, a.y, 0.0)]
        peak_value = 0.0
        peak_world = (a.x, a.y, 0.0)
        for stn in member_result.stations:
            s_pos = stn.position
            wx = a.x + s_pos * mdx
            wy = a.y + s_pos * mdy
            val = _station_value(stn, diagram_type)
            offset = scale * val
            points.append((wx + nx * offset, wy + ny * offset, 0.0))
            if abs(val) > abs(peak_value):
                peak_value = val
                peak_world = (wx + nx * offset, wy + ny * offset, 0.0)
        points.append((b.x, b.y, 0.0))

        poly = pv.PolyData()
        poly.points = points
        n_points = len(points)
        poly.lines = [n_points] + list(range(n_points))

        actor_name = f"{FORCE_DIAGRAM_ACTOR_PREFIX}{diagram_type}_{member_id}"
        plotter.add_mesh(
            poly,
            color=color,
            line_width=2.0,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

        if abs(peak_value) > 1e-6:
            unit = "kNm" if diagram_type == "M" else "kN"
            lbl = WorldAnchoredLabel(
                f"{peak_value:+.1f} {unit}",
                anchor_xyz=peak_world,
                plotter=plotter, parent=parent, draggable=True,
            )
            lbl.show()
            lbl.raise_()
            labels.append(lbl)

    plotter.render()
    return labels


def clear_force_diagram(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    """Remove all force-diagram actors and clean up labels."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(FORCE_DIAGRAM_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


def _station_value(stn, diagram_type: str) -> float:
    if diagram_type == "M":
        return stn.moment
    if diagram_type == "V":
        return stn.shear
    if diagram_type == "N":
        return stn.axial
    return 0.0
