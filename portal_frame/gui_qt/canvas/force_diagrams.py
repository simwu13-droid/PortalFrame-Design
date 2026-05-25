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


def _label_sign_correction(topology: FrameTopology, member_id: int) -> float:
    """Return +1 or -1 so displayed M/V values use a consistent global convention.

    PyNite's local-z axis flips when a member's I→J direction is reversed vs
    the canonical (base→top for columns, eave→apex for rafters). On the right
    column (eave→base) and right rafter (apex→eave) this flips the sign of Mz
    at every station, so the displayed labels disagree with the visually
    symmetric left side under symmetric loading. We flip the LABEL sign for
    those reversed members (the curve offset uses unflipped values so the
    diagram is still drawn on the structurally correct side — convex/tension).
    """
    m = topology.members[member_id]
    a = topology.nodes[m.node_start]
    b = topology.nodes[m.node_end]
    role = getattr(m, "role", "")
    if role.startswith("column") and a.y > b.y + 1e-6:
        return -1.0
    if role.startswith("rafter") and a.x > b.x + 1e-6:
        return -1.0
    return 1.0


def draw_force_diagram(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    case: CaseResult,
    diagram_type: str,
    amplitude: float,
    render: bool = True,
    with_labels: bool = True,
    series_tag: str = "",
) -> list[WorldAnchoredLabel]:
    """Draw M / V / N polylines for each member of topology.

    Returns peak-value labels (one per member). Empty list if
    ``diagram_type`` is unrecognised or no analysis data.

    ``render=False`` skips the final ``plotter.render()`` so a caller
    drawing several diagrams can batch them into a single render.
    ``with_labels=False`` draws only the curve meshes and creates no
    label widgets — used for the fast live update while scroll-scaling.

    ``series_tag`` lets the caller draw multiple curves of the same
    diagram type onto the same member without colliding actor names —
    used when rendering an envelope pair (max + min) so both curves
    survive instead of the second overwriting the first.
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
        # For label display only — flip sign on members whose I→J is reversed.
        label_sign = _label_sign_correction(topology, member_id)

        points: list[tuple[float, float, float]] = [(a.x, a.y, 0.0)]
        peak_value = 0.0
        peak_world = (a.x, a.y, 0.0)
        peak_pos = -1.0
        start_value = 0.0; start_world = (a.x, a.y, 0.0)
        end_value = 0.0; end_world = (b.x, b.y, 0.0)
        for i, stn in enumerate(member_result.stations):
            s_pos = stn.position
            wx = a.x + s_pos * mdx
            wy = a.y + s_pos * mdy
            val = _station_value(stn, diagram_type)
            # Negate so the diagram bulges to the tension side (matches Tk).
            # PyNite's CCW normal puts +ve moment on the compression side; flip it.
            offset = -scale * val
            ox, oy = wx + nx * offset, wy + ny * offset
            points.append((ox, oy, 0.0))
            if i == 0:
                start_value = val; start_world = (ox, oy, 0.0)
            if i == len(member_result.stations) - 1:
                end_value = val; end_world = (ox, oy, 0.0)
            if abs(val) > abs(peak_value):
                peak_value = val
                peak_world = (ox, oy, 0.0)
                peak_pos = s_pos
        points.append((b.x, b.y, 0.0))

        poly = pv.PolyData()
        poly.points = points
        n_points = len(points)
        poly.lines = [n_points] + list(range(n_points))

        suffix = f"_{series_tag}" if series_tag else ""
        actor_name = (
            f"{FORCE_DIAGRAM_ACTOR_PREFIX}{diagram_type}_{member_id}{suffix}"
        )
        plotter.add_mesh(
            poly,
            color=color,
            line_width=2.0,
            name=actor_name,
            reset_camera=False,
            render=False,
        )

        unit = "kNm" if diagram_type == "M" else "kN"
        member_length = length

        def _add(value: float, world: tuple[float, float, float]) -> None:
            if not with_labels or abs(value) < 1e-6:
                return
            lbl = WorldAnchoredLabel(
                f"{value:+.1f} {unit}",
                anchor_xyz=world,
                plotter=plotter, parent=parent, draggable=True,
            )
            lbl.show(); lbl.raise_()
            labels.append(lbl)

        _add(start_value * label_sign, start_world)
        _add(end_value * label_sign, end_world)
        # Interior peak only — skip if peak coincides with an endpoint.
        if (
            peak_pos > 0.05 * member_length
            and peak_pos < 0.95 * member_length
            and abs(peak_value) > max(abs(start_value), abs(end_value)) * 1.05
        ):
            _add(peak_value * label_sign, peak_world)

    if render:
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
        plotter.remove_actor(name, render=False)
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
