"""Standalone visual spike — label-tracking go/no-go gate for M2.

Opens a Qt window containing a pyvistaqt canvas with a simple 2D portal
frame (2 columns + 2 rafters) drawn as PolyData lines. Three
WorldAnchoredLabel widgets are glued to the apex and both knees.

Human acceptance criteria:
- Pan the canvas (middle-mouse-drag or shift+left-drag depending on
  pyvista interactor style). Labels stay glued to their anchors.
- Zoom (wheel). Labels follow the anchors closer / further as the view
  scales. No flicker, no drift.
- Drag a label (left-click + drag on the label itself). It moves
  independently. After releasing, pan/zoom again — the label keeps its
  drag offset relative to its anchor.
- Resize the window. Labels reproject correctly.

If any of these feel laggy, flickery, or wrong, the spike FAILS and M2
falls back to native VTK 2D actors per the design spec migration trigger.

Run:
    python scripts/qt_label_spike.py
"""
from __future__ import annotations

import sys

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QApplication, QMainWindow, QStatusBar, QVBoxLayout, QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel


def make_frame_polydata() -> pv.PolyData:
    """Tiny 2D portal frame: span 20 m, eave 6 m, apex 8 m."""
    nodes = np.array(
        [
            [ 0.0, 0.0, 0.0],  # 0: left base
            [ 0.0, 6.0, 0.0],  # 1: left knee
            [10.0, 8.0, 0.0],  # 2: apex
            [20.0, 6.0, 0.0],  # 3: right knee
            [20.0, 0.0, 0.0],  # 4: right base
        ],
        dtype=float,
    )
    lines = np.array(
        [
            2, 0, 1,  # left column
            2, 1, 2,  # left rafter
            2, 2, 3,  # right rafter
            2, 3, 4,  # right column
        ],
        dtype=np.int64,
    )
    poly = pv.PolyData()
    poly.points = nodes
    poly.lines = lines
    return poly


class SpikeWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Qt UI Foundation — M1 Label Spike")
        self.resize(900, 700)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        self.plotter = QtInteractor(central)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background("#1a1a2e")
        layout.addWidget(self.plotter)
        self.setCentralWidget(central)

        frame = make_frame_polydata()
        self.plotter.add_mesh(frame, color="#4ec9b0", line_width=3)
        self.plotter.reset_camera()
        self.plotter.render()

        self.labels = [
            WorldAnchoredLabel(
                "Apex (10, 8)", anchor_xyz=(10.0, 8.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
            WorldAnchoredLabel(
                "L Knee (0, 6)", anchor_xyz=(0.0, 6.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
            WorldAnchoredLabel(
                "R Knee (20, 6)", anchor_xyz=(20.0, 6.0, 0.0),
                plotter=self.plotter, parent=central, draggable=True,
            ),
        ]
        for lbl in self.labels:
            lbl.show()
            lbl.raise_()

        bar = QStatusBar()
        bar.showMessage(
            "Pan (middle-drag), zoom (wheel), drag labels (left-click on label). "
            "Labels should stay glued to anchors."
        )
        self.setStatusBar(bar)

    def closeEvent(self, event):  # noqa: N802 — Qt API
        for lbl in self.labels:
            lbl.cleanup()
        try:
            self.plotter.close()
        except Exception:
            pass
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = SpikeWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
