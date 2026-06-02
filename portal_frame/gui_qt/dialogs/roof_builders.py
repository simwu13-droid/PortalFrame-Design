"""Roof sub-tab builder for WindSurfacePanel (Qt).

Two table shapes:
- crosswind: per-rafter zones split Left/Right, direction depends on case (W1/W2
  are L→R upwind-left; W3/W4 are R→L upwind-right).
- transverse: uniform zones along building length using Table 5.3A depth-clipped
  by building length.

Both shapes register Ka, Cp,e(uplift), Cp,e(downward) TextVars in
panel._roof_vars and Cfig/pnet output QLabels in panel._cfig_labels /
panel._pnet_labels.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_MONO, FONT_SMALL
from portal_frame.standards.wind_nzs1170_2 import TABLE_5_3A_ZONES, roof_cpe_zones


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def build_roof_page(panel, parent: QWidget) -> None:
    """Initial build of the Roof sub-tab (crosswind by default)."""
    layout = parent.layout()
    if layout is None:
        return

    panel._roof_header_lbl = QLabel("EXTERNAL — Crosswind Slope (Table 5.3A)")
    panel._roof_header_lbl.setFont(FONT_BOLD)
    panel._roof_header_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    layout.addWidget(panel._roof_header_lbl)

    panel._roof_container = QWidget()
    inner = QVBoxLayout(panel._roof_container)
    inner.setContentsMargins(0, 0, 0, 0)
    inner.setSpacing(2)
    layout.addWidget(panel._roof_container)
    layout.addStretch(1)

    rebuild_roof_table(panel, "crosswind")


def rebuild_roof_table(panel, direction: str, case_name: str | None = None) -> None:
    """Rebuild the roof table — clears state, repopulates grid."""
    # Clear roof entries from state dicts
    panel._roof_vars.clear()
    for key in [k for k in panel._cfig_labels if k.startswith("roof_")]:
        del panel._cfig_labels[key]
    for key in [k for k in panel._pnet_labels if k.startswith("roof_")]:
        del panel._pnet_labels[key]
    for key in [k for k in panel._dist_labels if k.startswith("roof_")]:
        del panel._dist_labels[key]

    if not hasattr(panel, "_roof_container"):
        return

    cont_layout: QVBoxLayout = panel._roof_container.layout()
    # Remove all child widgets from the container
    while cont_layout.count():
        item = cont_layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()

    tbl_widget = QWidget()
    grid = QGridLayout(tbl_widget)
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(2)
    cont_layout.addWidget(tbl_widget)

    if direction == "crosswind":
        is_LR = case_name not in ("W3", "W4")
        if hasattr(panel, "_roof_header_lbl"):
            panel._roof_header_lbl.setText(
                f"EXTERNAL — Crosswind ({'L→R' if is_LR else 'R→L'})"
            )
        build_roof_crosswind_per_rafter(panel, grid, is_LR)
    else:
        if hasattr(panel, "_roof_header_lbl"):
            panel._roof_header_lbl.setText(
                "EXTERNAL — Transverse (Table 5.3A — zones along building length)"
            )
        build_roof_transverse(panel, grid)

    panel._schedule_recalc()


# ---------------------------------------------------------------------------
# Table builders (called by rebuild_roof_table or directly by tests)
# ---------------------------------------------------------------------------


def build_roof_crosswind_per_rafter(
    panel, grid: QGridLayout, is_LR: bool
) -> None:
    """Populate grid with per-rafter zone rows for crosswind cases."""
    _header_row(grid)
    row = 2

    h_ref = span_ref = None
    if panel.get_geometry_fn is not None:
        try:
            g = panel.get_geometry_fn()
            h_ref = g["h"]
            span_ref = g["span"]
        except Exception:
            h_ref = span_ref = None

    if is_LR:
        left_role, right_role = "upwind", "downwind"
    else:
        left_role, right_role = "downwind", "upwind"

    for side_label, side_lower, role in [
        ("Left", "left", left_role),
        ("Right", "right", right_role),
    ]:
        surface_display = f"{side_label} ({role})"

        # Check for a pre-computed uniform value (set by wind synthesis)
        uni_data = panel._roof_uniform.get(f"{side_lower}_uniform")

        if uni_data is not None:
            # Single uniform row
            cpe_up_val = float(uni_data[0]) if len(uni_data) >= 1 else -0.9
            cpe_dn_val = float(uni_data[1]) if len(uni_data) >= 2 else -0.4
            key = f"roof_{side_lower}_0"
            _add_zone_row(
                panel, grid, row, key, surface_display,
                "uniform", cpe_up_val, cpe_dn_val,
            )
            row += 1
            continue

        # Zone-by-zone using TABLE_5_3A_ZONES, clipped to rafter half-span
        half_span = (span_ref / 2) if span_ref else None
        first = True
        for i, zone_data in enumerate(TABLE_5_3A_ZONES):
            s_mult = zone_data[0]
            e_mult = zone_data[1]
            cpe_up = zone_data[2]
            cpe_dn = zone_data[3]
            # Skip zones that start beyond the rafter length
            if h_ref and half_span and s_mult * h_ref >= half_span:
                continue
            zone_label = _zone_label(s_mult, e_mult, h_ref, half_span)
            key = f"roof_{side_lower}_{i}"
            _add_zone_row(
                panel, grid, row, key,
                surface_display if first else None,
                zone_label, cpe_up, cpe_dn,
            )
            row += 1
            first = False


def build_roof_transverse(panel, grid: QGridLayout) -> None:
    """Populate grid with transverse (depth-clipped) zone rows."""
    _header_row(grid)
    row = 2

    h_ref = depth = None
    if panel.get_geometry_fn is not None:
        try:
            g = panel.get_geometry_fn()
            h_ref = g["h"]
            depth = g["length"]
        except Exception:
            h_ref = depth = None

    if h_ref and depth and depth > 0:
        zones = roof_cpe_zones(h_ref / depth)
    else:
        zones = [(z[0], z[1], z[2], z[3]) for z in TABLE_5_3A_ZONES]

    first = True
    for i, zone_data in enumerate(zones):
        s_mult = zone_data[0]
        e_mult = zone_data[1]
        cpe_up = zone_data[2]
        cpe_dn = zone_data[3]
        # Skip zones whose start exceeds the building depth
        if h_ref and depth and s_mult * h_ref >= depth:
            continue
        zone_label = _zone_label(s_mult, e_mult, h_ref, depth)
        key = f"roof_trans_{i}"
        _add_zone_row(
            panel, grid, row, key,
            "Roof" if first else None,
            zone_label, cpe_up, cpe_dn,
        )
        row += 1
        first = False


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _header_row(grid: QGridLayout) -> None:
    for col, text in enumerate(("Surface", "Distance", "Ka")):
        lbl = QLabel(text)
        lbl.setFont(FONT_BOLD)
        lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(lbl, 0, col)

    # Cp,e spans uplift + downward sub-columns (3, 4)
    grid.addWidget(_span_hdr("Cp,e"), 0, 3, 1, 2)
    # Cfig spans columns (5, 6)
    grid.addWidget(_span_hdr("Cfig"), 0, 5, 1, 2)
    # pnet spans columns (7, 8)
    grid.addWidget(_span_hdr("pnet"), 0, 7, 1, 2)

    # Sub-header row for uplift/downward pairs
    for col, text in zip(
        (3, 4, 5, 6, 7, 8),
        ("uplift", "downward", "uplift", "downward", "uplift", "downward"),
    ):
        sub = QLabel(text)
        sub.setFont(FONT_SMALL)
        sub.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(sub, 1, col)


def _span_hdr(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(FONT_BOLD)
    lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _out_label(color_key: str) -> QLabel:
    lbl = QLabel("--")
    lbl.setFont(FONT_MONO)
    lbl.setStyleSheet(f"color: {COLORS[color_key]};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def _zone_label(
    s_mult: float,
    e_mult: float | None,
    h_ref: float | None,
    ref_dim: float | None,
) -> str:
    """Format a zone label as metres when geometry is available, else multiples of h."""
    if h_ref and ref_dim:
        start_m = s_mult * h_ref
        end_m = ref_dim if e_mult is None else min(e_mult * h_ref, ref_dim)
        return f"{start_m:.1f}-{end_m:.1f}m"
    if e_mult is None:
        return f"{s_mult:.0f}h-end"
    return f"{s_mult:.0f}h-{e_mult:.0f}h"


def _add_zone_row(
    panel,
    grid: QGridLayout,
    row: int,
    key: str,
    surface_label: str | None,
    dist_text: str,
    cpe_up: float,
    cpe_dn: float,
) -> None:
    """Add one zone row to the grid and register all vars/labels on the panel."""
    if surface_label is not None:
        s_lbl = QLabel(surface_label)
        s_lbl.setFont(FONT_MONO)
        grid.addWidget(s_lbl, row, 0)

    d_lbl = QLabel(dist_text)
    d_lbl.setFont(FONT_MONO)
    d_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    grid.addWidget(d_lbl, row, 1)
    panel._dist_labels[f"roof_{key}_dist"] = d_lbl

    ka_var = TextVar("1.0")
    panel._roof_vars[f"{key}_ka"] = ka_var
    grid.addWidget(styled_line_edit(panel, ka_var, width=50), row, 2)

    up_var = TextVar(str(round(cpe_up, 3)))
    panel._roof_vars[f"{key}_cpe_up"] = up_var
    grid.addWidget(styled_line_edit(panel, up_var, width=60), row, 3)

    dn_var = TextVar(str(round(cpe_dn, 3)))
    panel._roof_vars[f"{key}_cpe_dn"] = dn_var
    grid.addWidget(styled_line_edit(panel, dn_var, width=60), row, 4)

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("warning")
        grid.addWidget(lbl, row, 5 + j)
        panel._cfig_labels[f"roof_{key}_{env}"] = lbl

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("success")
        grid.addWidget(lbl, row, 7 + j)
        panel._pnet_labels[f"roof_{key}_{env}"] = lbl

    # Wire changes to panel recalc
    ka_var.changed.connect(lambda *_: panel._schedule_recalc())
    up_var.changed.connect(lambda *_: panel._schedule_recalc())
    dn_var.changed.connect(lambda *_: panel._schedule_recalc())
