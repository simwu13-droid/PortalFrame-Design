"""FrameCanvas — Qt widget hosting the pyvistaqt 2D frame viewport.

Wraps QtInteractor with:
- Parallel projection + view_xy (2D drawing plane)
- Themed background colour
- render_topology(topology) public API
- Automatic node-coordinate WorldAnchoredLabels at base/eave/apex
- clear() to wipe everything

M3+ will extend with overlays, HUD, picker.
"""
from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.frame_render import (
    FRAME_ACTOR_PREFIX,
    render_frame,
)
from portal_frame.gui_qt.canvas.hud import Hud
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
        layout.addWidget(self.plotter)

        # HUD overlay — child of the canvas, not the layout.
        self.hud = Hud(self)
        self.hud.show()
        self.hud.raise_()
        self._reposition_hud()

        self._node_labels: list[WorldAnchoredLabel] = []

    # --- Public API ------------------------------------------------------

    def render_topology(self, topology: FrameTopology) -> None:
        """Render topology and place node-coordinate labels.

        Order matters: reset_camera + render BEFORE label placement so
        each WorldAnchoredLabel's initial projection sees the correct
        camera. Otherwise on first launch the labels project against
        the default uninitialised camera state and end up at the wrong
        screen positions.
        """
        from PySide6.QtWidgets import QApplication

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
        # One more render to flush label positions through any observers.
        self.plotter.render()

    def clear(self) -> None:
        """Remove all frame actors and node labels."""
        self._clear_node_labels()
        existing = [
            name for name in list(self.plotter.renderer.actors.keys())
            if name.startswith(FRAME_ACTOR_PREFIX)
        ]
        for name in existing:
            self.plotter.remove_actor(name)
        self.plotter.render()

    def fit_to_extents(self) -> None:
        """Reset camera to fit current geometry."""
        self.plotter.reset_camera()
        self.plotter.render()

    def showEvent(self, event):  # noqa: N802 — Qt API
        super().showEvent(event)
        self._reposition_hud()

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

    def _clear_node_labels(self) -> None:
        for lbl in self._node_labels:
            lbl.cleanup()
            lbl.deleteLater()
        self._node_labels = []

    def _place_node_labels(self, topology: FrameTopology) -> None:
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
            lbl.show()
            lbl.raise_()
            self._node_labels.append(lbl)
