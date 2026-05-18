"""Surface-based wind coefficient panel (Qt).

Mirrors gui/dialogs/wind_surface_panel.py. Holds:
- W1-W8 case tab strip + sub-tab strip (Walls/Roof + opt. Canopy).
- _wall_vars / _roof_vars / _roof_edits state dicts (same keys as Tk).
- populate / get_surface_data / get_editor_state / set_editor_state API.

Sub-tab page content (Walls / Roof) is built by free functions in
wall_builders.py / roof_builders.py to keep this file focused on
state management and signal routing.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_SMALL


_CASE_INFO = [
    ("W1", "L-R", "uplift",   "crosswind"),
    ("W2", "L-R", "downward", "crosswind"),
    ("W3", "R-L", "uplift",   "crosswind"),
    ("W4", "R-L", "downward", "crosswind"),
    ("W5", "90",  "uplift",   "transverse"),
    ("W6", "90",  "downward", "transverse"),
    ("W7", "270", "uplift",   "transverse"),
    ("W8", "270", "downward", "transverse"),
]


class _CaseButton(QLabel):
    """Clickable case tab — emits clicked(name) on mouse press."""

    clicked = Signal(str)

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(name, parent)
        self._name = name
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._name)
        super().mousePressEvent(e)


class WindSurfacePanel(QWidget):
    """W1-W8 case tabs + Walls/Roof/(Canopy) sub-tabs."""

    case_selected = Signal(object)  # str or None
    surface_changed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        get_geometry_fn: Callable[[], dict] | None = None,
        get_wind_params_fn: Callable[[], dict] | None = None,
    ) -> None:
        super().__init__(parent)
        self.get_geometry_fn = get_geometry_fn
        self.get_wind_params_fn = get_wind_params_fn

        self._wall_vars: dict = {}
        self._roof_vars: dict = {}
        self._roof_edits: dict = {}
        self._cfig_labels: dict = {}
        self._pnet_labels: dict = {}
        self._dist_labels: dict = {}
        self._roof_uniform = {"type": "zones",
                              "left_uniform": None,
                              "right_uniform": None}

        self._active_case: str | None = None
        self._case_btns: dict = {}
        self._sub_tabs: dict[str, QWidget] = {}
        self._sub_tab_btns: dict[str, QLabel] = {}
        self._active_sub: str | None = None

        self._recalc_scheduled = False

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Case-tab strip
        case_strip = QFrame()
        cs_layout = QHBoxLayout(case_strip)
        cs_layout.setContentsMargins(4, 4, 4, 4)
        cs_layout.setSpacing(2)

        cs_layout.addWidget(self._make_strip_label("CROSSWIND"))
        for name, direction, envelope, _ in _CASE_INFO[:4]:
            cs_layout.addWidget(self._build_case_button(name, direction, envelope))
        cs_layout.addSpacing(8)
        cs_layout.addWidget(self._make_strip_label("TRANSVERSE"))
        for name, direction, envelope, _ in _CASE_INFO[4:]:
            cs_layout.addWidget(self._build_case_button(name, direction, envelope))
        cs_layout.addStretch(1)
        root.addWidget(case_strip)

        # Sub-tab bar
        self._tab_bar = QFrame()
        self._tab_bar.setStyleSheet(f"background: {COLORS['bg']};")
        self._tab_bar_layout = QHBoxLayout(self._tab_bar)
        self._tab_bar_layout.setContentsMargins(0, 0, 0, 0)
        self._tab_bar_layout.setSpacing(0)
        root.addWidget(self._tab_bar)

        # Stacked content
        self._stack = QStackedLayout()
        root.addLayout(self._stack)

        for name in ("Walls", "Roof"):
            self._register_sub_tab(name)

        self._select_sub("Walls")

    def _make_strip_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(FONT_SMALL)
        lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
        return lbl

    def _build_case_button(self, name: str, direction: str, envelope: str) -> _CaseButton:
        if envelope == "uplift":
            active_bg, active_fg = "#1b5e7a", "#7fdbff"
        else:
            active_bg, active_fg = "#5e3a1b", "#ffbd7f"
        btn = _CaseButton(name)
        btn.setFont(FONT_BOLD)
        btn.setContentsMargins(4, 2, 4, 2)
        btn.setStyleSheet(
            f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 2px 4px;"
        )
        btn.clicked.connect(self._select_case)
        self._case_btns[name] = {
            "widget": btn, "direction": direction, "envelope": envelope,
            "active_bg": active_bg, "active_fg": active_fg,
        }
        return btn

    def _register_sub_tab(self, name: str) -> QWidget:
        btn = QLabel(f"  {name}  ")
        btn.setFont(FONT_BOLD)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 6px 4px;"
        )

        def _press(_e, n=name):
            self._select_sub(n)
        btn.mousePressEvent = _press  # type: ignore[assignment]

        self._tab_bar_layout.addWidget(btn)
        self._sub_tab_btns[name] = btn

        page = QWidget()
        page.setStyleSheet(f"background: {COLORS['bg_panel']};")
        QVBoxLayout(page).setContentsMargins(4, 4, 4, 4)
        self._sub_tabs[name] = page
        self._stack.addWidget(page)
        return page

    def add_sub_tab(self, name: str) -> QWidget:
        """Append a named sub-tab and return its content widget."""
        if name in self._sub_tabs:
            return self._sub_tabs[name]
        return self._register_sub_tab(name)

    def set_sub_tab_visible(self, name: str, visible: bool) -> None:
        btn = self._sub_tab_btns.get(name)
        if btn is None:
            return
        btn.setVisible(visible)
        if not visible and self._active_sub == name:
            self._select_sub("Walls")

    def _select_sub(self, name: str) -> None:
        if name not in self._sub_tabs or self._active_sub == name:
            return
        for n, b in self._sub_tab_btns.items():
            b.setStyleSheet(
                f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 6px 4px;"
            )
        self._sub_tab_btns[name].setStyleSheet(
            f"background: {COLORS['accent']};"
            f" color: {COLORS['fg_bright']}; padding: 6px 4px;"
        )
        self._stack.setCurrentWidget(self._sub_tabs[name])
        self._active_sub = name

    def _select_case(self, name: str) -> None:
        self._snapshot_roof_edits()

        if self._active_case and self._active_case in self._case_btns:
            prev = self._case_btns[self._active_case]
            prev["widget"].setStyleSheet(
                f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 2px 4px;"
            )

        if self._active_case == name:
            self._active_case = None
            self.case_selected.emit(None)
            return

        self._active_case = name
        info = self._case_btns[name]
        info["widget"].setStyleSheet(
            f"background: {info['active_bg']};"
            f" color: {info['active_fg']}; padding: 2px 4px;"
        )
        self._rebuild_roof_table_for(name)
        self._restore_roof_edits(name)
        self.case_selected.emit(name)

    def _snapshot_roof_edits(self) -> None:
        if not self._active_case:
            return
        snap = {k: v.get() for k, v in self._roof_vars.items()}
        if snap:
            self._roof_edits[self._active_case] = snap

    def _restore_roof_edits(self, case_name: str) -> None:
        cached = self._roof_edits.get(case_name)
        if not cached:
            return
        for k, v in cached.items():
            var = self._roof_vars.get(k)
            if var is not None:
                var.set(v)

    def _rebuild_roof_table_for(self, case_name: str) -> None:
        """Defer to roof_builders once available; no-op until Task 5."""
        try:
            from portal_frame.gui_qt.dialogs.roof_builders import rebuild_roof_table
        except ImportError:
            return
        case_group = next(
            (g for n, _, _, g in _CASE_INFO if n == case_name), "crosswind")
        rebuild_roof_table(self, case_group, case_name=case_name)

    def _schedule_recalc(self) -> None:
        if self._recalc_scheduled:
            return
        self._recalc_scheduled = True
        QTimer.singleShot(0, self._recalc_pressures)

    def _recalc_pressures(self) -> None:
        """No-op until Task 6 (needs wall/roof builders). Emits signal."""
        self._recalc_scheduled = False
        self.surface_changed.emit()
