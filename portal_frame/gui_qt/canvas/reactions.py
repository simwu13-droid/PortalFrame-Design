"""Support-reaction arrow rendering for the Qt canvas.

Ported from gui/canvas/reactions.py (Tk). Draws FX and FY arrows at each
support node as PyVista actor meshes, plus a WorldAnchoredLabel per node
showing the numeric values.

Single-case:   render_reactions(plotter, parent, topology, case_result)
Envelope:      render_reactions(plotter, parent, topology, max_cr, min_cr=min_cr)
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget


REACT_ACTOR_PREFIX = "reaction_"
REACT_LABEL_ACTOR = "reaction_labels"

# Colours matching Tk palette.
COLOR_MAX = "#98c379"   # green  — single-case or envelope max
COLOR_MIN = "#e5c07b"   # amber  — envelope min

# Arrow geometry constants (world-space metres).
_TIP_LEN_ABS = 0.20
_TIP_RAD_ABS = 0.07
_SHAFT_RAD_ABS = 0.022
_ARROW_SCALE = 3.0   # full-scale arrow = 3 m; scaled proportionally


# ── Public entry points ──────────────────────────────────────────────────────

def render_reactions(
    plotter: QtInteractor,
    parent: "QWidget",
    topology,
    case_result,
    *,
    min_case_result=None,
) -> list:
    """Render reaction arrows + labels.

    Returns a list of WorldAnchoredLabel instances that the caller must hold
    and clean up later (via clear_reaction_labels).
    """
    if case_result is None:
        return []
    reactions_max = getattr(case_result, "reactions", {}) or {}
    reactions_min = (getattr(min_case_result, "reactions", {}) or {}
                     if min_case_result is not None else {})
    if not reactions_max:
        return []

    all_reactions = list(reactions_max.values()) + list(reactions_min.values())
    max_fy = max((abs(r.fy) for r in all_reactions), default=0.0)
    max_fx = max((abs(r.fx) for r in all_reactions), default=0.0)
    max_ref = max(max_fy, max_fx, 1e-6)

    arrows_max: list[pv.PolyData] = []
    arrows_min: list[pv.PolyData] = []
    labels: list[WorldAnchoredLabel] = []

    for nid, r in reactions_max.items():
        node = topology.nodes.get(nid)
        if node is None:
            continue
        pos = (node.x, node.y, node.z)
        for arrow in _reaction_arrows(r.fx, r.fy, pos, max_ref):
            arrows_max.append(arrow)
        # Label — MAX values
        r_min = reactions_min.get(nid)
        lbl_text = _label_text(r, r_min)
        lbl = WorldAnchoredLabel(
            lbl_text, anchor_xyz=pos, plotter=plotter, parent=parent)
        lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,200); color: {COLOR_MAX}; "
            f"padding: 2px 5px; border: 1px solid {COLOR_MAX}; }}")
        lbl.adjustSize()
        lbl.show()
        lbl.raise_()
        labels.append(lbl)

    for nid, r_min in reactions_min.items():
        node = topology.nodes.get(nid)
        if node is None:
            continue
        pos = (node.x, node.y, node.z)
        for arrow in _reaction_arrows(r_min.fx, r_min.fy, pos, max_ref):
            arrows_min.append(arrow)

    if arrows_max:
        merged = arrows_max[0] if len(arrows_max) == 1 else pv.merge(arrows_max)
        plotter.add_mesh(merged, color=COLOR_MAX, lighting=False,
                         name=f"{REACT_ACTOR_PREFIX}max",
                         reset_camera=False, render=False)
    if arrows_min:
        merged = arrows_min[0] if len(arrows_min) == 1 else pv.merge(arrows_min)
        plotter.add_mesh(merged, color=COLOR_MIN, lighting=False,
                         name=f"{REACT_ACTOR_PREFIX}min",
                         reset_camera=False, render=False)

    return labels


def clear_reactions(plotter: QtInteractor) -> None:
    """Remove all reaction arrow actors."""
    for suffix in ("max", "min"):
        plotter.remove_actor(f"{REACT_ACTOR_PREFIX}{suffix}", render=False)


def clear_reaction_labels(labels: list) -> None:
    """Destroy all reaction label widgets."""
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _reaction_arrows(
    fx: float, fy: float,
    pos: tuple[float, float, float],
    max_ref: float,
) -> list[pv.PolyData]:
    """Build FX and FY arrow meshes originating AT the support node."""
    arrows: list[pv.PolyData] = []
    x, y, z = pos
    for force, direction in ((fx, (1, 0, 0)), (fy, (0, 1, 0))):
        if abs(force) < 1e-6:
            continue
        scale = _ARROW_SCALE * abs(force) / max_ref
        sign = 1.0 if force >= 0 else -1.0
        dx, dy, dz = (d * sign for d in direction)
        tip_len_frac = min(_TIP_LEN_ABS / scale, 0.5) if scale > 1e-9 else 0.3
        tip_rad_frac = _TIP_RAD_ABS / scale if scale > 1e-9 else 0.15
        shaft_rad_frac = _SHAFT_RAD_ABS / scale if scale > 1e-9 else 0.05
        arrows.append(pv.Arrow(
            start=(x, y, z),
            direction=(dx, dy, dz),
            tip_length=tip_len_frac,
            tip_radius=tip_rad_frac,
            shaft_radius=shaft_rad_frac,
            scale=scale,
        ))
    return arrows


def _label_text(r_max, r_min) -> str:
    if r_min is None:
        lines = [
            f"FX={r_max.fx:+.1f} kN",
            f"FY={r_max.fy:+.1f} kN",
        ]
        if abs(r_max.mz) >= 0.01:
            lines.append(f"MZ={r_max.mz:+.1f} kNm")
        return "\n".join(lines)
    lines = [
        f"FX max={r_max.fx:+.1f} min={r_min.fx:+.1f} kN",
        f"FY max={r_max.fy:+.1f} min={r_min.fy:+.1f} kN",
    ]
    mz_max, mz_min = abs(r_max.mz), abs(r_min.mz)
    if mz_max >= 0.01 or mz_min >= 0.01:
        lines.append(f"MZ max={r_max.mz:+.1f} min={r_min.mz:+.1f} kNm")
    return "\n".join(lines)
