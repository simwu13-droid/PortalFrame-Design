"""Walls sub-tab builder for WindSurfacePanel (Qt).

Populates the Walls page with an EXTERNAL wall pressure table containing
windward, leeward, and 4 side-zone rows. Each row registers Ka and Cp,e
TextVar entries in panel._wall_vars, and Cfig/pnet output QLabels in
panel._cfig_labels / panel._pnet_labels.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_MONO, FONT_SMALL
from portal_frame.standards.wind_nzs1170_2 import SIDE_WALL_CPE_ZONES


def _hdr(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(FONT_BOLD)
    lbl.setStyleSheet(
        f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};"
    )
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _sub_hdr(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(FONT_SMALL)
    lbl.setStyleSheet(
        f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};"
    )
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _out_label(color_key: str) -> QLabel:
    lbl = QLabel("--")
    lbl.setFont(FONT_MONO)
    lbl.setStyleSheet(f"color: {COLORS[color_key]};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def build_walls_page(panel, parent: QWidget) -> None:
    """Populate the Walls sub-tab with the External wall table."""
    layout = parent.layout()
    if layout is None:
        return

    title = QLabel("EXTERNAL")
    title.setFont(FONT_BOLD)
    title.setStyleSheet(f"color: {COLORS['fg_dim']};")
    layout.addWidget(title)

    grid = QGridLayout()
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(2)
    layout.addLayout(grid)

    # Header row 0: column headers
    for col, text in enumerate(("Surface", "Distance", "Ka", "Cp,e")):
        grid.addWidget(_hdr(text), 0, col)
    # Cfig spans 2 sub-columns (uplift / downward)
    grid.addWidget(_hdr("Cfig"), 0, 4, 1, 2)
    # pnet spans 2 sub-columns
    grid.addWidget(_hdr("pnet"), 0, 6, 1, 2)

    # Header row 1: sub-column labels under Cfig and pnet
    for col, text in zip((4, 5, 6, 7), ("uplift", "downward", "uplift", "downward")):
        grid.addWidget(_sub_hdr(text), 1, col)

    row = 2
    _add_row(panel, grid, row, "windward", "Windward", "All", 1.0, 0.7)
    row += 1
    _add_row(panel, grid, row, "leeward", "Leeward", "", 1.0, -0.5)
    row += 1

    # Side-wall section header
    side_hdr = QLabel("Side")
    side_hdr.setFont(FONT_BOLD)
    side_hdr.setStyleSheet(f"color: {COLORS['fg']};")
    grid.addWidget(side_hdr, row, 0)
    row += 1

    for i, zone_data in enumerate(SIDE_WALL_CPE_ZONES):
        s_mult = zone_data[0]
        e_mult = zone_data[1]
        cpe = zone_data[2]
        if e_mult is None:
            zone_label = f"{s_mult:.0f}h-end"
        else:
            zone_label = f"{s_mult:.0f}h-{e_mult:.0f}h"
        _add_row(panel, grid, row, f"side_{i}", "", zone_label, 1.0, cpe)
        row += 1

    layout.addStretch(1)


def _add_row(
    panel,
    grid: QGridLayout,
    row: int,
    key: str,
    surface: str,
    dist_text: str,
    default_ka: float,
    default_cpe: float,
) -> None:
    """Add a single wall row: surface label, dist, Ka edit, Cp,e edit, Cfig×2, pnet×2."""
    if surface:
        s_lbl = QLabel(surface)
        s_lbl.setFont(FONT_MONO)
        grid.addWidget(s_lbl, row, 0)

    dist_lbl = QLabel(dist_text)
    dist_lbl.setFont(FONT_MONO)
    dist_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    grid.addWidget(dist_lbl, row, 1)
    panel._dist_labels[f"wall_{key}_dist"] = dist_lbl

    ka_var = TextVar(str(default_ka))
    panel._wall_vars[f"{key}_ka"] = ka_var
    grid.addWidget(styled_line_edit(panel, ka_var, width=50), row, 2)

    cpe_var = TextVar(str(default_cpe))
    panel._wall_vars[f"{key}_cpe"] = cpe_var
    grid.addWidget(styled_line_edit(panel, cpe_var, width=60), row, 3)

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("warning")
        grid.addWidget(lbl, row, 4 + j)
        panel._cfig_labels[f"wall_{key}_{env}"] = lbl

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("success")
        grid.addWidget(lbl, row, 6 + j)
        panel._pnet_labels[f"wall_{key}_{env}"] = lbl

    # Wire changes to panel recalc
    ka_var.changed.connect(lambda *_: panel._schedule_recalc())
    cpe_var.changed.connect(lambda *_: panel._schedule_recalc())
