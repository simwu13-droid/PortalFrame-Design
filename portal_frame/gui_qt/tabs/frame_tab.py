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
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.widgets.canopy_inputs import CanopyInputs
from portal_frame.gui_qt.widgets.fs import (
    FsBtnGhost,
    FsCheck,
    FsField,
    FsRadio,
    FsSection,
    FsSelect,
)
from portal_frame.gui_qt.widgets.stiffener_editor import SegmentEditor, default_segs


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

        self.roof_type = FsSelect("gable", options=["gable", "mono"])
        self.span           = FsField("Span",           value=20.0, unit="m",
                                      step=0.5, minimum=1.0, maximum=200.0)
        self.eave           = FsField("Eave height",    value=6.0,  unit="m",
                                      step=0.1, minimum=0.5, maximum=50.0)
        self.pitch_l        = FsField("Pitch (L)",      value=10.0, unit="deg",
                                      step=0.5, minimum=0.0, maximum=45.0)
        self.pitch_r        = FsField("Pitch (R)",      value=10.0, unit="deg",
                                      step=0.5, minimum=0.0, maximum=45.0)
        self.bay_spacing    = FsField("Bay spacing",    value=6.0,  unit="m",
                                      step=0.5, minimum=1.0, maximum=50.0)
        self.building_depth = FsField("Building depth", value=30.0, unit="m",
                                      step=1.0, minimum=1.0, maximum=500.0)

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

        self.column_section = FsSelect(first, options=section_list)
        self.rafter_section = FsSelect(first, options=section_list)
        member_section.addWidget(self.column_section)
        member_section.addWidget(self.rafter_section)
        self.column_section.value_changed.connect(self._schedule_render)
        self.rafter_section.value_changed.connect(self._schedule_render)

        # --- Stiffener toggle -----------------------------------------------
        self.stiffeners_enabled = FsCheck("Member varies along beam")
        member_section.addWidget(self.stiffeners_enabled)

        section_list_for_editors = list(section_list) or [""]
        col_total = 6.0   # updated on toggle via _seed_editors_from_combos
        raf_total = 10.0

        self.rafter_editor = SegmentEditor(
            title="Rafter",
            subtitle="left + right rafters · symmetric",
            base=first,
            total_length=raf_total,
            segments=default_segs(raf_total, first),
            sections_list=section_list_for_editors,
        )
        self.column_editor = SegmentEditor(
            title="Column",
            subtitle="left + right columns · symmetric",
            base=first,
            total_length=col_total,
            segments=default_segs(col_total, first),
            sections_list=section_list_for_editors,
        )
        self.rafter_editor.setVisible(False)
        self.column_editor.setVisible(False)
        member_section.addWidget(self.rafter_editor)  # rafter first (matching prototype)
        member_section.addWidget(self.column_editor)

        self.stiffeners_enabled.toggled.connect(self._on_stiffeners_toggle)
        self.column_editor.value_changed.connect(self._schedule_render)
        self.rafter_editor.value_changed.connect(self._schedule_render)
        # Bug #5: also wire segments_changed so drag-handle boundary moves
        # (which emit segments_changed directly) also schedule a re-render.
        self.column_editor.segments_changed.connect(self._schedule_render)
        self.rafter_editor.segments_changed.connect(self._schedule_render)
        # Add/remove segment buttons trigger an immediate render so the canvas
        # updates right away without waiting for the 350 ms debounce.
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

        self.left_base_pinned  = FsRadio("Pinned",   checked=True)
        self.left_base_fixed   = FsRadio("Fixed")
        self.left_base_partial = FsRadio("Partial")
        self._left_radios = (
            self.left_base_pinned, self.left_base_fixed, self.left_base_partial)

        self.right_base_pinned  = FsRadio("Pinned",  checked=True)
        self.right_base_fixed   = FsRadio("Fixed")
        self.right_base_partial = FsRadio("Partial")
        self._right_radios = (
            self.right_base_pinned, self.right_base_fixed, self.right_base_partial)

        sup_grid.addWidget(QLabel("Left base"), 0, 0)
        sup_grid.addWidget(self.left_base_pinned,  0, 1)
        sup_grid.addWidget(self.left_base_fixed,   0, 2)
        sup_grid.addWidget(self.left_base_partial, 0, 3)

        sup_grid.addWidget(QLabel("Right base"), 1, 0)
        sup_grid.addWidget(self.right_base_pinned,  1, 1)
        sup_grid.addWidget(self.right_base_fixed,   1, 2)
        sup_grid.addWidget(self.right_base_partial, 1, 3)

        self.fixity_pct = FsField("Fixity", value=0.0, unit="%",
                                  step=5.0, minimum=0.0, maximum=100.0)
        self.fixity_pct.setEnabled(False)

        self.sls_partial_only = FsCheck("Apply to SLS only (ULS uses pinned)",
                                        checked=True)

        sup_grid.addWidget(self.fixity_pct,     2, 0, 1, 2)
        sup_grid.addWidget(self.sls_partial_only, 2, 2, 1, 2)
        sup_section.addLayout(sup_grid)

        # Wire mutual-exclusion for radio groups
        for btn in self._left_radios:
            btn.selected.connect(
                lambda *_, b=btn, group=self._left_radios: self._pick_radio(b, group))
        for btn in self._right_radios:
            btn.selected.connect(
                lambda *_, b=btn, group=self._right_radios: self._pick_radio(b, group))

        def _update_fixity_enabled() -> None:
            either_partial = (
                self.left_base_partial.is_checked()
                or self.right_base_partial.is_checked()
            )
            self.fixity_pct.setEnabled(either_partial)

        for btn in (*self._left_radios, *self._right_radios):
            btn.selected.connect(lambda *_: (
                _update_fixity_enabled(),
                self._schedule_render(),
            ))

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

    # ── Helpers ─────────────────────────────────────────────────────────────

    @staticmethod
    def _pick_radio(clicked: FsRadio, group: tuple) -> None:
        """Enforce mutual exclusion within a radio group."""
        for btn in group:
            if btn is not clicked:
                btn.set_checked(False)
        clicked.set_checked(True)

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
        """Seed editors from current section combos (least surprise).

        Called the first time 'varies' is toggled on, and any time the toggle
        switches from OFF to ON (so the editors always reflect the latest
        base-section choice and geometry-derived member lengths).
        """
        col = self.column_section.value()
        raf = self.rafter_section.value()
        col_total = self._estimate_col_length()
        raf_total = self._estimate_raf_length()
        self.column_editor.set_total_length(col_total)
        self.rafter_editor.set_total_length(raf_total)
        self.column_editor.set_base(col)
        self.rafter_editor.set_base(raf)
        self.column_editor.set_segments(default_segs(col_total, col))
        self.rafter_editor.set_segments(default_segs(raf_total, raf))

    def _estimate_col_length(self) -> float:
        return max(self.eave.value(), 0.5)

    def _estimate_raf_length(self) -> float:
        span = max(self.span.value(), 0.5)
        pitch_l = math.radians(max(self.pitch_l.value(), 0.1))
        if self.roof_type.value() == "mono":
            return span / max(math.cos(pitch_l), 0.01)
        # Asymmetric-safe: compute exact left-rafter length from actual apex_x.
        # span/2 is only correct when pitch_l == pitch_r; using it for asymmetric
        # gables causes validate_layout_length to throw inside _apply_stiffener_segments.
        pitch_r = math.radians(max(self.pitch_r.value(), 0.1))
        tan_l = math.tan(pitch_l)
        tan_r = math.tan(pitch_r)
        apex_x = (span * tan_r / (tan_l + tan_r)) if (tan_l + tan_r) > 1e-9 else span / 2.0
        return apex_x / max(math.cos(pitch_l), 0.01)

    def _radio_value(self) -> tuple[str, str]:
        """Return (left_base, right_base) as strings: 'pinned', 'fixed', or 'partial'."""
        def _val(pinned, fixed, partial) -> str:
            if fixed.is_checked():
                return "fixed"
            if partial.is_checked():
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
        is_mono = self.roof_type.value() == "mono"
        left_base, right_base = self._radio_value()
        try:
            fixity = float(self.fixity_pct.text())
        except ValueError:
            fixity = 0.0
        base = {
            "span":           self.span.value(),
            "eave_height":    self.eave.value(),
            "roof_pitch":     self.pitch_l.value(),
            "roof_pitch_2":   None if is_mono else self.pitch_r.value(),
            "bay_spacing":    self.bay_spacing.value(),
            "building_depth": self.building_depth.value(),
            "roof_type":      self.roof_type.value(),
            "column_section": self.column_section.value(),
            "rafter_section": self.rafter_section.value(),
            "left_base":      left_base,
            "right_base":     right_base,
            "fixity_percent": fixity,
            "sls_partial_only": self.sls_partial_only.is_checked(),
        }
        if self.stiffeners_enabled.is_checked():
            base["column_layout"] = self.column_editor.get_layout()
            base["rafter_layout"] = self.rafter_editor.get_layout()
        base["canopy_left"] = self.canopy_left.get_config()
        base["canopy_right"] = self.canopy_right.get_config()
        return base
