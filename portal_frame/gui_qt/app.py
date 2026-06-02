"""Qt main window.

Tabs: Frame, Wind, Earthquake, Crane (all real widgets), Combos (placeholder).
FrameCanvas on the right shows live geometry + force diagrams.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.shell.canvas_chrome import CanvasChrome
from portal_frame.gui_qt.shell.top_bar import TopBar, TABS
from portal_frame.gui_qt.shell.splitter import RailSplitter
from portal_frame.gui_qt.shell.results_rail import ResultsRail
from portal_frame.gui_qt.shell.member_banner import MemberBanner
from portal_frame.gui_qt.canvas.member_badges import MemberBadges
from portal_frame.gui_qt.widgets.fs.button import FsBtnPrimary
from portal_frame.gui_qt.widgets.fs.tokens import T

from portal_frame.gui_qt.persistence import (
    write_last_session_qt,
    try_restore_qt,
)

from portal_frame.gui_qt import file_io as _file_io
from portal_frame.gui_qt.analysis_runner import (
    build_rail_data,
    build_request,
    run_design_checks,
    run_pynite_analysis,
)
from portal_frame.gui_qt.shell import morph_controller as _morph
from portal_frame.gui_qt.canvas.frame_canvas import FrameCanvas
from portal_frame.gui_qt.tabs.combos_tab import CombosTab
from portal_frame.gui_qt.tabs.crane_tab import CraneTab
from portal_frame.gui_qt.tabs.deflection_limits_tab import DeflectionLimitsTab
from portal_frame.gui_qt.tabs.earthquake_tab import EarthquakeTab
from portal_frame.gui_qt.tabs.frame_tab import FrameTab
from portal_frame.gui_qt.tabs.gravity_tab import GravityTab
from portal_frame.gui_qt.tabs.wind_tab import WindTab
from portal_frame.io.section_library import load_all_sections
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.supports import SupportCondition


TAB_NAMES = ("Frame", "Gravity", "Wind", "Earthquake", "Crane", "Deflection", "Combos")

# Default expanded width (px) of the results rail when toggled back on.
# Matches the splitter's own default so reopening restores the previous layout.
RESULTS_RAIL_DEFAULT_WIDTH = 380
# Minimum width once the expand animation finishes; pinned after the
# animation so the splitter doesn't force a one-frame jump at start.
RESULTS_RAIL_MIN_WIDTH = 280


class PortalFrameQtApp(QMainWindow):
    """Top-level Qt window for the Portal Frame Generator."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Portal Frame Generator")
        self.resize(1400, 900)

        self._sections = load_all_sections()
        self._current_path: str | None = None
        # Re-entrancy guard for the case_selector ↔ chrome bidirectional sync.
        # FsSelect already drops no-op setCurrentIndex calls, but this is
        # defense-in-depth so a future FsSelect change can't trigger a loop.
        self._syncing_case = False

        # Sentinel state — initialized before _build_menu so that signal
        # handlers wired during construction never hit AttributeError.
        self._last_output = None
        self._last_request = None
        self._summary_by_role: dict = {}
        self._highlight_role: str | None = None

        self._build_menu()
        self._build_central()
        self._build_status_bar()
        self._wire_signals()

        # --- Chunk 8: canvas badges + hover banner -----------------------
        # MemberBadges manages WorldAnchoredLabel overlays at each member
        # midpoint.  MemberBanner is a canvas-child overlay shown on hover.
        self.member_badges = MemberBadges(self.canvas)
        self.member_badges.badge_clicked.connect(self._on_badge_clicked)
        self.member_badges.badge_hovered.connect(self._on_badge_hovered)
        self.member_badges.badge_unhovered.connect(self._on_badge_unhovered)
        self.member_banner = MemberBanner(self.canvas)
        self.member_banner.closed.connect(
            lambda: self._set_highlight("")
        )
        # Deferred auto-restore so all tab signals are wired before widgets change.
        # Suppressed if an explicit config is loaded before the event loop fires.
        self._should_auto_restore = True
        QTimer.singleShot(0, self._auto_restore)

    # --- UI construction ------------------------------------------------

    def _build_menu(self) -> None:
        from portal_frame.gui_qt.menu import build_menu
        build_menu(self)

    def _build_central(self) -> None:
        # Construct all the tab widgets (unchanged — they just move into a
        # QStackedWidget instead of QTabWidget pages).
        self.frame_tab = FrameTab(sections=sorted(self._sections.keys()))
        self.gravity_tab = GravityTab()
        self.deflection_tab = DeflectionLimitsTab()
        self.wind_tab = WindTab()
        self.wind_tab.set_geometry_provider(self._geometry_for_wind)
        self.wind_tab.set_canopy_provider(self._canopy_configs)
        self.eq_tab = EarthquakeTab()
        self.crane_tab = CraneTab()
        self.combos_tab = CombosTab()

        # ---- Central widget: vertical (TopBar over Splitter) ----------
        central = QWidget(self)
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.top_bar = TopBar(self)
        self.top_bar.tab_changed.connect(self._on_top_bar_tab_changed)
        self.top_bar.export_clicked.connect(self._on_export_spacegass)
        v.addWidget(self.top_bar)

        # ---- Left rail: QStackedWidget over Analyse button -----------
        self.stack = QStackedWidget()
        # IMPORTANT: order must match TABS = ("Frame","Gravity","Wind",
        # "Earthquake","Crane","Deflection","Combos").
        self.stack.addWidget(self.frame_tab)        # 0 Frame
        self.stack.addWidget(self.gravity_tab)      # 1 Gravity
        self.stack.addWidget(self.wind_tab)         # 2 Wind
        self.stack.addWidget(self.eq_tab)           # 3 Earthquake
        self.stack.addWidget(self.crane_tab)        # 4 Crane
        self.stack.addWidget(self.deflection_tab)   # 5 Deflection
        self.stack.addWidget(self.combos_tab)       # 6 Combos

        left_wrap = QWidget()
        left_wrap.setObjectName("LeftRail")
        left_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        left_wrap.setStyleSheet(
            f"QWidget#LeftRail {{ background: {T['rail']}; }}"
        )
        lw = QVBoxLayout(left_wrap)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.setSpacing(0)
        lw.addWidget(self.stack, 1)

        bottom = QWidget()
        bottom.setStyleSheet(f"border-top: 1px solid {T['rule']};")
        bw = QHBoxLayout(bottom)
        bw.setContentsMargins(14, 14, 14, 14)
        self.analyse_btn = FsBtnPrimary("Analyse")
        self.analyse_btn.clicked.connect(self._on_analyse)
        bw.addWidget(self.analyse_btn, 1)
        lw.addWidget(bottom)

        # Legacy alias — older code paths reference `analyse_button`.
        self.analyse_button = self.analyse_btn

        # ---- Centre: CanvasChrome (Chunk 4) above the canvas viewport.
        center_wrap = QWidget()
        cw = QVBoxLayout(center_wrap)
        cw.setContentsMargins(14, 14, 14, 14)
        cw.setSpacing(10)

        # The QComboBox `case_selector` is retained as a hidden backing store
        # for the load-case state — many helpers (_populate_unfactored_cases,
        # _populate_case_selector, combo-selected, member popout) walk its
        # items/userData/separators. CanvasChrome's FsSelect surfaces the
        # same data visually; chrome and combo stay in sync via
        # _push_cases_to_chrome().
        self.case_selector = QComboBox(center_wrap)
        self.case_selector.setEnabled(False)
        self.case_selector.setVisible(False)

        self.chrome = CanvasChrome(center_wrap)
        self.chrome.load_case_changed.connect(self._on_load_case_changed)
        cw.addWidget(self.chrome)

        self.canvas = FrameCanvas(center_wrap)
        self.chrome.layers_changed.connect(self._on_layers_changed)
        self.chrome.util_changed.connect(self.canvas.set_util_mode)
        self.chrome.results_toggled.connect(self._on_results_toggle)
        # Bug #2: wire new chrome toolbar signals
        self.chrome.fit_requested.connect(self.canvas.fit_to_extents)
        self.chrome.scale_up_requested.connect(self.canvas.scale_up)
        self.chrome.scale_down_requested.connect(self.canvas.scale_down)
        self.chrome.normalize_requested.connect(self.canvas.normalize)
        cw.addWidget(self.canvas, 1)

        # ---- Right: real results rail (Chunk 5) ----------------------
        self.right_rail = ResultsRail()
        self.right_rail.close_requested.connect(self._on_results_toggle)
        self.right_rail.member_highlighted.connect(
            self._on_member_highlighted
        )
        self.right_rail.setMinimumWidth(0)
        self.right_rail.setMaximumWidth(0)   # collapsed by default

        # Back-compat alias: legacy code paths refer to _right_placeholder.
        self._right_placeholder = self.right_rail

        self.splitter = RailSplitter(
            left_wrap, center_wrap, self.right_rail,
        )
        v.addWidget(self.splitter, 1)

        self.setCentralWidget(central)

    def _build_status_bar(self) -> None:
        bar = QStatusBar(self)
        bar.showMessage("Ready")
        self.setStatusBar(bar)

    def _wire_signals(self) -> None:
        self.frame_tab.render_requested.connect(self._on_render)
        self.frame_tab.canopy_toggled.connect(self._on_canopy_toggled)
        self.frame_tab.optimise_requested.connect(self._open_optimiser)
        # Chunk 9: morph animation when roof type toggles gable ↔ mono.
        self.frame_tab.roof_type_changed.connect(self._on_roof_type_morph)
        self.canvas.morph_finished.connect(self._on_morph_finished)
        self._morph_pending = False
        self.canvas.member_double_clicked.connect(self._open_member_popout)
        # analyse_btn.clicked already wired in _build_central — kept the
        # alias `analyse_button` for legacy refs, but DO NOT re-wire it
        # here or _on_analyse fires twice.
        self.case_selector.currentIndexChanged.connect(self._on_case_index_changed)
        self.eq_tab.set_geometry_provider(self._eq_geometry)
        self.eq_tab.set_crane_provider(self.crane_tab.get_inputs)
        self.eq_tab.set_loads_provider(self._eq_loads)
        # Any input that affects results must clear stale diagrams immediately.
        # Wind + crane: clear only — both significantly alter the structural model
        # and the user should click Analyse to see updated results.
        # Gravity / deflection limit changes clear stale results.
        self.gravity_tab.inputs_changed.connect(self._clear_stale_results)
        self.gravity_tab.inputs_changed.connect(self._on_render)
        self.deflection_tab.inputs_changed.connect(self._clear_stale_results)
        self.combos_tab.combo_selected.connect(self._on_combo_selected_in_tab)
        self.wind_tab.cases_changed.connect(self._clear_stale_results)
        # Bug #7: eq changes must also clear stale results explicitly — _on_render
        # does call _clear_stale_results internally, but making it explicit ensures
        # the stale state is set even if _on_render is interrupted by an exception.
        self.eq_tab.inputs_changed.connect(self._clear_stale_results)
        # Fix 3: crane changes rebuild topology (bracket nodes) → re-render immediately.
        self.crane_tab.inputs_changed.connect(self._clear_stale_results)
        self.crane_tab.inputs_changed.connect(self._on_render)
        self.crane_tab.inputs_changed.connect(self.eq_tab.refresh_results)
        # EQ changes: re-render to refresh the case dropdown with E+/E- (when enabled)
        # without running the solver. _on_render internally calls _clear_stale_results,
        # so previous analysis output is correctly invalidated.
        self.eq_tab.inputs_changed.connect(self._on_render)
        # Diagram scale shortcuts: hold m/s/n/d + scroll wheel in the canvas
        # viewport (handled by FrameCanvas.eventFilter via plotter.installEventFilter).
        # scale_up / scale_down / normalize remain available as public canvas API.
        # Auto-render default geometry once the event loop is running.
        QTimer.singleShot(0, self._on_render)

    def _on_top_bar_tab_changed(self, name: str) -> None:
        """Switch the left-rail QStackedWidget page when TopBar tab clicked."""
        try:
            self.stack.setCurrentIndex(TABS.index(name))
        except ValueError:
            pass

    def _eq_geometry(self) -> PortalFrameGeometry:
        i = self.frame_tab.get_inputs()
        return PortalFrameGeometry(
            span=i["span"],
            eave_height=i["eave_height"],
            roof_pitch=i["roof_pitch"],
            roof_pitch_2=i["roof_pitch_2"],
            bay_spacing=i["bay_spacing"],
            roof_type=i.get("roof_type", "gable"),
        )

    def _eq_loads(self) -> dict:
        i = self.gravity_tab.get_inputs()
        return {
            "dead_load_roof": i["dead_load_roof"],
            "dead_load_wall": i["dead_load_wall"],
        }

    def _geometry_for_wind(self) -> dict:
        i = self.frame_tab.get_inputs()
        return {
            "span": i["span"],
            "eave_height": i["eave_height"],
            "roof_pitch": i["roof_pitch"],
            "roof_pitch_2": i["roof_pitch_2"],
            "building_depth": i.get("building_depth", i["span"]),
            "roof_type": i.get("roof_type", "gable"),
        }

    def _canopy_configs(self) -> dict:
        inputs = {**self.frame_tab.get_inputs(), **self.gravity_tab.get_inputs()}
        return {
            "left": inputs.get("canopy_left"),
            "right": inputs.get("canopy_right"),
        }

    def _on_canopy_toggled(self, side: str, enabled: bool) -> None:
        """Show/hide the Wind-tab Canopy sub-tab, update deflection limits, refresh."""
        inputs = {**self.frame_tab.get_inputs(), **self.gravity_tab.get_inputs()}
        cfg = inputs.get(f"canopy_{side}")
        if enabled and cfg is not None:
            self.wind_tab.enable_canopy(side, cfg)
        else:
            self.wind_tab.disable_canopy(side)
        # Show canopy tip section in deflection tab when any side is enabled.
        any_canopy = (
            self.frame_tab.canopy_left.enable_check.isChecked()
            or self.frame_tab.canopy_right.enable_check.isChecked()
        )
        self.deflection_tab.set_canopy_enabled(any_canopy)
        self._clear_stale_results()
        self._on_render()

    # --- Signal handlers ------------------------------------------------

    def _clear_stale_results(self) -> None:
        """Wipe analysis diagrams; keep unfactored cases in the selector.

        NOTE: _last_request is NOT cleared here — it is repopulated by _on_render
        so wind arrows remain available after clearing stale results.
        crane_inputs and eq_force ARE cleared because they require a FEM solve.
        """
        self.canvas.clear_analysis()
        self.canvas.set_crane_inputs(None)
        self.canvas.set_eq_force(0.0)
        # Remove combo items (everything from the first separator onward)
        # but keep the unfactored cases that _populate_unfactored_cases() placed.
        self.case_selector.blockSignals(True)
        i = 0
        while i < self.case_selector.count():
            if self.case_selector.itemData(i) is None:  # separator
                while self.case_selector.count() > i:
                    self.case_selector.removeItem(i)
                break
            i += 1
        self.case_selector.blockSignals(False)
        had_output = self._last_output is not None
        self._last_output = None
        # State-machine: if there was an analysis output, mark RESULTS STALE
        # and re-enable the Analyse button labelled "Re-analyse"; otherwise
        # leave it at the idle "Analyse" baseline.
        self.analyse_btn.setEnabled(True)
        self.analyse_btn.setText("Re-analyse" if had_output else "Analyse")
        self.top_bar.set_status("stale" if had_output else "idle")
        # SpaceGass export stays available — it only needs _last_request.
        # Only CSV export needs analysis output.
        self._export_csv_action.setEnabled(False)
        self.combos_tab.clear_combos()
        self.member_badges.clear()
        self._summary_by_role = {}
        self._highlight_role = None

    def _populate_unfactored_cases(self, load_input) -> None:
        """Populate the case selector with unfactored cases from the current load input.

        Called on every render (no analysis needed). Preserves the current selection
        if the same case name still exists.
        """
        self.case_selector.blockSignals(True)
        prev_key = self.case_selector.currentData()
        self.case_selector.clear()

        # Always-present gravity cases.
        for name, desc in (("G", "Dead Load"), ("Q", "Live Load")):
            self.case_selector.addItem(f"{name} - {desc}", userData=name)

        # Wind cases from the load input.
        for wc in (load_input.wind_cases or []):
            desc = getattr(wc, "description", "")
            label = f"{wc.name} - {desc}"[:50] if desc else wc.name
            self.case_selector.addItem(label, userData=wc.name)

        # EQ cases.
        if load_input.earthquake is not None:
            for name, desc in (("E+", "Earthquake positive"),
                               ("E-", "Earthquake negative")):
                self.case_selector.addItem(f"{name} - {desc}", userData=name)

        # Crane cases.
        if load_input.crane is not None:
            for name, desc in (("Gc", "Crane Dead Load"),
                               ("Qc", "Crane Live Load")):
                self.case_selector.addItem(f"{name} - {desc}", userData=name)
            # Transverse (Hc) combos — one entry per row, same as the Tk version.
            for combo in load_input.crane.transverse_uls:
                if combo.name:
                    self.case_selector.addItem(
                        f"{combo.name} - Crane Transverse ULS", userData=combo.name)
            for combo in load_input.crane.transverse_sls:
                if combo.name:
                    self.case_selector.addItem(
                        f"{combo.name} - Crane Transverse SLS", userData=combo.name)

        self.case_selector.setEnabled(True)

        # Restore previous selection if still valid.
        if prev_key:
            for i in range(self.case_selector.count()):
                if self.case_selector.itemData(i) == prev_key:
                    self.case_selector.setCurrentIndex(i)
                    break

        self.case_selector.blockSignals(False)

        # Signals were blocked during population, so currentIndexChanged didn't
        # fire — the canvas doesn't know what case is active. Explicitly notify
        # it now, so [L] toggle on first launch produces arrows for the default
        # case (G).
        if self.case_selector.count() > 0:
            active = self.case_selector.currentData() or self.case_selector.itemData(0)
            if active:
                self.canvas.set_active_case(active)
        # Push the new list into the chrome selector.
        self._push_cases_to_chrome()

    def _compute_and_set_eq_force(self, req) -> None:
        """Fix 1: Compute EQ F_node from inputs (no FEM) and stash on canvas.

        Called from both _on_render and _on_analyse so EQ arrows are visible
        before any analysis has been run.
        """
        eq = req.load_input.earthquake
        if eq is None:
            self.canvas.set_eq_force(0.0)
            return
        try:
            from types import SimpleNamespace
            from portal_frame.standards.earthquake_nzs1170_5 import (
                calculate_earthquake_forces,
            )
            geom_ns = SimpleNamespace(
                span=req.span,
                eave_height=req.eave_height,
                ridge_height=max(n.y for n in req.topology.nodes.values()),
                bay_spacing=req.bay_spacing,
            )
            result = calculate_earthquake_forces(
                geom_ns,
                dead_load_roof=req.load_input.dead_load_roof,
                dead_load_wall=req.load_input.dead_load_wall,
                eq=eq,
            )
            self.canvas.set_eq_force(result.get("F_node", 0.0))
        except Exception:
            self.canvas.set_eq_force(0.0)

    def _open_optimiser(self) -> None:
        from PySide6.QtWidgets import QDialog, QMessageBox

        from portal_frame.gui_qt.analysis_runner import build_optimiser_inputs
        from portal_frame.gui_qt.dialogs.optimiser_dialog import OptimiserDialog

        try:
            inputs = {
                **self.frame_tab.get_inputs(),
                **self.gravity_tab.get_inputs(),
                **self.deflection_tab.get_inputs(),
            }
            opt_inputs = build_optimiser_inputs(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                roof_type=inputs.get("roof_type", "gable"),
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
                wind_cases=self.wind_tab.get_wind_cases(),
                earthquake=self.eq_tab.get_inputs(),
                crane=self.crane_tab.get_inputs(),
                canopy_left=inputs.get("canopy_left"),
                canopy_right=inputs.get("canopy_right"),
                column_layout=inputs.get("column_layout"),
                rafter_layout=inputs.get("rafter_layout"),
                supports=self._build_supports(inputs),
                sls_apex_ratio_wind=inputs.get("apex_limit_wind", 180),
                sls_apex_ratio_eq=inputs.get("apex_limit_eq", 360),
                sls_drift_ratio_wind=inputs.get("drift_limit_wind", 150),
                sls_drift_ratio_eq=inputs.get("drift_limit_eq", 300),
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Member Optimization", str(exc))
            return

        allow_splits = self.frame_tab.stiffeners_enabled.isChecked()
        held_col = inputs.get("column_layout") if allow_splits else None
        held_raf = inputs.get("rafter_layout") if allow_splits else None

        dlg = OptimiserDialog(
            self,
            inputs=opt_inputs,
            available_sections=list(self._sections.keys()),
            column_base_name=inputs["column_section"],
            rafter_base_name=inputs["rafter_section"],
            held_column_layout=held_col,
            held_rafter_layout=held_raf,
            allow_splits=allow_splits,
        )

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._apply_optimiser_result(
                dlg.optimiser_result, dlg.apply_column, dlg.apply_rafter,
                allow_splits,
            )

    def _apply_optimiser_result(
        self, result, apply_column: bool, apply_rafter: bool,
        allow_splits: bool,
    ) -> None:
        if result is None:
            return
        ft = self.frame_tab
        changed = False
        if apply_column and result.column_layout is not None:
            if allow_splits:
                ft.column_editor.set_layout(result.column_layout)
                changed = True
            elif len(result.column_layout.segments) == 1:
                ft.column_section.set(result.column_layout.segments[0].section_name)
                changed = True
        if apply_rafter and result.rafter_layout is not None:
            if allow_splits:
                ft.rafter_editor.set_layout(result.rafter_layout)
                changed = True
            elif len(result.rafter_layout.segments) == 1:
                ft.rafter_section.set(result.rafter_layout.segments[0].section_name)
                changed = True
        if changed:
            # Cancel the frame_tab debounced render timer started by
            # set_layout / combo.set above — without this, the timer fires
            # ~350 ms after we return and re-runs _on_render, which calls
            # _clear_stale_results() and wipes the analysis output we are
            # about to compute below.
            ft._render_timer.stop()
            self._clear_stale_results()
            self.frame_tab.render_requested.emit()
            # Re-run the analysis automatically so the canvas force/deflection
            # diagrams update to reflect the newly-adopted layout — the
            # optimiser only kept the winning layout, not its AnalysisOutput.
            self._on_analyse()

    def _open_member_popout(self, mid: int) -> None:
        """Open the per-member detail dialog on canvas double-click."""
        from PySide6.QtWidgets import QMessageBox
        from portal_frame.gui_qt.dialogs.member_popout import MemberPopout

        output = getattr(self, "_last_output", None)
        request = getattr(self, "_last_request", None)
        if output is None or request is None:
            QMessageBox.information(
                self, "Member detail",
                "Run analysis first — the detail view needs M/V/N/δ data.")
            return
        if mid not in request.topology.members:
            return
        initial_case = self.case_selector.currentText() or None
        # Use a plain window (non-modal) so the user can open several at once
        # and keep using the main canvas.
        dlg = MemberPopout(self, mid, output, request.topology,
                           initial_case=initial_case)
        dlg.show()

    # --- Gable ↔ mono morph (logic in shell/morph_controller.py) ----------

    def _on_roof_type_morph(self, new_type: str) -> None:
        _morph.on_roof_type_morph(self, new_type)

    def _on_morph_finished(self) -> None:
        _morph.on_morph_finished(self)

    # --- Request-building helpers -----------------------------------------

    def _build_supports(self, inputs: dict) -> SupportCondition:
        return SupportCondition(
            left_base=inputs["left_base"],
            right_base=inputs["right_base"],
            fixity_percent=inputs["fixity_percent"],
            sls_partial_only=inputs["sls_partial_only"],
        )

    def _collect_build_request_kwargs(self, inputs: dict) -> dict:
        """Shared kwargs for build_request() from frame + gravity inputs."""
        kwargs = dict(
            span=inputs["span"],
            eave_height=inputs["eave_height"],
            roof_pitch=inputs["roof_pitch"],
            roof_pitch_2=inputs["roof_pitch_2"],
            roof_type=inputs.get("roof_type", "gable"),
            bay_spacing=inputs["bay_spacing"],
            column_section_name=inputs["column_section"],
            rafter_section_name=inputs["rafter_section"],
            sections=self._sections,
            dead_load_roof=inputs["dead_load_roof"],
            dead_load_wall=inputs["dead_load_wall"],
            live_load_roof=inputs["live_load_roof"],
            wind_cases=self.wind_tab.get_wind_cases(),
            earthquake=self.eq_tab.get_inputs(),
            crane=self.crane_tab.get_inputs(),
            canopy_left=inputs.get("canopy_left"),
            canopy_right=inputs.get("canopy_right"),
            supports=self._build_supports(inputs),
        )
        if "column_layout" in inputs:
            kwargs["column_layout"] = inputs["column_layout"]
            kwargs["rafter_layout"] = inputs["rafter_layout"]
        return kwargs

    def _on_render(self) -> None:
        try:
            inputs = {**self.frame_tab.get_inputs(), **self.gravity_tab.get_inputs()}
            if self._last_output is not None:
                self._clear_stale_results()
            req = build_request(**self._collect_build_request_kwargs(inputs))
            # Stash request BEFORE rendering so wind arrows are available
            # immediately when the user selects a wind case without running analysis.
            self.canvas.set_last_request(req)
            self.canvas.set_crane_inputs(req.load_input.crane)
            self._last_request = req
            # Fix 1: compute EQ force without FEM so arrows are visible pre-analysis.
            self._compute_and_set_eq_force(req)
            self._populate_unfactored_cases(req.load_input)
            self.canvas.set_geometry_inputs(inputs)
            self.canvas.render_topology(req.topology)
            # Show white M-number badges at each member midpoint immediately.
            self._update_pre_analysis_badges(req, inputs.get("roof_type", "gable"))
            self.statusBar().showMessage(
                f"Rendered: span={inputs['span']} m  eave={inputs['eave_height']} m"
            )
        except Exception as e:  # noqa: BLE001
            self.statusBar().showMessage(f"Render failed: {e}")

    def _on_analyse(self) -> None:
        import traceback
        self._clear_stale_results()
        self.analyse_btn.setEnabled(False)
        self.analyse_btn.setText("Analysing…")
        self.top_bar.set_status("analysing")
        try:
            inputs = {
                **self.frame_tab.get_inputs(),
                **self.gravity_tab.get_inputs(),
                **self.deflection_tab.get_inputs(),
            }
            req = build_request(**self._collect_build_request_kwargs(inputs))
            self._last_request = req
            self.canvas.set_geometry_inputs(inputs)
            self.canvas.render_topology(req.topology)
            output = run_pynite_analysis(req)
            run_design_checks(output, req, inputs)
            self.canvas.set_analysis_output(output)
            # Fix 1: use shared helper — no duplication.
            self.canvas.set_last_request(req)
            self.canvas.set_crane_inputs(req.load_input.crane)
            self._compute_and_set_eq_force(req)
            self._last_output = output
            # Populate + animate-open the right results rail.
            self._populate_results_rail(output, req, inputs)
            if self.right_rail.maximumWidth() <= 1:
                self._animate_rail(RESULTS_RAIL_DEFAULT_WIDTH)
                if getattr(self, "chrome", None) is not None:
                    self.chrome.set_results_open(True)
            self._export_spacegass_action.setEnabled(True)
            self._export_csv_action.setEnabled(True)
            self._populate_case_selector(output)
            first_case = next(iter(output.case_results))
            reactions = output.case_results[first_case].reactions
            parts = []
            for nid in sorted(reactions.keys()):
                r = reactions[nid]
                fx = getattr(r, "fx", 0.0)
                fy = getattr(r, "fy", 0.0)
                parts.append(f"N{nid}: FX={fx:+.2f} FY={fy:+.2f} kN")
            self.statusBar().showMessage(
                f"Analysed ({first_case}): " + "  ".join(parts)
            )
            self.analyse_btn.setEnabled(False)
            self.analyse_btn.setText("Analysed ✓")
            self.top_bar.set_status("complete")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.statusBar().showMessage(f"Analyse failed: {e}")
            self.analyse_btn.setEnabled(True)
            self.analyse_btn.setText("Analyse")
            self.top_bar.set_status("idle")

    def _populate_case_selector(self, output) -> None:
        """Add combo cases to the case selector after a successful analysis.

        Unfactored cases are already present from _populate_unfactored_cases()
        called during render. This method appends a separator and the combo items,
        then restores the previous selection.
        """
        self.case_selector.blockSignals(True)
        prev_key = self.case_selector.currentData()

        # Combo cases: show "ULS-1: 1.35G" style with key stored as userData
        if output.combo_results:
            self.case_selector.insertSeparator(self.case_selector.count())
            descs = output.combo_descriptions or {}
            for name in output.combo_results:
                desc = descs.get(name, "")
                label = f"{name}: {desc}" if desc else name
                self.case_selector.addItem(label, userData=name)

        # Envelope cases — show only if the output has the curves.
        _envelope_labels = [
            ("ULS Envelope",           "uls_envelope_curves"),
            ("SLS Envelope",           "sls_envelope_curves"),
            ("SLS Wind Only Envelope", "sls_wind_only_envelope_curves"),
        ]
        has_envelopes = any(
            getattr(output, attr, None) is not None
            for _, attr in _envelope_labels
        )
        if has_envelopes:
            self.case_selector.insertSeparator(self.case_selector.count())
            for label, attr in _envelope_labels:
                if getattr(output, attr, None) is not None:
                    self.case_selector.addItem(label, userData=label)

        # Restore previous selection if still valid; otherwise go to index 0.
        restored = False
        if prev_key:
            for i in range(self.case_selector.count()):
                if self.case_selector.itemData(i) == prev_key:
                    self.case_selector.setCurrentIndex(i)
                    restored = True
                    break
        if not restored:
            self.case_selector.setCurrentIndex(0)

        self.case_selector.setEnabled(True)
        self.case_selector.blockSignals(False)
        self.combos_tab.set_combos(output.combo_descriptions or {})
        # Refresh chrome with combo cases now appended.
        self._push_cases_to_chrome()

    def _on_case_index_changed(self, index: int) -> None:
        key = self.case_selector.itemData(index)
        if key:
            self.canvas.set_active_case(key)
            # Mirror combo-box selection into the chrome selector + description.
            if getattr(self, "chrome", None) is not None and not self._syncing_case:
                self._syncing_case = True
                try:
                    self.chrome.set_load_case(key)
                finally:
                    self._syncing_case = False
                self.chrome.set_description(self._description_for_case(key))

    def _on_load_case_changed(self, key: str) -> None:
        """Chrome selected a new case — find its row in case_selector."""
        if not key:
            return
        for i in range(self.case_selector.count()):
            if self.case_selector.itemData(i) == key:
                if self.case_selector.currentIndex() != i:
                    if not self._syncing_case:
                        self._syncing_case = True
                        try:
                            self.case_selector.setCurrentIndex(i)
                        finally:
                            self._syncing_case = False
                else:
                    # Same index — re-fire the canvas update path explicitly.
                    self.canvas.set_active_case(key)
                self.chrome.set_description(self._description_for_case(key))
                return

    def _description_for_case(self, key: str) -> str:
        """Look up a description to show in the chrome description label.

        Bug #8: only show the description when it carries genuinely different
        information from the selector label (i.e. combo formula text from
        combo_descriptions).  For unfactored cases (G, Q, W1-W8, E+/E-, …)
        return "" so the chrome label stays empty and doesn't duplicate the
        selector text.
        """
        if not key:
            return ""
        out = getattr(self, "_last_output", None)
        if out is not None:
            descs = getattr(out, "combo_descriptions", None) or {}
            if key in descs:
                # e.g. "ULS-1" → "1.35G" — this is distinct from the key.
                return descs[key]
        # No analysis output or key is an unfactored case — return empty so
        # the description label doesn't echo the load-case selector.
        return ""

    def _push_cases_to_chrome(self) -> None:
        """Mirror the case_selector's items into the chrome FsSelect."""
        if getattr(self, "chrome", None) is None:
            return
        options: list[dict] = []
        for i in range(self.case_selector.count()):
            key = self.case_selector.itemData(i)
            if key is None:
                # Separator — skip; FsSelect has no separator concept.
                continue
            label = self.case_selector.itemText(i)
            options.append({"value": key, "label": label, "detail": ""})
        if not options:
            return
        self.chrome.set_load_cases(options)
        current = self.case_selector.currentData()
        if current:
            self.chrome.set_load_case(current)
            self.chrome.set_description(self._description_for_case(current))

    def _on_layers_changed(self, state: dict) -> None:
        """Forward layer state to canvas and update member badge visibility."""
        self.canvas.set_layers(state)
        if getattr(self, "member_badges", None) is not None:
            self.member_badges.set_visible_all(state.get("members", True))

    def _on_results_toggle(self) -> None:
        """Show/hide the right-side results rail (animated)."""
        if getattr(self, "right_rail", None) is None:
            return
        cur = self.right_rail.maximumWidth()
        target = 0 if cur > 1 else RESULTS_RAIL_DEFAULT_WIDTH
        self._animate_rail(target)
        if getattr(self, "chrome", None) is not None:
            self.chrome.set_results_open(target > 0)

    def _animate_rail(self, target_w: int) -> None:
        """Animate the right rail's maximum width to ``target_w``.

        Sets minimumWidth based on direction so the splitter respects the
        collapsed/expanded sizing once the animation finishes.
        """
        if getattr(self, "right_rail", None) is None:
            return
        prev = getattr(self, "_rail_anim", None)
        if prev is not None:
            prev.stop()
            prev.deleteLater()
        a = QPropertyAnimation(self.right_rail, b"maximumWidth", self)
        a.setDuration(250)
        a.setEasingCurve(QEasingCurve.Type.InOutCubic)
        a.setStartValue(self.right_rail.maximumWidth())
        a.setEndValue(target_w)
        if target_w == 0:
            # Collapse: drop the minimum immediately so the splitter
            # can compress the rail as the animation runs.
            self.right_rail.setMinimumWidth(0)
        else:
            # Expand: leave minimumWidth at 0 during the animation and
            # pin it to RESULTS_RAIL_MIN_WIDTH only once the animation
            # finishes — otherwise the splitter forces the rail to the
            # minimum on frame 0, causing a visible jump.
            a.finished.connect(
                lambda: self.right_rail.setMinimumWidth(
                    RESULTS_RAIL_MIN_WIDTH)
            )
        a.start()
        self._rail_anim = a

    def _on_member_highlighted(self, role_id: str) -> None:
        """Receive highlight selection from the right rail (Chunk 5 stub, completed Chunk 8)."""
        self._set_highlight(role_id)

    # --- Chunk 8: badge / highlight helpers -------------------------------

    def _set_highlight(self, role_id: str) -> None:
        """Single point of truth for highlight state.

        Updates the right rail, all canvas badges, and the stored role.
        Passing an empty string clears the highlight.
        """
        self._highlight_role = role_id or None
        # Legacy alias kept so any pre-existing code that reads
        # _highlighted_role_id still works.
        self._highlighted_role_id = self._highlight_role
        if getattr(self, "right_rail", None) is not None:
            self.right_rail.highlight(role_id or "")
        if getattr(self, "member_badges", None) is not None:
            self.member_badges.set_highlight(role_id or "")

    def _on_badge_clicked(self, role_id: str) -> None:
        """Toggle highlight when a canvas badge is clicked."""
        cur = self._highlight_role
        new_id = "" if cur == role_id else role_id
        self._set_highlight(new_id)

    def _on_badge_hovered(self, role_id: str, gx: int, gy: int) -> None:
        """Show the member banner when the cursor enters a badge."""
        s = self._summary_by_role.get(role_id)
        if s is None:
            return
        banner = getattr(self, "member_banner", None)
        if banner is None:
            return
        banner.show_for(role_id, s.role_label, s, x=14, y=14)

    def _on_badge_unhovered(self) -> None:
        """Start the banner hide-soon countdown on badge mouse-leave."""
        banner = getattr(self, "member_banner", None)
        if banner is not None:
            banner.hide_soon()

    def _populate_results_rail(self, output, req, inputs) -> None:
        """Push analysis results to the rail and badge overlays."""
        try:
            aggs, envelope_pills, sls = build_rail_data(output, req, inputs)
            self.right_rail.set_output(aggs, envelope_pills, sls, stale=False)

            badge_aggs = [s for s in aggs if not s.is_header]
            midpoints: dict[str, tuple[float, float]] = {}
            for s in badge_aggs:
                if not s.sub_checks:
                    continue
                try:
                    sc = s.sub_checks[0]
                    m = req.topology.members[sc.member_id]
                    ns = req.topology.nodes
                    midpoints[s.role_id] = (
                        0.5 * (ns[m.node_start].x + ns[m.node_end].x),
                        0.5 * (ns[m.node_start].y + ns[m.node_end].y),
                    )
                except (KeyError, AttributeError):
                    pass
            self.member_badges.set_summaries(badge_aggs, midpoints)
            self.member_badges.set_visible_all(
                self.chrome.layer_state().get("members", True))
            self._summary_by_role = {s.role_id: s for s in aggs}

        except (KeyError, AttributeError, ValueError, TypeError) as exc:
            print(f"[results-rail] populate failed: {exc!r}", file=sys.stderr)
            try:
                self.right_rail.set_output([], [], [], stale=False)
            except Exception:
                pass

    def _update_pre_analysis_badges(self, req, roof_type: str = "gable") -> None:
        """Show white M-number badges at each member midpoint (pre-analysis).

        Mirrors the role-classification order used by compute_member_aggregations
        so M1-Mn labels stay consistent between pre- and post-analysis states.
        Called at the end of every _on_render so badges appear immediately after
        the topology is drawn, before the user runs analysis.
        """
        if getattr(self, "member_badges", None) is None:
            return
        from portal_frame.gui_qt.analysis_runner import LogicalMemberSummary  # noqa: F401

        topo = req.topology
        ns = topo.nodes

        apex_nid = max(ns, key=lambda nid: ns[nid].y)
        apex_x = ns[apex_nid].x

        def _x_mid(m):
            return 0.5 * (ns[m.node_start].x + ns[m.node_end].x)

        def _y_mid(m):
            return 0.5 * (ns[m.node_start].y + ns[m.node_end].y)

        def _is_col(m): return (m.role or "").startswith("col")
        def _is_raf(m): return (m.role or "").startswith("raf")
        def _side(m): return "L" if _x_mid(m) < apex_x else "R"

        roles = [("col", "L"), ("raf", "L")]
        if roof_type != "mono":
            roles.append(("raf", "R"))
        roles.append(("col", "R"))

        midpoints: dict[str, tuple[float, float]] = {}
        seq = 1
        for role_type, side in roles:
            pred = _is_col if role_type == "col" else _is_raf
            members_in_role = sorted(
                [m for m in topo.members.values() if pred(m) and _side(m) == side],
                key=lambda m: m.id,
            )
            for m in members_in_role:
                midpoints[f"M{seq}"] = (_x_mid(m), _y_mid(m))
                seq += 1

        self.member_badges.set_placeholder_badges(midpoints)
        members_visible = self.chrome.layer_state().get("members", True)
        self.member_badges.set_visible_all(members_visible)

    def _on_combo_selected_in_tab(self, name: str) -> None:
        idx = self.case_selector.findText(name, Qt.MatchFlag.MatchStartsWith)
        if idx >= 0:
            self.case_selector.setCurrentIndex(idx)

    # --- File menu handlers (logic in gui_qt/file_io.py) ----------------

    def _on_open(self) -> None:               _file_io.on_open(self)
    def _on_save_as(self) -> None:            _file_io.on_save_as(self)
    def _on_save(self) -> None:               _file_io.on_save(self)
    def _open_recent(self, path: str) -> None: _file_io.open_recent(self, path)
    def _on_export_spacegass(self) -> None:   _file_io.on_export_spacegass(self)
    def _on_export_csv(self) -> None:         _file_io.on_export_csv(self)
    def _refresh_recent_menu(self) -> None:   _file_io.refresh_recent_menu(self)

    # --- Lifecycle ------------------------------------------------------

    def _auto_restore(self) -> None:
        """Restore last session — only if no explicit config was loaded first."""
        if self._should_auto_restore:
            try_restore_qt(self)
        # Sync deflection-tab canopy section with whatever canopy state was restored.
        any_canopy = (
            self.frame_tab.canopy_left.enable_check.isChecked()
            or self.frame_tab.canopy_right.enable_check.isChecked()
        )
        self.deflection_tab.set_canopy_enabled(any_canopy)

    def closeEvent(self, event):  # noqa: N802
        write_last_session_qt(self)
        try:
            self.canvas.plotter.close()
        except Exception:
            pass
        super().closeEvent(event)


def main() -> int:
    """Entry point used by portal_frame.run_gui_qt."""
    from portal_frame.gui_qt.theme import QSS_MAIN

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(QSS_MAIN)
    window = PortalFrameQtApp()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
