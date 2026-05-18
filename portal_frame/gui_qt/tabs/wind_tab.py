"""Wind tab — params form + AUTO GENERATE button + WindSurfacePanel."""
from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import Signal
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

    # ---- Public API --------------------------------------------------------

    def set_geometry_provider(self, fn: Callable[[], dict]) -> None:
        self._geom_provider = fn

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
            canopy_left=None,
            canopy_right=None,
            canopy_cpn_table={},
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

    def _on_params_changed(self) -> None:
        self.panel._schedule_recalc()
