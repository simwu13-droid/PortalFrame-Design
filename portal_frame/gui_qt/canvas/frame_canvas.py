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

        self._node_labels: list[WorldAnchoredLabel] = []

    # --- Public API ------------------------------------------------------

    def render_topology(self, topology: FrameTopology) -> None:
        """Render topology and place node-coordinate labels."""
        # Clear stale labels first so their cleanup doesn't mid-render.
        self._clear_node_labels()
        # Reset camera BEFORE rendering, so the single render in
        # render_frame() shows the new frame with the right view.
        self.plotter.reset_camera()
        render_frame(self.plotter, topology)
        # Place labels after render_frame so the projection is fresh.
        self._place_node_labels(topology)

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
