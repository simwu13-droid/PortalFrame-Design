"""File menu construction for the Qt portal frame app."""
from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMainWindow


def build_menu(app: QMainWindow) -> None:
    """Build the full menu bar and attach action placeholders to app."""
    mbar = app.menuBar()
    mbar.clear()

    file_menu = mbar.addMenu("&File")

    open_act = QAction("&Open...", app)
    open_act.setShortcut("Ctrl+O")
    open_act.triggered.connect(app._on_open)
    file_menu.addAction(open_act)

    save_act = QAction("&Save", app)
    save_act.setShortcut("Ctrl+S")
    save_act.triggered.connect(app._on_save)
    file_menu.addAction(save_act)

    save_as_act = QAction("Save &As...", app)
    save_as_act.setShortcut("Ctrl+Shift+S")
    save_as_act.triggered.connect(app._on_save_as)
    file_menu.addAction(save_as_act)

    file_menu.addSeparator()
    app._recent_menu = file_menu.addMenu("&Recent Files")
    app._recent_menu.aboutToShow.connect(app._refresh_recent_menu)

    file_menu.addSeparator()
    app._export_menu = file_menu.addMenu("&Export")

    sg_act = QAction("SpaceGass &.txt...", app)
    sg_act.setEnabled(True)  # Fix 11: always available; guarded by _last_request check
    sg_act.triggered.connect(app._on_export_spacegass)
    app._export_menu.addAction(sg_act)
    app._export_spacegass_action = sg_act

    csv_act = QAction("Reactions &CSV...", app)
    csv_act.setEnabled(False)
    csv_act.triggered.connect(app._on_export_csv)
    app._export_menu.addAction(csv_act)
    app._export_csv_action = csv_act

    file_menu.addSeparator()
    quit_act = QAction("&Quit", app)
    quit_act.setShortcut("Ctrl+Q")
    quit_act.triggered.connect(app.close)
    file_menu.addAction(quit_act)
