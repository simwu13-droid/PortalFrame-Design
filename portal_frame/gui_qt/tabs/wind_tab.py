"""Wind tab — params form + AUTO GENERATE button + WindSurfacePanel."""
from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel
from portal_frame.gui_qt.theme import COLORS, FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledLineEdit
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.standards.wind_nzs1170_2 import get_surface_coefficients
from portal_frame.standards.wind_synthesis import synthesise_wind_cases


class WindTab(QWidget):
    """Wind parameters form + surface coefficient panel."""

    cases_changed = Signal()
    case_selected = Signal(object)  # str or None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._geom_provider: Callable[[], dict] | None = None
        self._canopy_provider: Callable[[], dict] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("WIND PARAMETERS  (NZS 1170.2:2021)")
        header.setFont(FONT_HEADER)
        layout.addWidget(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.qu = LabeledLineEdit("qu (ULS pressure)", default="1.2", unit="kPa")
        self.qs = LabeledLineEdit("qs (SLS pressure)", default="0.9", unit="kPa")
        self.kc_e = LabeledLineEdit("Kc,e (external)", default="0.8")
        self.kc_i = LabeledLineEdit("Kc,i (internal)", default="1.0")
        self.cpi_uplift = LabeledLineEdit("Cp,i (max uplift)", default="0.2")
        self.cpi_downward = LabeledLineEdit("Cp,i (max downward)", default="-0.3")
        self.windward_cpe = LabeledLineEdit("Windward Cp,e", default="0.7")

        for row, w in enumerate([
            self.qu, self.qs, self.kc_e, self.kc_i,
            self.cpi_uplift, self.cpi_downward, self.windward_cpe,
        ]):
            grid.addWidget(w, row, 0)
            w.value_changed.connect(lambda *_: self._on_params_changed())
        layout.addLayout(grid)

        btn_bg = COLORS.get("analyse_btn", COLORS.get("accent", "#569cd6"))
        btn_hover = COLORS.get("analyse_btn_hover", COLORS.get("accent", "#4080b0"))
        self.auto_button = QPushButton("  AUTO GENERATE 8 CASES  ")
        self.auto_button.setStyleSheet(
            f"QPushButton {{ background: {btn_bg};"
            f" color: {COLORS['fg_bright']}; font-weight: bold; padding: 6px 12px; }}"
            f"QPushButton:hover {{ background: {btn_hover}; }}"
        )
        self.auto_button.clicked.connect(self.auto_generate)
        layout.addWidget(self.auto_button)

        panel_header = QLabel("WIND COEFFICIENTS  (Cp,e per surface)")
        panel_header.setFont(FONT_HEADER)
        layout.addWidget(panel_header)

        self.panel = WindSurfacePanel(
            get_geometry_fn=self._panel_geometry,
            get_wind_params_fn=self.get_params,
        )
        self.panel.surface_changed.connect(self.cases_changed.emit)
        self.panel.case_selected.connect(self.case_selected.emit)
        layout.addWidget(self.panel, stretch=1)

        # Build sub-tab page content
        from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
        from portal_frame.gui_qt.dialogs.roof_builders import build_roof_page
        build_walls_page(self.panel, self.panel._sub_tabs["Walls"])
        build_roof_page(self.panel, self.panel._sub_tabs["Roof"])

        # Canopy sub-tab — hidden by default, wrapped in a scroll area so
        # both left+right sections are accessible when both canopies are enabled.
        self._canopy_cpn_vars: dict[str, dict] = {}
        self._canopy_configs: dict[str, object] = {}
        self._canopy_page = self.panel.add_sub_tab("Canopy")
        from PySide6.QtWidgets import QScrollArea, QVBoxLayout as _QVL, QWidget as _QW
        _scroll = QScrollArea()
        _scroll.setWidgetResizable(True)
        _scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        _inner = _QW()
        self._canopy_layout = _QVL(_inner)
        self._canopy_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        _scroll.setWidget(_inner)
        self._canopy_page.layout().addWidget(_scroll)
        self.panel.set_sub_tab_visible("Canopy", False)

    # ---- Public API --------------------------------------------------------

    def set_geometry_provider(self, fn: Callable[[], dict]) -> None:
        self._geom_provider = fn

    def set_canopy_provider(self, fn: Callable[[], dict]) -> None:
        """fn returns {"left": CanopyConfig|None, "right": CanopyConfig|None}."""
        self._canopy_provider = fn

    def get_params(self) -> dict:
        return {
            "qu": self.qu.get(),
            "qs": self.qs.get(),
            "kc_e": self.kc_e.get(),
            "kc_i": self.kc_i.get(),
            "cpi_uplift": self.cpi_uplift.get(),
            "cpi_downward": self.cpi_downward.get(),
        }

    def auto_generate(self) -> None:
        if self._geom_provider is None:
            return
        g = self._geom_provider()
        try:
            ww_cpe = self.windward_cpe.get()
            sd_raw = get_surface_coefficients(
                span=g["span"],
                eave_height=g["eave_height"],
                roof_pitch=g["roof_pitch"],
                building_depth=g.get("building_depth", g["span"]),
                windward_wall_cpe=ww_cpe,
                roof_type=g.get("roof_type", "gable"),
                roof_pitch_2=g.get("roof_pitch_2"),
            )
        except Exception:
            return
        self.panel.populate(sd_raw)
        self.cases_changed.emit()

    def _live_canopy(self, side: str):
        if self._canopy_provider is None:
            return None
        cfg = self._canopy_provider().get(side)
        return cfg if cfg is not None and getattr(cfg, "enabled", False) else None

    def _collect_canopy_cpn_table(self) -> dict:
        """Flatten the per-side Cp,n vars into the format synthesise_wind_cases expects.

        Returns {side: {"normal_up": Ka*Cpn, "normal_dn": Ka*Cpn, "parallel": Ka*Cpn}}
        where each value is already multiplied (Ka × Cp,n), matching the
        _compute_canopy_loads_from_table contract.
        """
        table: dict = {}
        for side, side_vars in self._canopy_cpn_vars.items():
            try:
                table[side] = {
                    "normal_up": (float(side_vars["normal_up_ka"].get() or 1.0)
                                  * float(side_vars["normal_up_cpn"].get() or 0.0)),
                    "normal_dn": (float(side_vars["normal_dn_ka"].get() or 1.0)
                                  * float(side_vars["normal_dn_cpn"].get() or 0.0)),
                    "parallel":  (float(side_vars["parallel_ka"].get() or 1.0)
                                  * float(side_vars["parallel_cpn"].get() or 0.0)),
                }
            except (KeyError, ValueError):
                table[side] = {"normal_up": 0.0, "normal_dn": 0.0, "parallel": 0.0}
        return table

    def get_wind_cases(self) -> list:
        if self._geom_provider is None:
            return []
        g = self._geom_provider()
        geom = PortalFrameGeometry(
            span=g["span"],
            eave_height=g["eave_height"],
            roof_pitch=g["roof_pitch"],
            roof_pitch_2=g.get("roof_pitch_2"),
            bay_spacing=6.0,
            roof_type=g.get("roof_type", "gable"),
        )
        sd = self.panel.get_surface_data()
        # Rebuild surface_data in the nested format synthesise_wind_cases expects
        # (get_surface_data returns a flat dict; synthesise_wind_cases reads
        # surface_data["walls"] and surface_data["roof"])
        surface_data = {
            "walls": {
                "windward_cpe": sd.get("windward_cpe", 0.7),
                "leeward_cpe": sd.get("leeward_cpe", -0.5),
                "side_zones": [],
            },
            "roof": sd.get("roof_uniform", {
                "type": "zones",
                "zones": [],
                "left_uniform": None,
                "right_uniform": None,
            }),
        }
        roof_edits = {c: dict(e) for c, e in self.panel._roof_edits.items()}
        if self.panel._active_case is not None:
            live = {k: v.get() for k, v in self.panel._roof_vars.items()}
            roof_edits.setdefault(self.panel._active_case, {}).update(live)
        return synthesise_wind_cases(
            geometry=geom,
            params=self.get_params(),
            surface_data=surface_data,
            roof_edits=roof_edits,
            active_case=self.panel._active_case,
            building_length=g.get("building_depth", g["span"]),
            roof_type=g.get("roof_type", "gable"),
            canopy_left=self._live_canopy("left"),
            canopy_right=self._live_canopy("right"),
            canopy_cpn_table=self._collect_canopy_cpn_table(),
        )

    # ---- Internal ----------------------------------------------------------

    def _panel_geometry(self) -> dict:
        """Translate host geometry into {h, span, length} for zone-label generation."""
        if self._geom_provider is None:
            return {"h": 0.0, "span": 0.0, "length": 0.0}
        g = self._geom_provider()
        pitch_l = g["roof_pitch"]
        pitch_r = g.get("roof_pitch_2", pitch_l)
        tan_l = math.tan(math.radians(pitch_l))
        tan_r = math.tan(math.radians(pitch_r))
        if g.get("roof_type") == "mono":
            ridge = g["eave_height"] + g["span"] * tan_l
        else:
            apex_x = (g["span"] * tan_r / (tan_l + tan_r)
                      if (tan_l + tan_r) > 0 else g["span"] * 0.5)
            ridge = g["eave_height"] + apex_x * tan_l
        h = 0.5 * (g["eave_height"] + ridge)
        return {
            "h": h,
            "span": g["span"],
            "length": g.get("building_depth", g["span"]),
        }

    # ---- State persistence -------------------------------------------------

    def get_state(self) -> dict:
        """Return a flat dict of every user-input widget value."""
        state: dict = {
            "qu": self.qu.text(),
            "qs": self.qs.text(),
            "kc_e": self.kc_e.text(),
            "kc_i": self.kc_i.text(),
            "cpi_uplift": self.cpi_uplift.text(),
            "cpi_downward": self.cpi_downward.text(),
            "windward_cpe": self.windward_cpe.text(),
            "panel_editor": self.panel.get_editor_state(),
        }
        # Canopy cpn vars per enabled side
        canopy: dict = {}
        for side, side_vars in self._canopy_cpn_vars.items():
            canopy[side] = {
                "normal_up_ka": side_vars["normal_up_ka"].get(),
                "normal_up_cpn": side_vars["normal_up_cpn"].get(),
                "normal_dn_ka": side_vars["normal_dn_ka"].get(),
                "normal_dn_cpn": side_vars["normal_dn_cpn"].get(),
                "parallel_ka": side_vars["parallel_ka"].get(),
                "parallel_cpn": side_vars["parallel_cpn"].get(),
            }
        state["canopy_cpn"] = canopy
        return state

    def set_state(self, state: dict) -> None:
        """Apply a state dict. Unknown keys are silently ignored."""
        if "qu" in state:
            self.qu.set(str(state["qu"]))
        if "qs" in state:
            self.qs.set(str(state["qs"]))
        if "kc_e" in state:
            self.kc_e.set(str(state["kc_e"]))
        if "kc_i" in state:
            self.kc_i.set(str(state["kc_i"]))
        if "cpi_uplift" in state:
            self.cpi_uplift.set(str(state["cpi_uplift"]))
        if "cpi_downward" in state:
            self.cpi_downward.set(str(state["cpi_downward"]))
        if "windward_cpe" in state:
            self.windward_cpe.set(str(state["windward_cpe"]))
        if "panel_editor" in state:
            self.panel.set_editor_state(state["panel_editor"])
        for side, side_state in state.get("canopy_cpn", {}).items():
            side_vars = self._canopy_cpn_vars.get(side, {})
            for key in ("normal_up_ka", "normal_up_cpn",
                        "normal_dn_ka", "normal_dn_cpn",
                        "parallel_ka", "parallel_cpn"):
                if key in side_state and key in side_vars:
                    side_vars[key].set(str(side_state[key]))

    def _on_params_changed(self) -> None:
        self.panel._schedule_recalc()

    # ---- Canopy sub-tab ----------------------------------------------------

    def enable_canopy(self, side: str, cfg) -> None:
        """Register a canopy side; builds its row group. Idempotent for updates."""
        from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QGridLayout

        self._canopy_configs[side] = cfg

        if side in self._canopy_cpn_vars:
            # Already built — just refresh coefficients
            self._refresh_canopy_ratios()
            self._auto_generate_canopy_coeffs(force=True)
            self.panel.set_sub_tab_visible("Canopy", True)
            return

        title = QLabel(f"EXTERNAL — {side.title()} Canopy (NZS §B.4 Table B.9)")
        title.setStyleSheet(f"color: {COLORS['fg_dim']}; font-weight: bold;")
        self._canopy_layout.addWidget(title)

        ratios = QHBoxLayout()
        hc_lbl, wc_lbl, h_lbl = QLabel("--"), QLabel("--"), QLabel("--")
        hch_lbl, hcwc_lbl = QLabel("--"), QLabel("--")
        for lab, val in (("hc:", hc_lbl), ("wc:", wc_lbl), ("h (avg):", h_lbl),
                         ("hc/h:", hch_lbl), ("hc/wc:", hcwc_lbl)):
            l_lbl = QLabel(lab)
            l_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
            ratios.addWidget(l_lbl)
            ratios.addWidget(val)
            ratios.addSpacing(8)
        ratios.addStretch(1)
        self._canopy_layout.addLayout(ratios)

        grid = QGridLayout()
        for col, hdr in enumerate(("Surface", "Ka", "Cp,n", "pnet (kPa)")):
            l_lbl = QLabel(hdr)
            l_lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; font-weight: bold;")
            grid.addWidget(l_lbl, 0, col)

        side_vars: dict = {}
        self._canopy_cpn_vars[side] = side_vars
        side_vars["_ratio_labels"] = {
            "hc": hc_lbl, "wc": wc_lbl, "h": h_lbl,
            "hch": hch_lbl, "hcwc": hcwc_lbl,
        }

        rows = [("normal_up", "W1,W3 uplift"),
                ("normal_dn", "W2,W4 down"),
                ("parallel",  "W5-W8 parallel")]
        for r, (key, label) in enumerate(rows, start=1):
            grid.addWidget(QLabel(label), r, 0)
            ka_v = TextVar("1.0")
            cpn_v = TextVar("0.0")
            side_vars[f"{key}_ka"] = ka_v
            side_vars[f"{key}_cpn"] = cpn_v
            grid.addWidget(styled_line_edit(self, ka_v, width=50), r, 1)
            grid.addWidget(styled_line_edit(self, cpn_v, width=60), r, 2)
            pnet_lbl = QLabel("--")
            pnet_lbl.setStyleSheet(f"color: {COLORS['success']};")
            grid.addWidget(pnet_lbl, r, 3)
            side_vars[f"{key}_pnet_lbl"] = pnet_lbl
            ka_v.changed.connect(lambda *_: self._recalc_canopy())
            cpn_v.changed.connect(lambda *_: self._recalc_canopy())
        self._canopy_layout.addLayout(grid)

        self._refresh_canopy_ratios()
        self._auto_generate_canopy_coeffs(force=True)
        self.panel.set_sub_tab_visible("Canopy", True)

    def disable_canopy(self, side: str) -> None:
        self._canopy_configs.pop(side, None)
        if not self._canopy_configs:
            self.panel.set_sub_tab_visible("Canopy", False)
        self.cases_changed.emit()

    def _refresh_canopy_ratios(self) -> None:
        if self._geom_provider is None:
            return
        h = self._panel_geometry()["h"]
        for side, cfg in self._canopy_configs.items():
            row = self._canopy_cpn_vars.get(side, {})
            labs = row.get("_ratio_labels", {})
            hc = float(getattr(cfg, "attach_height", 0.0))
            wc = float(getattr(cfg, "projection", 0.0))
            if labs.get("hc"):
                labs["hc"].setText(f"{hc:.2f} m")
            if labs.get("wc"):
                labs["wc"].setText(f"{wc:.2f} m")
            if labs.get("h"):
                labs["h"].setText(f"{h:.2f} m")
            if labs.get("hch"):
                labs["hch"].setText(f"{hc/h:.3f}" if h > 0 else "--")
            if labs.get("hcwc"):
                labs["hcwc"].setText(f"{hc/wc:.3f}" if wc > 0 else "--")

    def _auto_generate_canopy_coeffs(self, force: bool = False) -> None:
        try:
            from portal_frame.standards.wind_canopy import attached_canopy_cpn
        except ImportError:
            return
        h = self._panel_geometry()["h"]
        for side, cfg in self._canopy_configs.items():
            if not getattr(cfg, "enabled", False):
                continue
            side_vars = self._canopy_cpn_vars.get(side, {})
            if not side_vars:
                continue
            try:
                cpn_pos, cpn_neg, _ = attached_canopy_cpn(
                    hc=cfg.attach_height, h=h, wc=cfg.projection,
                    canopy_pitch_deg=cfg.pitch_deg, case_type="normal")
                par_pos, _, _ = attached_canopy_cpn(
                    hc=cfg.attach_height, h=h, wc=cfg.projection,
                    canopy_pitch_deg=cfg.pitch_deg, case_type="parallel")
            except Exception:
                continue
            if force or side_vars["normal_up_cpn"].get() in ("0.0", "0"):
                side_vars["normal_up_cpn"].set(f"{cpn_neg:.3f}")
                side_vars["normal_dn_cpn"].set(f"{cpn_pos:.3f}")
                side_vars["parallel_cpn"].set(f"{par_pos:.3f}")
        self._recalc_canopy()

    def _recalc_canopy(self) -> None:
        qu = self.qu.get()
        for side_vars in self._canopy_cpn_vars.values():
            for key in ("normal_up", "normal_dn", "parallel"):
                try:
                    pnet = (float(side_vars[f"{key}_ka"].get())
                            * float(side_vars[f"{key}_cpn"].get())
                            * qu)
                    side_vars[f"{key}_pnet_lbl"].setText(f"{pnet:+.2f}")
                except (ValueError, KeyError):
                    lbl = side_vars.get(f"{key}_pnet_lbl")
                    if lbl:
                        lbl.setText("--")
        self.cases_changed.emit()
