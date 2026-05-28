"""Frame tab — geometry inputs + section combos.

Owns no analysis logic. Exposes:
- get_inputs() returning a dict of current values.
- render_requested signal wired by app.py (analyse button lives in app shell).
"""
from __future__ import annotations

import math
from typing import Iterable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.widgets import LabeledCombo, LabeledLineEdit
from portal_frame.gui_qt.widgets.canopy_inputs import CanopyInputs
from portal_frame.gui_qt.widgets.fs import FsBtnGhost, FsSection
from portal_frame.gui_qt.widgets.stiffener_editor import StiffenerEditor


class FrameTab(QWidget):
    """Frame tab — geometry + sections."""

    render_requested = Signal()
    canopy_toggled = Signal(str, bool)   # (side, enabled)
    optimise_requested = Signal()
    # Promoted from implicit (was carried via value_changed) to its own signal
    # so Chunk 9 can wire the morph between mono and gable.
    roof_type_changed = Signal(str)

    def __init__(
        self,
        sections: Iterable[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        section_list = list(sections)
        first = section_list[0] if section_list else ""

        # Wrap all content in a scroll area so the tab can be navigated
        # even when the window is shorter than the combined widget height.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        _scroll = QScrollArea()
        _scroll.setWidgetResizable(True)
        _scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        # Always reserve space for the vertical scrollbar — otherwise it
        # appears/disappears as the stiffener table grows or shrinks, which
        # triggers a horizontal reflow and visibly jumps the buttons below.
        _scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        _inner = QWidget()
        outer.addWidget(_scroll)
        _scroll.setWidget(_inner)

        layout = QVBoxLayout(_inner)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # ── GEOMETRY ─────────────────────────────────────────────────────────
        self._geom_section = FsSection("Geometry", right_text="Gable / dual pitch")
        layout.addWidget(self._geom_section)

        self.roof_type = LabeledCombo(
            "Roof type", values=["gable", "mono"], default="gable")
        self.span = LabeledLineEdit("Span", default="20.0", unit="m")
        self.eave = LabeledLineEdit("Eave height", default="6.0", unit="m")
        self.pitch_l = LabeledLineEdit("Pitch (L)", default="10.0", unit="deg")
        self.pitch_r = LabeledLineEdit("Pitch (R)", default="10.0", unit="deg")
        self.bay_spacing = LabeledLineEdit("Bay spacing", default="6.0", unit="m")
        self.building_depth = LabeledLineEdit("Building depth", default="30.0", unit="m")

        for w in (self.roof_type, self.span, self.eave, self.pitch_l, self.pitch_r,
                  self.bay_spacing, self.building_depth):
            self._geom_section.addWidget(w)

        self.roof_type.value_changed.connect(self._on_roof_type_changed)

        # --- Canopy inputs (inside GEOMETRY) --------------------------------
        self.canopy_left = CanopyInputs("left", section_list)
        self.canopy_right = CanopyInputs("right", section_list)
        self._geom_section.addWidget(self.canopy_left)
        self._geom_section.addWidget(self.canopy_right)
        for cw in (self.canopy_left, self.canopy_right):
            cw.toggled.connect(
                lambda on, s=cw.side: self.canopy_toggled.emit(s, on))
            cw.changed.connect(self._schedule_render)

        # Auto-render on any input change (debounced so mid-typing doesn't thrash).
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(350)
        self._render_timer.timeout.connect(self.render_requested.emit)

        for w in (self.span, self.eave, self.pitch_l, self.pitch_r,
                  self.bay_spacing, self.building_depth):
            w.value_changed.connect(self._schedule_render)
        self.eave.value_changed.connect(self._update_canopy_eave_height)

        # ── MEMBER SECTIONS ─────────────────────────────────────────────────
        member_section = FsSection("Member sections", right_text="AS/NZS 4600")
        layout.addWidget(member_section)

        self.column_section = LabeledCombo(
            "Column", values=section_list, default=first
        )
        self.rafter_section = LabeledCombo(
            "Rafter", values=section_list, default=first
        )
        member_section.addWidget(self.column_section)
        member_section.addWidget(self.rafter_section)
        self.column_section.value_changed.connect(self._schedule_render)
        self.rafter_section.value_changed.connect(self._schedule_render)

        # --- Stiffener toggle -----------------------------------------------
        self.stiffeners_enabled = QCheckBox("Member varies along beam")
        member_section.addWidget(self.stiffeners_enabled)

        section_list_for_editors = list(section_list) or [""]
        self.column_editor = StiffenerEditor(
            section_names=section_list_for_editors,
            base_section=first,
            total_length_m=6.0,   # updated on render via _seed_editors_from_combos
        )
        self.rafter_editor = StiffenerEditor(
            section_names=section_list_for_editors,
            base_section=first,
            total_length_m=10.0,
        )
        self.column_editor.setVisible(False)
        self.rafter_editor.setVisible(False)
        member_section.addWidget(self.rafter_editor)  # rafter first (matching Tk order)
        member_section.addWidget(self.column_editor)

        self.stiffeners_enabled.toggled.connect(self._on_stiffeners_toggle)
        self.column_editor.value_changed.connect(self._schedule_render)
        self.rafter_editor.value_changed.connect(self._schedule_render)
        # Fix 12: Add/remove segment buttons trigger an immediate render (timer=0)
        # so the canvas updates right away without waiting for the 350ms debounce.
        self.column_editor.add_btn.clicked.connect(
            lambda: QTimer.singleShot(0, self.render_requested.emit)
        )
        self.column_editor.remove_btn.clicked.connect(
            lambda: QTimer.singleShot(0, self.render_requested.emit)
        )
        self.rafter_editor.add_btn.clicked.connect(
            lambda: QTimer.singleShot(0, self.render_requested.emit)
        )
        self.rafter_editor.remove_btn.clicked.connect(
            lambda: QTimer.singleShot(0, self.render_requested.emit)
        )

        self.optimise_btn = FsBtnGhost("Member Optimization")
        self.optimise_btn.clicked.connect(self.optimise_requested.emit)
        member_section.addWidget(self.optimise_btn)

        # ── SUPPORTS ────────────────────────────────────────────────────────
        sup_section = FsSection("Supports")
        layout.addWidget(sup_section)

        sup_grid = QGridLayout()
        sup_grid.setHorizontalSpacing(8)
        sup_grid.setVerticalSpacing(4)

        self._left_group = QButtonGroup(self)
        self.left_base_pinned = QRadioButton("Pinned")
        self.left_base_fixed = QRadioButton("Fixed")
        self.left_base_partial = QRadioButton("Partial")
        self.left_base_pinned.setChecked(True)
        for btn in (self.left_base_pinned, self.left_base_fixed, self.left_base_partial):
            self._left_group.addButton(btn)

        sup_grid.addWidget(QLabel("Left base"), 0, 0)
        sup_grid.addWidget(self.left_base_pinned, 0, 1)
        sup_grid.addWidget(self.left_base_fixed, 0, 2)
        sup_grid.addWidget(self.left_base_partial, 0, 3)

        self._right_group = QButtonGroup(self)
        self.right_base_pinned = QRadioButton("Pinned")
        self.right_base_fixed = QRadioButton("Fixed")
        self.right_base_partial = QRadioButton("Partial")
        self.right_base_pinned.setChecked(True)
        for btn in (self.right_base_pinned, self.right_base_fixed, self.right_base_partial):
            self._right_group.addButton(btn)

        _RADIO_SS = (
            "QRadioButton { color: #cccccc; spacing: 6px; }"
            "QRadioButton::indicator { width: 14px; height: 14px; border-radius: 7px; }"
            "QRadioButton::indicator:unchecked { border: 2px solid #808080;"
            " background: #2d2d30; }"
            "QRadioButton::indicator:checked { border: 2px solid #007acc;"
            " background: #007acc; }"
            "QRadioButton::indicator:hover { border: 2px solid #1a8ad4; }"
        )
        for _btn in (
            self.left_base_pinned, self.left_base_fixed, self.left_base_partial,
            self.right_base_pinned, self.right_base_fixed, self.right_base_partial,
        ):
            _btn.setStyleSheet(_RADIO_SS)

        sup_grid.addWidget(QLabel("Right base"), 1, 0)
        sup_grid.addWidget(self.right_base_pinned, 1, 1)
        sup_grid.addWidget(self.right_base_fixed, 1, 2)
        sup_grid.addWidget(self.right_base_partial, 1, 3)

        self.fixity_pct = LabeledLineEdit("Fixity", default="0", unit="%")
        self.fixity_pct.edit.setEnabled(False)
        self.fixity_pct.edit.setStyleSheet(
            "QLineEdit { color: #cccccc; background: #2d2d30;"
            " border: 1px solid #3e3e42; padding: 2px; }"
            "QLineEdit:disabled { color: #555555; background: #1e1e1e;"
            " border: 1px solid #2d2d30; }"
        )
        self.sls_partial_only = QCheckBox("Apply to SLS only (ULS uses pinned)")
        self.sls_partial_only.setChecked(True)
        self.sls_partial_only.setStyleSheet(
            "QCheckBox { color: #cccccc; spacing: 6px; }"
            "QCheckBox::indicator { width: 14px; height: 14px; border-radius: 2px; }"
            "QCheckBox::indicator:unchecked { border: 2px solid #808080;"
            " background: #2d2d30; }"
            "QCheckBox::indicator:checked { border: 2px solid #007acc;"
            " background: #007acc; }"
        )

        sup_grid.addWidget(self.fixity_pct, 2, 0, 1, 2)
        sup_grid.addWidget(self.sls_partial_only, 2, 2, 1, 2)
        sup_section.addLayout(sup_grid)

        def _update_fixity_enabled() -> None:
            either_partial = (
                self.left_base_partial.isChecked()
                or self.right_base_partial.isChecked()
            )
            self.fixity_pct.edit.setEnabled(either_partial)

        # Use toggled (not buttonClicked) so programmatic setChecked() also fires.
        for btn in (self.left_base_pinned, self.left_base_fixed, self.left_base_partial,
                    self.right_base_pinned, self.right_base_fixed, self.right_base_partial):
            btn.toggled.connect(lambda checked: (
                _update_fixity_enabled(),
                self._schedule_render(),
            ) if checked else None)

        def _clamp_fixity() -> None:
            try:
                v = float(self.fixity_pct.edit.text())
            except ValueError:
                return
            clamped = max(0.0, min(100.0, v))
            if clamped != v:
                self.fixity_pct.set(f"{clamped:g}")
            self._schedule_render()

        self.fixity_pct.edit.editingFinished.connect(_clamp_fixity)
        self.sls_partial_only.toggled.connect(lambda _: self._schedule_render())

        layout.addStretch(1)

    def _update_canopy_eave_height(self, *_) -> None:
        h = self.eave.get()
        self.canopy_left.set_eave_height(h)
        self.canopy_right.set_eave_height(h)

    def _on_stiffeners_toggle(self, on: bool) -> None:
        self.column_section.setVisible(not on)
        self.rafter_section.setVisible(not on)
        self.column_editor.setVisible(on)
        self.rafter_editor.setVisible(on)
        if on:
            self._seed_editors_from_combos()
        self._schedule_render()

    def _seed_editors_from_combos(self) -> None:
        """Seed editors from current section combos (least surprise)."""
        from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
        col = self.column_section.get()
        raf = self.rafter_section.get()
        col_total = self._estimate_col_length()
        raf_total = self._estimate_raf_length()
        self.column_editor.set_total_length(col_total)
        self.rafter_editor.set_total_length(raf_total)
        self.column_editor.set_layout(StiffenerLayout(
            base_section=col,
            segments=[StiffenerSegment(length_m=col_total, section_name=col)]))
        self.rafter_editor.set_layout(StiffenerLayout(
            base_section=raf,
            segments=[StiffenerSegment(length_m=raf_total, section_name=raf)]))

    def _estimate_col_length(self) -> float:
        return max(self.eave.get(), 0.5)

    def _estimate_raf_length(self) -> float:
        span = max(self.span.get(), 0.5)
        pitch = math.radians(max(self.pitch_l.get(), 0.1))
        if self.roof_type.get() == "mono":
            return span / max(math.cos(pitch), 0.01)
        return (span / 2.0) / max(math.cos(pitch), 0.01)

    def _radio_value(self) -> tuple[str, str]:
        """Return (left_base, right_base) as strings: 'pinned', 'fixed', or 'partial'."""
        def _val(pinned, fixed, partial) -> str:
            if fixed.isChecked():
                return "fixed"
            if partial.isChecked():
                return "partial"
            return "pinned"
        return (
            _val(self.left_base_pinned, self.left_base_fixed, self.left_base_partial),
            _val(self.right_base_pinned, self.right_base_fixed, self.right_base_partial),
        )

    def _schedule_render(self) -> None:
        self._render_timer.start()

    def _on_roof_type_changed(self, value: str) -> None:
        is_mono = value == "mono"
        self.pitch_l._label.setText("Roof pitch" if is_mono else "Pitch (L)")
        self.pitch_r.setVisible(not is_mono)
        # Update the geometry section right-meta to reflect the current mode.
        self._geom_section.eyebrow.set_right(
            "Mono pitch" if is_mono else "Gable / dual pitch"
        )
        self.roof_type_changed.emit(value)
        self._render_timer.stop()
        self.render_requested.emit()  # Immediate — discrete selection change.

    def get_inputs(self) -> dict:
        """Return current input values as a dict."""
        is_mono = self.roof_type.get() == "mono"
        left_base, right_base = self._radio_value()
        try:
            fixity = float(self.fixity_pct.text())
        except ValueError:
            fixity = 0.0
        base = {
            "span": self.span.get(),
            "eave_height": self.eave.get(),
            "roof_pitch": self.pitch_l.get(),
            "roof_pitch_2": None if is_mono else self.pitch_r.get(),
            "bay_spacing": self.bay_spacing.get(),
            "building_depth": self.building_depth.get(),
            "roof_type": self.roof_type.get(),
            "column_section": self.column_section.get(),
            "rafter_section": self.rafter_section.get(),
            "left_base": left_base,
            "right_base": right_base,
            "fixity_percent": fixity,
            "sls_partial_only": self.sls_partial_only.isChecked(),
        }
        if self.stiffeners_enabled.isChecked():
            base["column_layout"] = self.column_editor.get_layout()
            base["rafter_layout"] = self.rafter_editor.get_layout()
        base["canopy_left"] = self.canopy_left.get_config()
        base["canopy_right"] = self.canopy_right.get_config()
        return base
