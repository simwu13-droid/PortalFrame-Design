"""FrameCanvas — Qt widget hosting the pyvistaqt 2D frame viewport.

Wraps QtInteractor with:
- Parallel projection + view_xy (2D drawing plane)
- Themed background colour
- render_topology(topology) public API
- Automatic node-coordinate WorldAnchoredLabels at base/eave/apex
- set_geometry_inputs(inputs) — stores geometry dict, redraws dimensions
- set_analysis_output(output, case_name) — stores analysis, redraws diagrams
- clear() to wipe everything

The floating HUD overlay was removed in Chunk 4 of the Qt UI redesign — its
state (active_diagram_types, amplitudes, reactions_visible, dim_visible,
nodes_visible, uls_visible, sls_visible, load_arrows_visible) now lives as
plain attributes on the canvas. Data flow is one-way: CanvasChrome (and the
app) drive the canvas via slots (set_layers, set_util_mode,
set_load_arrows_visible, set_reactions_visible, set_load_case, scale_up,
scale_down, normalize_amplitudes). The canvas does NOT emit any chrome-state
signals back — chrome holds the authoritative widget state.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Property, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget
from pyvistaqt import QtInteractor

from portal_frame.analysis.results import AnalysisOutput, CaseResult
from portal_frame.gui_qt.canvas.deflection import clear_deflection, draw_deflection
from portal_frame.gui_qt.canvas.dimensions import (
    clear_dimensions,
    draw_dimensions,
)
from portal_frame.gui_qt.canvas.force_diagrams import (
    clear_force_diagram,
    draw_force_diagram,
)
from portal_frame.gui_qt.canvas.frame_render import (
    FRAME_ACTOR_PREFIX,
    NODE_ACTOR,
    SUPPORT_ACTOR_PREFIX,
    render_frame,
)
from portal_frame.gui_qt.canvas.load_arrows import (
    ARROW_ACTOR_PREFIX,
    ARROW_LABEL_PREFIX,
    BASELINE_ACTOR_PREFIX,
    LabelSpec,
    build_canopy_wind_arrows_grouped,
    build_canopy_wind_labels,
    build_crane_arrows,
    build_crane_labels,
    build_crane_transverse_arrows,
    build_crane_transverse_labels,
    build_eq_arrows,
    build_eq_labels,
    build_gravity_arrows_grouped,
    build_gravity_labels,
    build_wind_arrows_grouped,
    build_wind_labels,
    clear_arrow_labels,
    clear_arrows,
    clear_baselines,
    render_arrow_labels,
    render_arrows,
    render_baselines,
    set_load_scale,
)
from portal_frame.gui_qt.canvas.reactions import (
    clear_reaction_labels,
    clear_reactions,
    render_reactions,
)
from portal_frame.gui_qt.canvas.sls_overlay import apply_sls_overlay, clear_sls_overlay
from portal_frame.gui_qt.canvas.uls_overlay import apply_uls_overlay, clear_uls_overlay
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


DIAGRAM_TYPES: tuple[str, ...] = ("M", "V", "N", "d")

_AMPLITUDE_STEP_UP = 1.5
_AMPLITUDE_STEP_DOWN = 1.0 / 1.5
_AMPLITUDE_MIN = 0.01
_AMPLITUDE_MAX = 100.0


class FrameCanvas(QWidget):
    """Qt widget containing the portal frame 2D viewport."""

    # Emitted when the user double-clicks a member line on the canvas.
    member_double_clicked = Signal(int)

    # --- Morph animation signals -----------------------------------------
    morphT_changed = Signal(float)
    morph_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.plotter = QtInteractor(self)
        # Prevent VTK from briefly showing its own standalone native window
        # before Qt embeds it — a known Windows/VTK 9.x flash on startup.
        self.plotter.render_window.ShowWindowOff()
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background(COLORS["canvas_bg"])
        # Show X/Y orientation axes widget in the bottom-left corner.
        # In view_xy mode: X = right (red), Y = up (green).
        self.plotter.show_axes()
        layout.addWidget(self.plotter)

        # --- Canvas display state (migrated from the deleted HUD widget) ----
        self.dim_visible: bool = True
        self.nodes_visible: bool = True
        self.uls_visible: bool = False
        self.sls_visible: bool = False
        self.load_arrows_visible: bool = False
        self.reactions_visible: bool = False
        # Multiple simultaneous diagram types (M / V / N / d).
        self.active_diagram_types: set[str] = set()
        self.amplitudes: dict[str, float] = {t: 1.0 for t in DIAGRAM_TYPES}

        self._held_key: str | None = None
        self._load_scale: float = 1.0   # `l` + scroll load-arrow length multiplier
        self.plotter.installEventFilter(self)
        # Focus-follows-mouse: the eventFilter grabs keyboard focus when the
        # cursor enters the canvas, so the m/s/n/d/l + scroll shortcuts work
        # on hover without the user having to click the canvas first.
        self.plotter.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Debounce load-arrow rescale (l + scroll) so fast scrolling settles
        # before the arrows are rebuilt.
        self._load_redraw_timer = QTimer(self)
        self._load_redraw_timer.setSingleShot(True)
        self._load_redraw_timer.setInterval(40)
        self._load_redraw_timer.timeout.connect(self._redraw_load_arrows)

        # Debounce rapid amplitude-change events. Rapid scroll events
        # accumulate amplitude changes; we redraw after a short idle interval.
        # 40 ms coalesces a scroll burst yet still updates live while the user
        # keeps scrolling (the redraw itself is now a single batched render).
        self._scale_redraw_timer = QTimer(self)
        self._scale_redraw_timer.setSingleShot(True)
        self._scale_redraw_timer.setInterval(40)
        self._scale_redraw_timer.timeout.connect(self._redraw_force_diagram)

        self._node_labels: list[WorldAnchoredLabel] = []
        self._dim_labels: list = []
        self._fd_labels: list = []
        self._defl_labels: list = []
        self._uls_labels: list = []
        self._sls_labels: list = []
        self._load_arrow_names: list[str] = []
        self._load_labels: list = []
        self._baseline_names: list[str] = []
        self._reaction_labels: list = []
        self._geometry_inputs: dict = {}
        self._topology: FrameTopology | None = None
        self._analysis_output: AnalysisOutput | None = None
        self._active_case: str | None = None
        self._last_request = None          # AnalysisRequest — stashed for arrow lookup
        self._crane_inputs = None          # CraneInputs — stashed for crane arrows
        self._eq_force_kn: float = 0.0    # F_node per eave node — stashed from analyse

    # Held-key + scroll scales a diagram type (Tk SCALE_KEYMAP parity:
    # m=Moment, s=Shear, n=Axial, d=Deflection). 'l' is handled separately
    # for the load-arrow length.
    _DIAGRAM_SCALE_KEYS: dict[str, str] = {"m": "M", "s": "V", "n": "N", "d": "d"}

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 — Qt API
        """Track held keys on the plotter; intercept wheel+held-key for scaling."""
        from PySide6.QtCore import QEvent
        if obj is self.plotter:
            t = event.type()
            if t == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
                mid = self._pick_member_at(event.position().x(), event.position().y())
                if mid is not None:
                    self.member_double_clicked.emit(mid)
                    return True
            if t == QEvent.Type.Enter:
                # Grab keyboard focus on hover so shortcuts work without a click.
                self.plotter.setFocus()
            elif t == QEvent.Type.Leave:
                # End the held-key gesture when the cursor leaves the canvas
                # (a KeyRelease may not arrive if focus moved away).
                self._held_key = None
            elif t == QEvent.Type.KeyPress and not event.isAutoRepeat():
                self._held_key = event.text().lower()
            elif t == QEvent.Type.KeyRelease and not event.isAutoRepeat():
                self._held_key = None
            elif t == QEvent.Type.Wheel and self._held_key is not None:
                delta = event.angleDelta().y()
                # +25% per wheel tick (half the previous 1.5x step).
                factor = 1.25 if delta > 0 else (1.0 / 1.25)
                # 'l' + scroll scales the load arrows.
                if self._held_key == 'l':
                    self._load_scale = max(0.1, min(10.0, self._load_scale * factor))
                    set_load_scale(self._load_scale)
                    # Live arrow update now; full redraw (labels) on settle.
                    self._redraw_load_arrows(quick=True)
                    self._load_redraw_timer.start()
                    return True  # consume — don't zoom camera
                # m/s/n/d + scroll scales the corresponding force diagram.
                if self._held_key in self._DIAGRAM_SCALE_KEYS:
                    dtype = self._DIAGRAM_SCALE_KEYS[self._held_key]
                    self.scale_type(dtype, factor)
                    return True  # consume — don't zoom camera
        return False

    # --- Amplitude / diagram scaling API (formerly on Hud) ---------------

    def scale_type(self, dtype: str, factor: float) -> None:
        """Scale a specific diagram type's amplitude (used by held-key+scroll)."""
        if dtype not in self.amplitudes:
            return
        new = self.amplitudes[dtype] * factor
        new = max(_AMPLITUDE_MIN, min(_AMPLITUDE_MAX, new))
        self.amplitudes[dtype] = new
        # Live curve update + debounced full redraw with labels.
        self._redraw_force_diagram(quick=True)
        self._scale_redraw_timer.start()

    def scale_up(self) -> None:
        """Public shortcut target — increase every active diagram's scale."""
        for t in list(self.active_diagram_types):
            self.scale_type(t, _AMPLITUDE_STEP_UP)

    def scale_down(self) -> None:
        """Public shortcut target — decrease every active diagram's scale."""
        for t in list(self.active_diagram_types):
            self.scale_type(t, _AMPLITUDE_STEP_DOWN)

    def normalize(self) -> None:
        """Reset all diagram amplitudes to 1.0 and redraw."""
        for t in DIAGRAM_TYPES:
            self.amplitudes[t] = 1.0
        self._redraw_force_diagram()

    # --- Public API ------------------------------------------------------

    def _pick_member_at(self, qt_x: float, qt_y: float) -> int | None:
        """Identify which member actor (if any) is under the given Qt pixel coords.

        VTK's prop picker uses bottom-left pixel coords, so we flip qt_y, then
        scan the renderer for an actor whose name matches "member_{id}".
        """
        import vtk
        if self._topology is None:
            return None
        renderer = self.plotter.renderer
        ren_size = renderer.GetSize()   # (width, height) in pixels
        ren_h = ren_size[1] if ren_size and ren_size[1] > 0 else self.plotter.height()
        vtk_x, vtk_y = int(qt_x), int(ren_h - qt_y)
        picker = vtk.vtkPropPicker()
        if not picker.Pick(vtk_x, vtk_y, 0, renderer):
            return None
        picked_actor = picker.GetActor()
        if picked_actor is None:
            return None
        # Find the actor's name in the renderer's actor dict.
        for name, actor in renderer.actors.items():
            if actor is picked_actor and name.startswith("member_"):
                try:
                    return int(name.split("member_", 1)[1])
                except (ValueError, IndexError):
                    return None
        return None

    def render_topology(self, topology: FrameTopology) -> None:
        """Render topology, place node labels, redraw dimension/diagram overlays."""
        from PySide6.QtWidgets import QApplication

        self._topology = topology
        self._clear_node_labels()
        # Fix 9: pass support condition so icons reflect actual base type.
        _supports = getattr(self._last_request, "supports", None) if self._last_request is not None else None
        render_frame(self.plotter, topology, supports=_supports)
        # Reset camera + render BEFORE labels so their initial reposition
        # uses the final view.
        self.plotter.reset_camera()
        self.plotter.render()
        # Process pending paint events so the VTK render window has its
        # final dimensions before we project label positions. Fixes the
        # "first render shows only one label" bug on app startup.
        QApplication.processEvents()
        self._place_node_labels(topology)
        self._redraw_dimensions()
        self._redraw_force_diagram()
        # One more render to flush label positions through any observers.
        self.plotter.render()

    def clear(self) -> None:
        """Remove all frame actors, overlays, and labels."""
        self._clear_node_labels()
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)
        for lbl in self._defl_labels:
            lbl.cleanup(); lbl.deleteLater()
        self._defl_labels = []
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        clear_sls_overlay(self._sls_labels)
        self._sls_labels = []
        existing = [
            name for name in list(self.plotter.renderer.actors.keys())
            if (
                name.startswith(FRAME_ACTOR_PREFIX)
                or name.startswith(SUPPORT_ACTOR_PREFIX)
                or name == NODE_ACTOR
            )
        ]
        for name in existing:
            self.plotter.remove_actor(name, render=False)
        self.plotter.render()

    def fit_to_extents(self) -> None:
        """Reset camera to front (XY) view and fit current geometry."""
        self.plotter.view_xy()
        self.plotter.reset_camera()
        self.plotter.render()

    def set_active_case(self, case_name: str) -> None:
        """Switch the displayed load case and redraw diagrams."""
        self._active_case = case_name
        self._redraw_force_diagram()
        self._redraw_load_arrows()
        self._redraw_reactions()

    def clear_analysis(self) -> None:
        """Discard stale analysis results (call when geometry changes)."""
        self._analysis_output = None
        self._active_case = None
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)
        for lbl in self._defl_labels:
            lbl.cleanup(); lbl.deleteLater()
        self._defl_labels = []
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        clear_sls_overlay(self._sls_labels)
        self._sls_labels = []
        clear_arrows(self.plotter, self._load_arrow_names)
        self._load_arrow_names = []
        clear_arrow_labels(self._load_labels)
        self._load_labels = []
        clear_baselines(self.plotter, self._baseline_names)
        self._baseline_names = []
        clear_reactions(self.plotter)
        clear_reaction_labels(self._reaction_labels)
        self._reaction_labels = []
        self.plotter.render()

    def set_geometry_inputs(self, inputs: dict) -> None:
        """Store geometry inputs (used for dimension labels)."""
        self._geometry_inputs = dict(inputs)
        if self._topology is not None:
            self._redraw_dimensions()

    def set_last_request(self, request) -> None:
        """Stash the AnalysisRequest for wind-case lookup in load arrows."""
        self._last_request = request

    def set_crane_inputs(self, crane) -> None:
        """Stash CraneInputs for crane arrow rendering."""
        self._crane_inputs = crane

    def set_eq_force(self, f_node_kn: float) -> None:
        """Stash the per-eave-node EQ force (kN) for earthquake arrow rendering."""
        self._eq_force_kn = float(f_node_kn or 0.0)

    def set_analysis_output(
        self,
        output: AnalysisOutput,
        case_name: str | None = None,
    ) -> None:
        """Store analysis result. case_name defaults to first available."""
        self._analysis_output = output
        if case_name is None:
            self._active_case = next(iter(output.case_results), None)
        else:
            self._active_case = case_name
        self._redraw_force_diagram()
        self._redraw_uls()
        self._redraw_sls()
        self._redraw_reactions()

    # --- Chrome-driven slots (replace the old HUD-signal handlers) -------

    def set_layers(self, state: dict) -> None:
        """Apply layer-visibility flags from CanvasChrome.

        ``state`` keys: "dims", "loads", "moment", "shear", "axial", "defl",
        "nodes", "reactions" → bool. Missing keys leave the current state
        untouched.
        """
        if "dims" in state:
            self.dim_visible = bool(state["dims"])
            self._redraw_dimensions()
        if "loads" in state:
            self.load_arrows_visible = bool(state["loads"])
            self._redraw_load_arrows()
        # Force-diagram toggles work like the old per-diagram buttons. Several
        # may be active at once (active_diagram_types is a set).
        diagram_map = {"moment": "M", "shear": "V", "axial": "N", "defl": "d"}
        for layer_key, diag_key in diagram_map.items():
            if layer_key in state:
                self._set_diagram_active(diag_key, bool(state[layer_key]))
        if any(k in state for k in diagram_map):
            self._redraw_force_diagram()
        # Issue E: nodes + reactions now also flow through the layer group.
        if "nodes" in state:
            self.set_nodes_visible(bool(state["nodes"]))
        if "reactions" in state:
            self.set_reactions_visible(bool(state["reactions"]))

    def _set_diagram_active(self, key: str, active: bool) -> None:
        if active:
            self.active_diagram_types.add(key)
        else:
            self.active_diagram_types.discard(key)

    def set_util_mode(self, mode: str) -> None:
        """Apply the Util segmented state from CanvasChrome.

        ``mode`` ∈ {"off", "sls", "uls"}. ULS and SLS overlays are mutually
        exclusive; "off" clears both.
        """
        m = (mode or "off").lower()
        if m == "uls":
            self.uls_visible = True
            self.sls_visible = False
        elif m == "sls":
            self.sls_visible = True
            self.uls_visible = False
        else:
            self.uls_visible = False
            self.sls_visible = False
        self._redraw_uls()
        self._redraw_sls()

    def set_load_arrows_visible(self, on: bool) -> None:
        """Programmatic load-arrow toggle (kept for callers/tests)."""
        self.load_arrows_visible = bool(on)
        self._redraw_load_arrows()

    def set_reactions_visible(self, on: bool) -> None:
        """Programmatic reactions toggle."""
        self.reactions_visible = bool(on)
        self._redraw_reactions()

    def set_dim_visible(self, on: bool) -> None:
        """Programmatic dimension-label toggle."""
        self.dim_visible = bool(on)
        self._redraw_dimensions()

    def set_nodes_visible(self, on: bool) -> None:
        """Programmatic node-label toggle."""
        self.nodes_visible = bool(on)
        self._toggle_node_labels(self.nodes_visible)

    # --- Internals -------------------------------------------------------

    def _redraw_dimensions(self) -> None:
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        if self._topology is not None and self.dim_visible:
            self._dim_labels = draw_dimensions(
                self.plotter, self, self._topology,
                self._geometry_inputs, visible=True,
            )
        self.plotter.render()

    def _active_case_result(self) -> CaseResult | None:
        if self._analysis_output is None or self._active_case is None:
            return None
        result = self._analysis_output.case_results.get(self._active_case)
        if result is None and self._analysis_output.combo_results:
            result = self._analysis_output.combo_results.get(self._active_case)
        # For envelope cases fall back to the max curve so callers that expect
        # a single CaseResult (ULS/SLS overlays) still work.
        if result is None:
            pair = self._active_envelope_pair()
            if pair is not None:
                result = pair[0]   # max envelope
        return result

    _ENVELOPE_ATTRS = {
        "ULS Envelope":           "uls_envelope_curves",
        "SLS Envelope":           "sls_envelope_curves",
        "SLS Wind Only Envelope": "sls_wind_only_envelope_curves",
    }

    def _active_envelope_pair(self) -> tuple | None:
        """Return (max CaseResult, min CaseResult) when an envelope is selected."""
        if self._analysis_output is None or self._active_case is None:
            return None
        attr = self._ENVELOPE_ATTRS.get(self._active_case)
        if attr is None:
            return None
        return getattr(self._analysis_output, attr, None)

    def _redraw_force_diagram(self, quick: bool = False) -> None:
        """Redraw all active force / deflection diagrams.

        ``quick=True`` rebuilds only the curve meshes and leaves the existing
        value labels untouched — used for the live update on every scroll tick
        so scaling stays smooth. The debounced full redraw (``quick=False``)
        rebuilds the labels once scrolling settles.
        """
        if quick:
            # Actors only — keep the existing label widgets in place.
            clear_force_diagram(self.plotter, [])
            clear_deflection(self.plotter)
        else:
            clear_force_diagram(self.plotter, self._fd_labels)
            self._fd_labels = []
            clear_deflection(self.plotter)
            for lbl in self._defl_labels:
                lbl.cleanup(); lbl.deleteLater()
            self._defl_labels = []

        # Draw ALL active diagram types simultaneously.
        active = self.active_diagram_types
        if not active:
            self.plotter.render()
            return

        # Determine whether we're drawing a single case or an envelope pair.
        envelope_pair = self._active_envelope_pair()
        if envelope_pair is not None:
            draw_cases = list(envelope_pair)   # [max CaseResult, min CaseResult]
        else:
            case = self._active_case_result()
            if case is None or self._topology is None:
                self.plotter.render()
                return
            draw_cases = [case]

        if self._topology is None:
            self.plotter.render()
            return

        # When an envelope is active, draw BOTH curves with distinct actor
        # tags so they don't overwrite each other in pyvista's named-actor
        # cache, and label both so the user sees max AND min peaks per member.
        is_envelope = len(draw_cases) > 1
        for diagram_type in active:
            amplitude = self.amplitudes.get(diagram_type, 1.0)
            for idx, case in enumerate(draw_cases):
                with_lbl = not quick
                tag = ("max", "min")[idx] if is_envelope else ""
                if diagram_type == "d":
                    labels = draw_deflection(
                        self.plotter, self._topology, case, amplitude, parent=self,
                        render=False, with_labels=with_lbl, series_tag=tag,
                    )
                    if with_lbl:
                        self._defl_labels.extend(labels)
                else:
                    labels = draw_force_diagram(
                        self.plotter, self, self._topology, case,
                        diagram_type, amplitude, render=False, with_labels=with_lbl,
                        series_tag=tag,
                    )
                    if not quick:
                        self._fd_labels.extend(labels)
        # Single render after all diagrams are built — avoids one render per
        # actor (clear) + one per diagram, which thrashed during scroll-scaling.
        self.plotter.render()

    def _redraw_reactions(self) -> None:
        clear_reactions(self.plotter)
        clear_reaction_labels(self._reaction_labels)
        self._reaction_labels = []
        if (
            self.reactions_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            case = self._active_case_result()
            envelope_pair = self._active_envelope_pair()
            min_cr = envelope_pair[1] if envelope_pair is not None else None
            if case is not None:
                self._reaction_labels = render_reactions(
                    self.plotter, self, self._topology, case,
                    min_case_result=min_cr,
                )
        self.plotter.render()

    def _redraw_uls(self) -> None:
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        if (
            self.uls_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            self._uls_labels = apply_uls_overlay(
                self.plotter, self, self._topology, self._analysis_output,
            )
        self.plotter.render()

    def _redraw_sls(self) -> None:
        clear_sls_overlay(self._sls_labels)
        self._sls_labels = []
        if (
            self.sls_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            self._sls_labels = apply_sls_overlay(
                self.plotter, self, self._topology, self._analysis_output,
            )
        self.plotter.render()

    def _redraw_load_arrows(self, quick: bool = False) -> None:
        """Redraw load arrows.

        ``quick=True`` rebuilds only the arrow + baseline meshes and leaves
        the existing value labels in place — used for the live update on
        every ``l`` + scroll tick. The debounced full redraw rebuilds labels.
        """
        clear_arrows(self.plotter, self._load_arrow_names)
        self._load_arrow_names = []
        clear_baselines(self.plotter, self._baseline_names)
        self._baseline_names = []
        if not quick:
            clear_arrow_labels(self._load_labels)
            self._load_labels = []
        if not self.load_arrows_visible:
            self.plotter.render()
            return
        case = self._active_case
        topo = self._topology
        if case is None or topo is None:
            self.plotter.render()
            return
        gi = self._geometry_inputs or {}
        bay = gi.get("bay_spacing", 6.0)

        arrows: list = []
        labels: list = []
        member_zone_groups: list[list[list]] = []
        if case in ("G", "Q"):
            gkwargs = dict(
                topology=topo,
                dead_load_roof=gi.get("dead_load_roof", 0.0),
                dead_load_wall=gi.get("dead_load_wall", 0.0),
                live_load_roof=gi.get("live_load_roof", 0.0),
                bay_spacing=bay,
                case_name=case,
            )
            arrows, member_zone_groups = build_gravity_arrows_grouped(**gkwargs)
            labels = build_gravity_labels(**gkwargs)
        elif case.startswith("W"):
            wc = self._wind_case_for(case)
            arrows, member_zone_groups = build_wind_arrows_grouped(topology=topo, case=wc, bay_spacing=bay)
            labels = build_wind_labels(topology=topo, case=wc, bay_spacing=bay)
            canopy_arrows, canopy_groups = build_canopy_wind_arrows_grouped(
                topology=topo, case=wc, bay_spacing=bay)
            arrows.extend(canopy_arrows)
            member_zone_groups.extend(canopy_groups)
            canopy_labels = build_canopy_wind_labels(
                topology=topo, case=wc, bay_spacing=bay)
            labels.extend(canopy_labels)
        elif case in ("E+", "E-"):
            sign = 1.0 if case == "E+" else -1.0
            arrows = build_eq_arrows(
                topology=topo,
                eave_force_kn=sign * self._eq_force_kn,
            )
            labels = build_eq_labels(
                topology=topo,
                eave_force_kn=sign * self._eq_force_kn,
            )
        elif case in ("Gc", "Qc"):
            arrows = build_crane_arrows(
                topology=topo,
                crane=self._crane_inputs,
                case_name=case,
            )
            labels = build_crane_labels(
                topology=topo,
                crane=self._crane_inputs,
                case_name=case,
            )
        else:
            # Crane transverse (Hc) cases — matched by name; returns []
            # for load combos so they correctly show no arrows.
            arrows = build_crane_transverse_arrows(
                topology=topo,
                crane=self._crane_inputs,
                case_name=case,
            )
            labels = build_crane_transverse_labels(
                topology=topo,
                crane=self._crane_inputs,
                case_name=case,
            )

        self._load_arrow_names = render_arrows(self.plotter, arrows)
        if not quick:
            self._load_labels = render_arrow_labels(self.plotter, self, labels)
        self._baseline_names = render_baselines(self.plotter, member_zone_groups)
        self.plotter.render()

    def _wind_case_for(self, name: str):
        if self._last_request is None:
            return None
        for wc in self._last_request.load_input.wind_cases:
            if wc.name == name:
                return wc
        return None

    def _toggle_node_labels(self, visible: bool) -> None:
        for lbl in self._node_labels:
            lbl.setVisible(visible)

    def _clear_node_labels(self) -> None:
        for lbl in self._node_labels:
            lbl.cleanup()
            lbl.deleteLater()
        self._node_labels = []

    def _place_node_labels(self, topology: FrameTopology) -> None:
        nodes_on = self.nodes_visible
        labelled_ids: set[int] = set()
        for n in topology.get_base_nodes():
            labelled_ids.add(n.id)
        for n in topology.get_eave_nodes():
            labelled_ids.add(n.id)

        # Add apex: highest non-base/eave node.
        non_base_eave = [
            n for n in topology.nodes.values() if n.id not in labelled_ids
        ]
        if non_base_eave:
            apex = max(non_base_eave, key=lambda n: n.y)
            labelled_ids.add(apex.id)

        for nid in labelled_ids:
            n = topology.nodes[nid]
            lbl = WorldAnchoredLabel(
                f"N{n.id} ({n.x:.1f}, {n.y:.1f})",
                anchor_xyz=(n.x, n.y, n.z),
                plotter=self.plotter,
                parent=self,
                draggable=True,
            )
            # WorldAnchoredLabel auto-reshows on every render — use the
            # overridden setVisible() to persistently suppress it.
            lbl.setVisible(nodes_on)
            if nodes_on:
                lbl.raise_()
            self._node_labels.append(lbl)

    # --- Morph animation (Chunk 9) ---------------------------------------

    def get_morphT(self) -> float:
        """Return current morph parameter (0.0 = gable, 1.0 = mono)."""
        return getattr(self, "_morphT", 0.0)

    def set_morphT(self, v: float) -> None:
        """Advance the morph to parameter v and render the interpolated frame."""
        self._morphT = float(v)
        self.morphT_changed.emit(self._morphT)
        self._render_morph_frame()

    # Qt property — QPropertyAnimation drives it via bytecode b"morphT".
    morphT = Property(float, get_morphT, set_morphT)

    def start_morph(self, to_mono: bool) -> None:
        """Start a 500 ms cubic ease-in-out morph toward gable (t=0) or mono (t=1).

        Idempotent: if already at the target value, does nothing.
        Any in-flight animation is stopped before the new one starts.
        """
        target = 1.0 if to_mono else 0.0
        cur = self.get_morphT()
        if cur == target:
            # Already there — fire finished immediately so caller's _on_morph_finished
            # still runs _on_render and the display refreshes.
            self.morph_finished.emit()
            return
        # Stop any in-flight morph.
        anim = getattr(self, "_morph_anim", None)
        if anim is not None:
            anim.stop()
        a = QPropertyAnimation(self, b"morphT", self)
        a.setDuration(500)
        a.setEasingCurve(QEasingCurve.Type.InOutCubic)
        a.setStartValue(cur)
        a.setEndValue(target)
        a.finished.connect(self.morph_finished.emit)
        a.start()
        self._morph_anim = a

    def _render_morph_frame(self) -> None:
        """Render one frame of the morph at the current _morphT.

        Geometry-only: only updates the frame mesh and node labels.
        Overlays and force diagrams are NOT redrawn here (they were cleared
        at morph-start by app._on_roof_type_changed).

        Uses plotter.update() (queued paint) rather than plotter.render()
        (synchronous VTK render) so the Qt event loop processes pending
        events between morph frames — this prevents the choppy/jerky
        animation caused by blocking synchronous renders during the animation.
        """
        morph_geom = getattr(self, "_morph_geom", None)
        if morph_geom is None:
            return
        t = self._morphT
        topo = morph_geom["interp_fn"](
            morph_geom["gable"], morph_geom["mono"], t
        )
        # Lightweight render: only update the frame mesh + node labels.
        # We skip reset_camera during the animation so the view stays stable.
        self._clear_node_labels()
        _supports = getattr(self._last_request, "supports", None) if self._last_request is not None else None
        render_frame(self.plotter, topo, supports=_supports)
        self._place_node_labels(topo)
        # Bug #6: use update() (queued paint event) instead of render()
        # (blocking synchronous VTK render) to keep the animation smooth.
        # Fall back to render() if update() is not available (older pyvistaqt).
        if hasattr(self.plotter, "update"):
            self.plotter.update()
        else:
            self.plotter.render()
