"""Dimension annotations for the FrameCanvas.

Draws span, eave height, ridge height (gable only), and pitch L/R as
PyVista line actors + draggable WorldAnchoredLabel widgets.

API:
    labels = draw_dimensions(plotter, parent, topology, geometry_inputs,
                             visible=True)
    clear_dimensions(plotter, labels)

The caller owns the returned list of labels — must call clear_dimensions
before re-drawing or destroying the canvas.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.models.geometry import FrameTopology


DIM_ACTOR_PREFIX = "dim_"

_DIM_OFFSET = 1.2   # m offset for dim lines
_DIM_COLOR = "#cccccc"


def draw_dimensions(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    geometry_inputs: dict,
    *,
    visible: bool = True,
) -> list[WorldAnchoredLabel]:
    """Draw dimension lines + labels. Returns list of label widgets.

    If visible=False, returns empty list and adds no actors.
    """
    if not visible:
        return []

    labels: list[WorldAnchoredLabel] = []

    base_nodes = sorted(topology.get_base_nodes(), key=lambda n: n.x)
    eave_nodes = sorted(topology.get_eave_nodes(), key=lambda n: n.x)
    if len(base_nodes) < 2 or not eave_nodes:
        return labels

    span = geometry_inputs.get("span", 0.0)
    eave_height = geometry_inputs.get("eave_height", 0.0)
    pitch_l = geometry_inputs.get("roof_pitch", 0.0)
    pitch_r = geometry_inputs.get("roof_pitch_2") or pitch_l  # None → same as left

    # Span: horizontal line below base, between bases
    y_dim = -_DIM_OFFSET
    left_x = base_nodes[0].x
    right_x = base_nodes[-1].x
    _add_line(plotter, "span", (left_x, y_dim, 0), (right_x, y_dim, 0))
    _add_tick(plotter, "span_l", (left_x, y_dim, 0), vertical=True)
    _add_tick(plotter, "span_r", (right_x, y_dim, 0), vertical=True)
    labels.append(_add_label(
        parent, plotter, f"Span: {span:.1f} m",
        ((left_x + right_x) / 2, y_dim - 0.3, 0),
    ))

    # Eave height: vertical line on left side
    x_dim = base_nodes[0].x - _DIM_OFFSET
    _add_line(plotter, "eave", (x_dim, 0, 0), (x_dim, eave_height, 0))
    _add_tick(plotter, "eave_b", (x_dim, 0, 0), vertical=False)
    _add_tick(plotter, "eave_t", (x_dim, eave_height, 0), vertical=False)
    labels.append(_add_label(
        parent, plotter, f"Eave: {eave_height:.1f} m",
        (x_dim - 0.3, eave_height / 2, 0),
    ))

    # Ridge height (gable only — apex node exists between base and eave sets)
    base_ids = {b.id for b in base_nodes}
    eave_ids = {e.id for e in eave_nodes}
    apex_candidates = [
        n for n in topology.nodes.values()
        if n.id not in base_ids and n.id not in eave_ids
    ]
    if apex_candidates:
        apex = max(apex_candidates, key=lambda n: n.y)
        x_dim_r = base_nodes[-1].x + _DIM_OFFSET
        _add_line(plotter, "ridge", (x_dim_r, 0, 0), (x_dim_r, apex.y, 0))
        _add_tick(plotter, "ridge_b", (x_dim_r, 0, 0), vertical=False)
        _add_tick(plotter, "ridge_t", (x_dim_r, apex.y, 0), vertical=False)
        labels.append(_add_label(
            parent, plotter, f"Ridge: {apex.y:.1f} m",
            (x_dim_r + 0.3, apex.y / 2, 0),
        ))

    # Pitch labels at midspan of each rafter
    rafter_members = [
        m for m in topology.members.values() if m.role == "rafter"
    ]
    for mem in rafter_members[:2]:
        a = topology.nodes[mem.node_start]
        b = topology.nodes[mem.node_end]
        midx = (a.x + b.x) / 2
        midy = (a.y + b.y) / 2
        frame_mid_x = (left_x + right_x) / 2
        pitch_deg = pitch_l if midx < frame_mid_x else pitch_r
        labels.append(_add_label(
            parent, plotter, f"{pitch_deg:.1f}°", (midx, midy + 0.4, 0),
        ))

    # Canopy dimensions — projection and tip-height for each enabled side.
    for side in ("left", "right"):
        if not topology.has_canopy(side):
            continue
        canopy_mid = topology.canopy_member_ids.get(side)
        if canopy_mid is None:
            continue
        tip_nid = topology.canopy_tip_node_ids.get(side)
        if tip_nid is None:
            continue
        cm = topology.members[canopy_mid]
        tip_node = topology.nodes[tip_nid]
        other_nid = cm.node_end if cm.node_start == tip_nid else cm.node_start
        attach_node = topology.nodes[other_nid]
        tip_x = tip_node.x
        tip_y = tip_node.y
        attach_x = attach_node.x
        attach_y = attach_node.y
        proj_m = abs(tip_x - attach_x)

        # ── Projection dimension ────────────────────────────────────────────
        # Horizontal arrow line above the canopy member, offset upward.
        proj_dim_y = max(attach_y, tip_y) + _DIM_OFFSET
        ax_dim = min(attach_x, tip_x)
        bx_dim = max(attach_x, tip_x)
        _add_line(plotter, f"canopy_proj_{side}",
                  (ax_dim, proj_dim_y, 0), (bx_dim, proj_dim_y, 0))
        _add_tick(plotter, f"canopy_proj_l_{side}",
                  (ax_dim, proj_dim_y, 0), vertical=True)
        _add_tick(plotter, f"canopy_proj_r_{side}",
                  (bx_dim, proj_dim_y, 0), vertical=True)
        # Extension lines: each endpoint goes straight up to the dim line
        # (vertical from canopy node to the horizontal projection line).
        _add_line(plotter, f"canopy_proj_ext_a_{side}",
                  (attach_x, attach_y, 0), (attach_x, proj_dim_y, 0))
        _add_line(plotter, f"canopy_proj_ext_b_{side}",
                  (tip_x, tip_y, 0), (tip_x, proj_dim_y, 0))
        mid_proj_x = (ax_dim + bx_dim) / 2
        labels.append(_add_label(
            parent, plotter, f"Proj: {proj_m:.2f} m",
            (mid_proj_x, proj_dim_y + 0.3, 0),
        ))

        # ── Tip-height dimension ────────────────────────────────────────────
        # Vertical line from y=0 up to the tip node, offset horizontally.
        tip_dim_x = tip_x + (_DIM_OFFSET if side == "right" else -_DIM_OFFSET)
        _add_line(plotter, f"canopy_tip_{side}",
                  (tip_dim_x, 0, 0), (tip_dim_x, tip_y, 0))
        _add_tick(plotter, f"canopy_tip_b_{side}",
                  (tip_dim_x, 0, 0), vertical=False)
        _add_tick(plotter, f"canopy_tip_t_{side}",
                  (tip_dim_x, tip_y, 0), vertical=False)
        # Extension lines from geometry points to the dim line.
        _add_line(plotter, f"canopy_tip_ext_b_{side}",
                  (tip_x, 0, 0), (tip_dim_x, 0, 0))
        _add_line(plotter, f"canopy_tip_ext_t_{side}",
                  (tip_x, tip_y, 0), (tip_dim_x, tip_y, 0))
        tip_color = "#e06c75" if tip_y < 2.1 else _DIM_COLOR
        # Tip label uses inline construction (not _add_label) to support
        # custom colour styling for the low-clearance warning.
        tip_lbl = WorldAnchoredLabel(
            f"Tip: {tip_y:.2f} m",
            anchor_xyz=(tip_dim_x + (0.3 if side == "right" else -0.3),
                        tip_y / 2, 0),
            plotter=plotter, parent=parent, draggable=True,
        )
        tip_lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,220); "
            f"color: {tip_color}; padding: 3px 6px; "
            f"border: 1px solid {tip_color}; }}"
        )
        tip_lbl.adjustSize()
        tip_lbl.show()
        tip_lbl.raise_()
        labels.append(tip_lbl)

    return labels


def clear_dimensions(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    """Remove dimension actors and clean up labels."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(DIM_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name, render=False)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


# --- Internals -----------------------------------------------------------


_TICK_SIZE = 0.25  # half-length of each end tick mark (m)


def _add_line(
    plotter: QtInteractor, tag: str,
    a: tuple[float, float, float], b: tuple[float, float, float],
) -> None:
    line = pv.Line(a, b)
    plotter.add_mesh(
        line,
        color=_DIM_COLOR,
        line_width=1.0,
        name=f"{DIM_ACTOR_PREFIX}{tag}",
        reset_camera=False,
        render=False,
    )


def _add_tick(
    plotter: QtInteractor,
    tag: str,
    point: tuple[float, float, float],
    *,
    vertical: bool,
) -> None:
    """Add a small tick mark perpendicular to the dim line at point.

    vertical=True  → tick is vertical (for horizontal span line ends)
    vertical=False → tick is horizontal (for vertical eave/ridge line ends)
    """
    x, y, z = point
    if vertical:
        a = (x, y - _TICK_SIZE, z)
        b = (x, y + _TICK_SIZE, z)
    else:
        a = (x - _TICK_SIZE, y, z)
        b = (x + _TICK_SIZE, y, z)
    line = pv.Line(a, b)
    plotter.add_mesh(
        line,
        color=_DIM_COLOR,
        line_width=1.0,
        name=f"{DIM_ACTOR_PREFIX}tick_{tag}",
        reset_camera=False,
        render=False,
    )


def _add_label(
    parent: QWidget,
    plotter: QtInteractor,
    text: str,
    anchor: tuple[float, float, float],
) -> WorldAnchoredLabel:
    lbl = WorldAnchoredLabel(
        text, anchor_xyz=anchor,
        plotter=plotter, parent=parent, draggable=True,
    )
    lbl.show()
    lbl.raise_()
    return lbl
