"""ULS design check overlay — member colour + midspan utilisation label.

Each member gets:
- A coloured line actor named ``uls_<member_id>`` overlaid above the
  base frame actor. Colour: green <= 0.85, amber <= 1.0, red > 1.0,
  grey for NO_DATA.
- A draggable WorldAnchoredLabel showing ``util\\ncombo`` at midspan.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


ULS_ACTOR_PREFIX = "uls_"


def apply_uls_overlay(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    output: AnalysisOutput,
) -> list[WorldAnchoredLabel]:
    """Draw ULS overlay (member colour + util labels). Returns label widgets."""
    labels: list[WorldAnchoredLabel] = []
    checks_by_member = {dc.member_id: dc for dc in (output.design_checks or [])}

    # Nothing to draw if no design checks were produced.
    if not checks_by_member:
        return labels

    for member_id, member in topology.members.items():
        check = checks_by_member.get(member_id)
        if check is None:
            color = COLORS["dc_nodata"]
            util_text = "—"
            combo_text = "no data"
        else:
            util = max(check.util_combined, check.util_shear)
            color = _util_color(util, check.status)
            util_text = (
                f"Sigma={check.util_combined:.2f}"
                if check.util_combined >= check.util_shear
                else f"V/phiV={check.util_shear:.2f}"
            )
            combo_text = (
                check.controlling_combo_n
                if check.util_combined >= check.util_shear
                else check.controlling_combo_v
            )

        a = topology.nodes[member.node_start]
        b = topology.nodes[member.node_end]
        # Slight z-offset so overlay sits visually above the base member
        line = pv.Line((a.x, a.y, 0.001), (b.x, b.y, 0.001))
        plotter.add_mesh(
            line,
            color=color,
            line_width=6.0,
            name=f"{ULS_ACTOR_PREFIX}{member_id}",
            reset_camera=False,
            render=False,
        )

        mid_x = (a.x + b.x) / 2
        mid_y = (a.y + b.y) / 2
        lbl = WorldAnchoredLabel(
            f"{util_text}\n{combo_text}",
            anchor_xyz=(mid_x, mid_y, 0.0),
            plotter=plotter, parent=parent, draggable=True,
        )
        lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,235); "
            f"color: {color}; padding: 3px 6px; border: 1px solid {color}; }}"
        )
        lbl.adjustSize()
        lbl.show()
        lbl.raise_()
        labels.append(lbl)

    plotter.render()
    return labels


def clear_uls_overlay(
    plotter: QtInteractor,
    labels: list[WorldAnchoredLabel],
) -> None:
    """Remove all ULS overlay actors and destroy label widgets."""
    for name in [
        k for k in list(plotter.renderer.actors.keys())
        if k.startswith(ULS_ACTOR_PREFIX)
    ]:
        plotter.remove_actor(name, render=False)
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()


def _util_color(util: float, status: str) -> str:
    """Map utilisation ratio + status to a hex colour string."""
    if status == "NO_DATA":
        return COLORS["dc_nodata"]
    if util > 1.0:
        return COLORS["dc_fail"]
    if util > 0.85:
        return COLORS["dc_warn"]
    return COLORS["dc_pass"]
