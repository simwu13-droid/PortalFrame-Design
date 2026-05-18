"""SLS overlay — apex deflection + eave drift badges.

Reads ``AnalysisOutput.sls_checks`` and places boxed labels at the
relevant nodes showing the actual deformation ratio (e.g. "L/293",
"h/200"), colour-coded by pass/fail status.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


def apply_sls_overlay(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    output: AnalysisOutput,
) -> list[WorldAnchoredLabel]:
    """Place SLS badges at apex, eave, or canopy-tip nodes.

    Returns a list of ``WorldAnchoredLabel`` widgets. Pass this list to
    ``clear_sls_overlay`` to remove all badges.
    """
    labels: list[WorldAnchoredLabel] = []
    sls_checks = output.sls_checks or []
    if not sls_checks:
        return labels

    # Derive anchor nodes from topology (SLSCheck has no node_id field).
    base_ids = {n.id for n in topology.get_base_nodes()}
    eave_nodes = topology.get_eave_nodes()          # sorted by x
    eave_ids = {n.id for n in eave_nodes}
    apex_candidates = [
        n for n in topology.nodes.values()
        if n.id not in base_ids and n.id not in eave_ids
    ]
    # apex = highest node outside base/eave set
    apex_node = (
        max(apex_candidates, key=lambda n: n.y) if apex_candidates else None
    )

    for check in sls_checks:
        anchor_node = None

        if check.metric == "apex_dy":
            anchor_node = apex_node

        elif check.metric == "drift":
            # Left eave is the canonical drift anchor; fall back to any eave.
            anchor_node = eave_nodes[0] if eave_nodes else None

        elif check.metric == "canopy_tip_dy":
            side = getattr(check, "side", None) or "left"
            tip_ids = getattr(topology, "canopy_tip_node_ids", {})
            tip_id = tip_ids.get(side)
            anchor_node = (
                topology.nodes.get(tip_id) if tip_id is not None else None
            )

        if anchor_node is None:
            continue

        actual_ratio = getattr(check, "actual_ratio", 9999)
        ratio_text = (
            f"{check.reference_symbol}/{actual_ratio}"
            if actual_ratio < 9999
            else f"{check.reference_symbol}/9999+"
        )
        category = (getattr(check, "category", "wind") or "wind").upper()
        text = f"{check.metric}: {ratio_text}\n{category}"

        color = (
            COLORS["dc_pass"] if check.status == "PASS" else COLORS["dc_fail"]
        )

        # Slight offset so multiple badges don't stack on the same pixel.
        ox = 0.0 if check.metric == "apex_dy" else 0.6
        oy = 0.5 if check.metric == "apex_dy" else 0.0

        lbl = WorldAnchoredLabel(
            text,
            anchor_xyz=(anchor_node.x + ox, anchor_node.y + oy, 0.0),
            plotter=plotter,
            parent=parent,
            draggable=True,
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


def clear_sls_overlay(labels: list[WorldAnchoredLabel]) -> None:
    """Detach VTK observers and destroy all SLS badge widgets.

    SLS overlay has no PyVista actors — only Qt labels — so no plotter
    argument is needed (contrast with ``clear_uls_overlay``).
    """
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
