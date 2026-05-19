"""FrameCanvas — Qt widget hosting the pyvistaqt 2D frame viewport.

Wraps QtInteractor with:
- Parallel projection + view_xy (2D drawing plane)
- Themed background colour
- render_topology(topology) public API
- Automatic node-coordinate WorldAnchoredLabels at base/eave/apex
- set_geometry_inputs(inputs) — stores geometry dict, redraws dimensions
- set_analysis_output(output, case_name) — stores analysis, redraws diagrams
- clear() to wipe everything
"""
from __future__ import annotations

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
from portal_frame.gui_qt.canvas.hud import Hud
from portal_frame.gui_qt.canvas.sls_overlay import apply_sls_overlay, clear_sls_overlay
from portal_frame.gui_qt.canvas.uls_overlay import apply_uls_overlay, clear_uls_overlay
from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
from portal_frame.gui_qt.theme import COLORS
from portal_frame.models.geometry import FrameTopology


class FrameCanvas(QWidget):
    """Qt widget containing the portal frame 2D viewport."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.plotter = QtInteractor(self)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background(COLORS["canvas_bg"])
        self.plotter.hide_axes()
        layout.addWidget(self.plotter)

        # HUD overlay — child of the canvas, not the layout.
        # Keep hidden until showEvent so _reposition_hud() has the real size.
        self.hud = Hud(self)
        self.hud.hide()

        self._node_labels: list[WorldAnchoredLabel] = []
        self._dim_labels: list = []
        self._fd_labels: list = []
        self._defl_labels: list = []
        self._uls_labels: list = []
        self._sls_labels: list = []
        self._geometry_inputs: dict = {}
        self._topology: FrameTopology | None = None
        self._analysis_output: AnalysisOutput | None = None
        self._active_case: str | None = None

        # Wire HUD signals
        self.hud.fit_requested.connect(self.fit_to_extents)
        self.hud.nodes_toggled.connect(self._toggle_node_labels)
        self.hud.dim_toggled.connect(lambda _v: self._redraw_dimensions())
        self.hud.diagram_type_changed.connect(lambda _t: self._redraw_force_diagram())
        self.hud.amplitude_changed.connect(lambda _t, _v: self._redraw_force_diagram())
        self.hud.normalize_requested.connect(self._redraw_force_diagram)
        self.hud.uls_toggled.connect(self._redraw_uls)
        self.hud.sls_toggled.connect(self._redraw_sls)

    # --- Public API ------------------------------------------------------

    def render_topology(self, topology: FrameTopology) -> None:
        """Render topology, place node labels, redraw dimension/diagram overlays."""
        from PySide6.QtWidgets import QApplication

        self._topology = topology
        self._clear_node_labels()
        render_frame(self.plotter, topology)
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
            self.plotter.remove_actor(name)
        self.plotter.render()

    def fit_to_extents(self) -> None:
        """Reset camera to fit current geometry."""
        self.plotter.reset_camera()
        self.plotter.render()

    def set_active_case(self, case_name: str) -> None:
        """Switch the displayed load case and redraw diagrams."""
        self._active_case = case_name
        self._redraw_force_diagram()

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
        self.plotter.render()

    def set_geometry_inputs(self, inputs: dict) -> None:
        """Store geometry inputs (used for dimension labels)."""
        self._geometry_inputs = dict(inputs)
        if self._topology is not None:
            self._redraw_dimensions()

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

    def showEvent(self, event):  # noqa: N802 — Qt API
        super().showEvent(event)
        self._reposition_hud()
        self.hud.show()
        self.hud.raise_()

    def resizeEvent(self, event):  # noqa: N802 — Qt API
        super().resizeEvent(event)
        self._reposition_hud()

    def _reposition_hud(self) -> None:
        """Pin the HUD to the top-right corner with a small margin."""
        margin = 8
        x = self.width() - self.hud.width() - margin
        y = margin
        self.hud.move(max(0, x), y)

    # --- Internals -------------------------------------------------------

    def _redraw_dimensions(self) -> None:
        clear_dimensions(self.plotter, self._dim_labels)
        self._dim_labels = []
        if self._topology is not None and self.hud.dim_visible:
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
        return result

    def _redraw_force_diagram(self) -> None:
        clear_force_diagram(self.plotter, self._fd_labels)
        self._fd_labels = []
        clear_deflection(self.plotter)
        for lbl in self._defl_labels:
            lbl.cleanup(); lbl.deleteLater()
        self._defl_labels = []

        case = self._active_case_result()
        if case is None or self._topology is None:
            self.plotter.render()
            return
        diagram_type = self.hud.current_diagram_type
        amplitude = self.hud.amplitudes[diagram_type]
        if diagram_type == "d":
            self._defl_labels = draw_deflection(
                self.plotter, self._topology, case, amplitude, parent=self,
            )
        else:
            self._fd_labels = draw_force_diagram(
                self.plotter, self, self._topology, case,
                diagram_type, amplitude,
            )
        self.plotter.render()

    def _redraw_uls(self) -> None:
        clear_uls_overlay(self.plotter, self._uls_labels)
        self._uls_labels = []
        if (
            self.hud.uls_visible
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
            self.hud.sls_visible
            and self._analysis_output is not None
            and self._topology is not None
        ):
            self._sls_labels = apply_sls_overlay(
                self.plotter, self, self._topology, self._analysis_output,
            )
        self.plotter.render()

    def _toggle_node_labels(self, visible: bool) -> None:
        for lbl in self._node_labels:
            lbl.setVisible(visible)

    def _clear_node_labels(self) -> None:
        for lbl in self._node_labels:
            lbl.cleanup()
            lbl.deleteLater()
        self._node_labels = []

    def _place_node_labels(self, topology: FrameTopology) -> None:
        nodes_on = self.hud.nodes_visible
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
