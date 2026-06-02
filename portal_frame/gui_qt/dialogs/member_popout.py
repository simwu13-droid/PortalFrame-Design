"""Per-member detail popout — Qt port of gui/member_popout.py.

Opens when the user double-clicks a member on the FrameCanvas. Shows the
M/V/N/δ diagram for one member × one case, with a hover crosshair and a
Point-of-Interest table.

Uses matplotlib (already in the dependency tree via pyvista) embedded via
FigureCanvasQTAgg so we get free mouse-motion events for the crosshair.
"""
from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from portal_frame.analysis.station_interp import (
    STATION_FIELDS,
    interpolate_station,
)


DIAGRAM_TYPES = ["M", "V", "N", "δ"]
DIAGRAM_ATTRS = {"M": "moment", "V": "shear", "N": "axial", "δ": "dy_local"}
DIAGRAM_UNITS = {"M": "kNm", "V": "kN", "N": "kN", "δ": "mm"}

# Chart colours — match the rest of the Qt dark theme.
_BG = "#1e1e1e"
_FG = "#dcdcdc"
_FG_DIM = "#808080"
_GRID = "#3e3e42"
_CURVE_MAIN = "#e06c75"   # same red-pink as the in-canvas moment diagram
_CURVE_ALT = "#abb2bf"


class MemberPopout(QDialog):
    """One member × one case × one diagram type, plus a POI table."""

    def __init__(
        self,
        parent: QWidget | None,
        mid: int,
        analysis_output: Any,
        topology: Any,
        initial_case: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.Window)
        self.resize(840, 640)

        self._mid = mid
        self._out = analysis_output
        self._topology = topology
        self._member = topology.members[mid]
        self._length = self._compute_length()
        self._chart_geom: dict | None = None
        self._hover_artists: list = []
        self._case_display_to_name: dict[str, str] = {}
        self._member_id_list: list[int] = []

        self._set_title()
        self._build_ui()
        self._refresh_member_list()
        self._refresh_case_list(initial_case)
        self._on_case_changed()

    # ── UI construction ─────────────────────────────────────────────────

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.addWidget(QLabel("Member"))
        self._member_combo = QComboBox()
        self._member_combo.setMinimumWidth(220)
        self._member_combo.currentIndexChanged.connect(self._on_member_changed)
        top.addWidget(self._member_combo)
        top.addStretch(1)
        top.addWidget(QLabel("Load Case"))
        self._case_combo = QComboBox()
        self._case_combo.setMinimumWidth(220)
        self._case_combo.currentIndexChanged.connect(self._on_case_changed)
        top.addWidget(self._case_combo)
        top.addSpacing(12)
        top.addWidget(QLabel("Diagram"))
        self._dtype_combo = QComboBox()
        self._dtype_combo.addItems(DIAGRAM_TYPES)
        self._dtype_combo.currentIndexChanged.connect(self._redraw_chart)
        top.addWidget(self._dtype_combo)
        outer.addLayout(top)

        self._fig = Figure(figsize=(7, 4), facecolor=_BG)
        self._ax = self._fig.add_subplot(111)
        self._chart = FigureCanvasQTAgg(self._fig)
        self._chart.setMinimumHeight(320)
        self._chart.mpl_connect("motion_notify_event", self._on_chart_motion)
        self._chart.mpl_connect("axes_leave_event", self._clear_hover)
        outer.addWidget(self._chart, stretch=1)

        poi_row = QHBoxLayout()
        poi_row.addWidget(QLabel("Point of interest"))
        self._poi_edit = QLineEdit()
        self._poi_edit.setPlaceholderText("e.g. 1, 2, 3")
        self._poi_edit.setMaximumWidth(220)
        self._poi_edit.editingFinished.connect(self._refresh_table)
        poi_row.addWidget(self._poi_edit)
        poi_row.addWidget(QLabel("m"))
        poi_row.addStretch(1)
        outer.addLayout(poi_row)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels([
            "Position (m)", "Moment (kNm)", "Shear (kN)",
            "Axial (kN)", "Deflection (mm)",
        ])
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(self._table.EditTrigger.NoEditTriggers)
        self._table.setMaximumHeight(180)
        outer.addWidget(self._table)

    # ── helpers ─────────────────────────────────────────────────────────

    def _set_title(self) -> None:
        section_name = self._topology.section_assignments.get(
            self._member.section_id, str(self._mid))
        self.setWindowTitle(
            f"Member {self._mid} — {section_name} (L={self._length:.2f} m)")

    def _compute_length(self) -> float:
        ns = self._topology.nodes[self._member.node_start]
        ne = self._topology.nodes[self._member.node_end]
        return ((ne.x - ns.x) ** 2 + (ne.y - ns.y) ** 2) ** 0.5

    def _refresh_member_list(self) -> None:
        self._member_combo.blockSignals(True)
        self._member_combo.clear()
        self._member_id_list = []
        selected_idx = 0
        for i, mid in enumerate(sorted(self._topology.members.keys())):
            mem = self._topology.members[mid]
            ns = self._topology.nodes[mem.node_start]
            ne = self._topology.nodes[mem.node_end]
            L = ((ne.x - ns.x) ** 2 + (ne.y - ns.y) ** 2) ** 0.5
            section = self._topology.section_assignments.get(mem.section_id, str(mid))
            self._member_combo.addItem(f"Member {mid} — {section} ({L:.2f} m)")
            self._member_id_list.append(mid)
            if mid == self._mid:
                selected_idx = i
        self._member_combo.setCurrentIndex(selected_idx)
        self._member_combo.blockSignals(False)

    def _refresh_case_list(self, initial_case: str | None) -> None:
        self._case_combo.blockSignals(True)
        self._case_combo.clear()
        self._case_display_to_name = {}

        # Single cases first (G, Q, W1, W2, …) then combos (ULS-1, SLS-1, …).
        for name in self._out.case_results.keys():
            self._case_combo.addItem(name)
            self._case_display_to_name[name] = name
        combo_names = sorted(
            self._out.combo_results.keys(),
            key=lambda n: (0 if n.startswith("ULS") else 1, self._combo_num(n)))
        for name in combo_names:
            desc = (self._out.combo_descriptions or {}).get(name, "")
            display = f"{name}: {desc}" if desc else name
            self._case_combo.addItem(display)
            self._case_display_to_name[display] = name
        for label in ("ULS Envelope", "SLS Envelope", "SLS Wind Only Envelope"):
            attr = label.lower().replace(" ", "_") + "_curves"
            if getattr(self._out, attr, None) is not None:
                self._case_combo.addItem(label)
                self._case_display_to_name[label] = label

        if initial_case:
            for display, name in self._case_display_to_name.items():
                if name == initial_case:
                    self._case_combo.setCurrentText(display)
                    break
        self._case_combo.blockSignals(False)

    @staticmethod
    def _combo_num(name: str) -> int:
        try:
            return int(name.split("-")[1])
        except (IndexError, ValueError):
            return 0

    def _current_case_name(self) -> str:
        display = self._case_combo.currentText()
        return self._case_display_to_name.get(display, display)

    # ── callbacks ───────────────────────────────────────────────────────

    def _on_member_changed(self) -> None:
        idx = self._member_combo.currentIndex()
        if idx < 0 or idx >= len(self._member_id_list):
            return
        self._mid = self._member_id_list[idx]
        self._member = self._topology.members[self._mid]
        self._length = self._compute_length()
        self._set_title()
        self._on_case_changed()

    def _on_case_changed(self) -> None:
        self._redraw_chart()
        self._refresh_table()

    # ── chart ───────────────────────────────────────────────────────────

    def _redraw_chart(self) -> None:
        self._hover_artists = []
        ax = self._ax
        ax.clear()
        ax.set_facecolor(_BG)
        for spine in ax.spines.values():
            spine.set_color(_FG_DIM)
        ax.tick_params(colors=_FG_DIM, labelcolor=_FG)
        ax.grid(True, color=_GRID, linewidth=0.5, linestyle="--")

        case_name = self._current_case_name()
        dtype = self._dtype_combo.currentText()
        attr = DIAGRAM_ATTRS.get(dtype, "moment")
        unit = DIAGRAM_UNITS.get(dtype, "")

        curves = self._get_curves(case_name, attr)
        if not curves:
            ax.text(0.5, 0.5, "No data for this case",
                    ha="center", va="center", color=_FG_DIM,
                    transform=ax.transAxes)
            ax.set_xlim(0, max(self._length, 0.1))
            self._chart_geom = None
            self._chart.draw_idle()
            return

        L = max(self._length, 1e-6)
        colors = [_CURVE_MAIN, _CURVE_ALT]
        cached_curves: list[list[tuple[float, float]]] = []
        for i, pts in enumerate(curves):
            pts_sorted = sorted(pts, key=lambda p: p[0])
            xs = [p[0] for p in pts_sorted]
            ys = [p[1] for p in pts_sorted]
            ax.plot(xs, ys, color=colors[i % len(colors)], linewidth=2)
            cached_curves.append(pts_sorted)

        ax.axhline(0, color=_FG_DIM, linewidth=1, linestyle="--")
        ax.set_xlim(0, L)
        ax.set_xlabel(f"Position (m)   — L = {L:.2f} m", color=_FG)
        ax.set_ylabel(f"{dtype} ({unit})", color=_FG)
        # Match the Tk popout / engineering convention: positive moment plots
        # downward (on the tension side of the member). Apply to all four
        # diagram types so the popout is internally consistent.
        ax.invert_yaxis()

        self._fig.tight_layout()
        self._chart.draw_idle()
        self._chart_geom = {"L": L, "curves": cached_curves,
                            "dtype": dtype, "unit": unit}

    def _get_curves(self, case_name: str, attr: str) -> list[list[tuple[float, float]]]:
        """Return [[(x, v), …]] — one list for cases, two for envelopes (max, min)."""
        envelope_map = {
            "ULS Envelope": self._out.uls_envelope_curves,
            "SLS Envelope": self._out.sls_envelope_curves,
            "SLS Wind Only Envelope": self._out.sls_wind_only_envelope_curves,
        }
        if case_name in envelope_map:
            env = envelope_map[case_name]
            if env is None:
                return []
            env_max, env_min = env
            curves: list[list[tuple[float, float]]] = []
            for cr in (env_max, env_min):
                mem_result = cr.members.get(self._mid)
                if mem_result is None:
                    continue
                curves.append([(s.position, getattr(s, attr))
                               for s in mem_result.stations])
            return curves
        cr = (self._out.case_results.get(case_name) or
              self._out.combo_results.get(case_name))
        if cr is None:
            return []
        mem_result = cr.members.get(self._mid)
        if mem_result is None:
            return []
        return [[(s.position, getattr(s, attr)) for s in mem_result.stations]]

    # ── hover crosshair ─────────────────────────────────────────────────

    def _clear_hover(self, _event=None) -> None:
        for a in self._hover_artists:
            try:
                a.remove()
            except (ValueError, AttributeError):
                pass
        self._hover_artists = []
        self._chart.draw_idle()

    def _on_chart_motion(self, event) -> None:
        if event.inaxes is not self._ax or self._chart_geom is None:
            return
        L = self._chart_geom["L"]
        if event.xdata is None:
            return
        x = max(0.0, min(L, float(event.xdata)))

        self._clear_hover()
        # Vertical line at the cursor's x position.
        self._hover_artists.append(
            self._ax.axvline(x, color=_FG_DIM, linewidth=1, linestyle=":"))

        curves = self._chart_geom["curves"]
        dtype = self._chart_geom["dtype"]
        unit = self._chart_geom["unit"]
        vals = [_interp_xy(pts, x) for pts in curves]

        # Annotation showing the value(s) at x.
        if len(vals) >= 2:
            label = (f"{dtype}: max={vals[0]:.2f}  min={vals[1]:.2f} {unit}\n"
                     f"x = {x:.3f} m")
        else:
            label = f"{dtype} = {vals[0]:.2f} {unit}\nx = {x:.3f} m"
        # Flip label to the left when cursor is near the right edge so the
        # annotation stays within the axes bounds.
        near_right = (x / max(L, 1e-6)) > 0.65
        x_offset = -8 if near_right else 8
        h_align = "right" if near_right else "left"
        ann = self._ax.annotate(
            label,
            xy=(x, vals[0]), xycoords="data",
            xytext=(x_offset, 12), textcoords="offset points",
            ha=h_align, color=_FG, fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor=_BG,
                      edgecolor=_FG_DIM, alpha=0.85),
        )
        self._hover_artists.append(ann)

        # Dots at each curve value.
        for v, col in zip(vals, (_CURVE_MAIN, _CURVE_ALT)):
            dot = self._ax.plot(x, v, "o", markersize=6, color=col,
                                markeredgecolor=_FG)[0]
            self._hover_artists.append(dot)

        self._chart.draw_idle()

    # ── POI table ───────────────────────────────────────────────────────

    def _parse_poi(self) -> list[float]:
        raw = self._poi_edit.text()
        out: list[float] = []
        for token in re.split(r"[\s,]+", raw.strip()):
            if not token:
                continue
            try:
                v = float(token)
            except ValueError:
                continue
            if 0.0 <= v <= self._length:
                out.append(v)
        return out

    def _refresh_table(self) -> None:
        self._table.setRowCount(0)
        pois = self._parse_poi()
        if not pois:
            return
        case_name = self._current_case_name()
        stations, env = self._get_stations_for_case(case_name)

        for x in pois:
            if env is not None:
                env_max, env_min = env
                max_mem = env_max.members.get(self._mid)
                min_mem = env_min.members.get(self._mid)
                if max_mem is None or min_mem is None:
                    continue
                max_vals = interpolate_station(max_mem.stations, x)
                min_vals = interpolate_station(min_mem.stations, x)
                vals = {
                    f: max_vals[f] if abs(max_vals[f]) >= abs(min_vals[f]) else min_vals[f]
                    for f in STATION_FIELDS
                }
            elif stations is not None:
                vals = interpolate_station(stations, x)
            else:
                continue
            r = self._table.rowCount()
            self._table.insertRow(r)
            for col, text in enumerate([
                f"{x:.2f}",
                f"{vals['moment']:.2f}",
                f"{vals['shear']:.2f}",
                f"{vals['axial']:.2f}",
                f"{vals['dy_local']:.2f}",
            ]):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._table.setItem(r, col, item)

    def _get_stations_for_case(self, case_name: str):
        envelope_map = {
            "ULS Envelope": self._out.uls_envelope_curves,
            "SLS Envelope": self._out.sls_envelope_curves,
            "SLS Wind Only Envelope": self._out.sls_wind_only_envelope_curves,
        }
        if case_name in envelope_map:
            return None, envelope_map[case_name]
        cr = (self._out.case_results.get(case_name) or
              self._out.combo_results.get(case_name))
        if cr is None:
            return None, None
        mem_result = cr.members.get(self._mid)
        if mem_result is None:
            return None, None
        return mem_result.stations, None


def _interp_xy(pts: list[tuple[float, float]], x: float) -> float:
    if not pts:
        return 0.0
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (xa, va), (xb, vb) in zip(pts, pts[1:]):
        if xa <= x <= xb:
            t = (x - xa) / (xb - xa) if xb > xa else 0.0
            return va + t * (vb - va)
    return 0.0
