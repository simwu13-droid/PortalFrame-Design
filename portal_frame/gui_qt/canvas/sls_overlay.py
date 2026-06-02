"""SLS overlay — apex deflection + eave drift badges.

Reads ``AnalysisOutput.sls_checks`` and places boxed labels at the
relevant nodes showing the actual deformation ratio (e.g. "L/293",
"h/200"), colour-coded by pass/fail status.

Each check now carries ``node_id`` so the badge anchors exactly to the
right topology node — this allows mono-pitch frames to show independent
drift badges at both the left (eave) and right (ridge) columns, and the
apex badge to appear even when the apex node is also an eave node.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


# Pixel-space offsets so multiple badges at the same node don't overlap.
# Stacked vertically: apex badges go above, drift badges go to the right.
_APEX_OFFSET = (0.0, 0.6)
_DRIFT_OFFSET = (0.6, 0.0)

# Slight horizontal separation between drift badges at the same node to
# distinguish Wind from EQ when they happen to land at the same point.
_DRIFT_CAT_OFFSET = {"wind": (0.6, 0.3), "eq": (0.6, -0.3), "eq_uls": (0.6, -0.6)}


def apply_sls_overlay(
    plotter: QtInteractor,
    parent: QWidget,
    topology: FrameTopology,
    output: AnalysisOutput,
) -> list[WorldAnchoredLabel]:
    """Place SLS badges at apex, eave, or canopy-tip nodes.

    Returns a list of ``WorldAnchoredLabel`` widgets.  Pass this list to
    ``clear_sls_overlay`` to remove all badges.
    """
    labels: list[WorldAnchoredLabel] = []
    sls_checks = output.sls_checks or []
    if not sls_checks:
        return labels

    combo_descriptions = output.combo_descriptions or {}

    # Pre-build the legacy fallback node lookup (used only when
    # check.node_id == 0, i.e. from an older analysis run).
    base_ids = {n.id for n in topology.get_base_nodes()}
    eave_nodes = topology.get_eave_nodes()
    eave_ids = {n.id for n in eave_nodes}
    apex_candidates = [
        n for n in topology.nodes.values()
        if n.id not in base_ids and n.id not in eave_ids
    ]
    legacy_apex_node = (
        max(apex_candidates, key=lambda n: n.y) if apex_candidates else
        # Mono-pitch: all non-base nodes are eave nodes; fall back to
        # the highest eave node so the badge still appears.
        max(eave_nodes, key=lambda n: n.y) if eave_nodes else None
    )
    legacy_left_eave = eave_nodes[0] if eave_nodes else None

    for check in sls_checks:
        # Resolve anchor — explicit world-coords anchor wins (used for
        # mid-rafter apex on mono-pitch); fall back to node_id, then to
        # the legacy heuristic.
        anchor_xyz = getattr(check, "anchor_xyz", None)
        anchor_node = None
        if anchor_xyz is None:
            if check.node_id:
                anchor_node = topology.nodes.get(check.node_id)
            elif check.metric == "apex_dy":
                anchor_node = legacy_apex_node
            elif check.metric in ("drift", "eq_uls"):
                anchor_node = legacy_left_eave
            elif check.metric == "canopy_tip_dy":
                side = getattr(check, "side", None) or "left"
                tip_ids = getattr(topology, "canopy_tip_node_ids", {})
                tip_id = tip_ids.get(side)
                anchor_node = (
                    topology.nodes.get(tip_id) if tip_id is not None else None
                )
            if anchor_node is not None:
                anchor_xyz = (anchor_node.x, anchor_node.y, 0.0)

        if anchor_xyz is None:
            continue

        # Build badge text with controlling combo description.
        actual_ratio = getattr(check, "actual_ratio", 9999)
        ratio_text = (
            f"{check.reference_symbol}/{actual_ratio}"
            if actual_ratio < 9999
            else f"{check.reference_symbol}/9999+"
        )
        category_label = (getattr(check, "category", "wind") or "wind").upper()
        combo = getattr(check, "controlling_combo", "")
        combo_desc = combo_descriptions.get(combo, combo)
        # Truncate long descriptions (e.g. "G+W1(s)" → keep as-is, but
        # "1.2G+1.5Q+..." would be trimmed).
        if len(combo_desc) > 24:
            combo_desc = combo_desc[:22] + "…"
        case_line = f"{combo}: {combo_desc}" if combo_desc and combo_desc != combo else combo

        metric_label = "apex" if check.metric == "apex_dy" else "drift"
        text = f"{metric_label}: {ratio_text}\n{category_label}"
        if case_line:
            text += f"\n{case_line}"

        color = (
            COLORS["dc_pass"] if check.status == "PASS" else COLORS["dc_fail"]
        )

        # Offset so multiple badges at the same node don't overlap.
        if check.metric == "apex_dy":
            ox, oy = _APEX_OFFSET
        else:
            cat = getattr(check, "category", "wind")
            ox, oy = _DRIFT_CAT_OFFSET.get(cat, _DRIFT_OFFSET)

        ax, ay = float(anchor_xyz[0]), float(anchor_xyz[1])
        lbl = WorldAnchoredLabel(
            text,
            anchor_xyz=(ax + ox, ay + oy, 0.0),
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
    """Detach VTK observers and destroy all SLS badge widgets."""
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
