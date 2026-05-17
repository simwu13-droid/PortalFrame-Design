"""Qt main window skeleton — M0.

Provides ``PortalFrameQtApp`` (a ``QMainWindow``) with:

- An empty ``QTabWidget`` carrying placeholder tabs that mirror the Tk
  app's structure (Frame, Wind, Earthquake, Crane, Combos).
- A central area split between the tab widget (left) and a ``pyvistaqt``
  ``QtInteractor`` 2D canvas (right). The canvas is configured for
  parallel projection looking down +Z — i.e. the XY plane is the view
  plane, matching the Tk app's convention.
- A menu bar with a File menu (Quit only, for M0).
- A status bar with a fixed "Ready" label.

No tab content, no real canvas geometry, no menu actions beyond Quit.
M1 onwards adds those.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QWidget,
)
from pyvistaqt import QtInteractor


TAB_NAMES = ("Frame", "Wind", "Earthquake", "Crane", "Combos")


class PortalFrameQtApp(QMainWindow):
    """Top-level window for the Qt port. M0 skeleton only."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Portal Frame Generator — Qt (M0 skeleton)")
        self.resize(1400, 900)

        self._build_menu()
        self._build_central()
        self._build_status_bar()

    # --- UI construction ------------------------------------------------

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

    def _build_central(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        self.tabs = QTabWidget(splitter)
        for name in TAB_NAMES:
            placeholder = QWidget()
            self.tabs.addTab(placeholder, name)
        splitter.addWidget(self.tabs)

        # pyvistaqt canvas — 2D parallel projection looking down +Z so
        # the XY plane is the drawing plane (Y up, matches Tk app).
        self.plotter = QtInteractor(splitter)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        from portal_frame.gui_qt.theme import COLORS
        self.plotter.set_background(COLORS["canvas_bg"])
        splitter.addWidget(self.plotter)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([420, 980])

        self.setCentralWidget(splitter)

    def _build_status_bar(self) -> None:
        bar = QStatusBar(self)
        bar.showMessage("Ready")
        self.setStatusBar(bar)

    # --- Lifecycle ------------------------------------------------------

    def closeEvent(self, event):  # noqa: N802 — Qt API
        # Cleanly tear down the VTK render window before the Qt event
        # loop exits. Skipping this causes a Windows crash on some VTK
        # builds when the interactor's destructor runs after Qt has
        # already gone.
        try:
            self.plotter.close()
        except Exception:  # noqa: BLE001 — defensive
            pass
        super().closeEvent(event)


def main() -> int:
    """Entry point used by ``portal_frame.run_gui_qt``."""
    from portal_frame.gui_qt.theme import QSS_MAIN

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(QSS_MAIN)
    window = PortalFrameQtApp()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
