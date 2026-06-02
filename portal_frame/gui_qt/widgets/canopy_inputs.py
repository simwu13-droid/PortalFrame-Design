# portal_frame/gui_qt/widgets/canopy_inputs.py
"""Per-side canopy input widget for the Frame tab.

One CanopyInputs per side ("left"/"right"): an enable checkbox plus the
five CanopyConfig fields, with a live tip-height label. Kept out of
frame_tab.py to stay under the file-size budget.
"""
from __future__ import annotations

import math
from typing import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QGridLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.theme import COLORS
from portal_frame.gui_qt.widgets import LabeledCombo, LabeledLineEdit
from portal_frame.models.geometry import CanopyConfig


class CanopyInputs(QWidget):
    """Enable checkbox + canopy geometry fields for one side."""

    # Emitted when the enable checkbox toggles (carries the new state).
    toggled = Signal(bool)
    # Emitted on any field edit (geometry changed while enabled).
    changed = Signal()

    def __init__(
        self,
        side: str,
        section_names: Iterable[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.side = side
        names = list(section_names)
        first = names[0] if names else ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.enable_check = QCheckBox(f"{side.title()} canopy")
        layout.addWidget(self.enable_check)

        self._fields = QWidget()
        grid = QGridLayout(self._fields)
        grid.setContentsMargins(16, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)

        self.attach_height = LabeledLineEdit("Attach height", default="6.0", unit="m")
        self.projection = LabeledLineEdit("Projection (wc)", default="2.4", unit="m")
        self.pitch = LabeledLineEdit("Pitch", default="5.0", unit="deg")
        self.section = LabeledCombo("Section", values=names, default=first)
        self.le_factor = LabeledLineEdit("Le factor", default="1.0")
        for row, w in enumerate(
            [self.attach_height, self.projection, self.pitch,
             self.section, self.le_factor]
        ):
            grid.addWidget(w, row, 0)

        self.tip_label = QLabel("Tip height: —")
        self.tip_label.setStyleSheet(f"color: {COLORS['fg_dim']};")
        grid.addWidget(self.tip_label, 5, 0)

        layout.addWidget(self._fields)
        self._fields.setVisible(False)

        self._eave_height: float = float("inf")

        self.enable_check.toggled.connect(self._on_toggle)
        for w in (self.attach_height, self.projection, self.pitch, self.le_factor):
            w.value_changed.connect(self._on_field_changed)
        self.section.value_changed.connect(lambda *_: self.changed.emit())

    # --- public API ------------------------------------------------------

    def set_eave_height(self, h: float) -> None:
        """Update the eave height used for attach-height validation."""
        self._eave_height = h
        self.refresh_tip_label()

    def get_config(self) -> CanopyConfig:
        """Return the current CanopyConfig for this side."""
        return CanopyConfig(
            enabled=self.enable_check.isChecked(),
            attach_height=self.attach_height.get(),
            projection=self.projection.get(),
            pitch_deg=self.pitch.get(),
            section_name=self.section.get(),
            le_factor=self.le_factor.get() or 1.0,
        )

    def set_config(self, cfg: CanopyConfig) -> None:
        """Populate the widget from a CanopyConfig (used by persistence)."""
        self.attach_height.set(f"{cfg.attach_height:g}")
        self.projection.set(f"{cfg.projection:g}")
        self.pitch.set(f"{cfg.pitch_deg:g}")
        self.section.set(cfg.section_name)
        self.le_factor.set(f"{cfg.le_factor:g}")
        self.enable_check.setChecked(bool(cfg.enabled))
        self.refresh_tip_label()

    def refresh_tip_label(self) -> None:
        """Recompute and display the derived tip height."""
        if not self.enable_check.isChecked():
            self.tip_label.setText("Tip height: —")
            self.attach_height.edit.setStyleSheet("")
            return
        if self.attach_height.get() > self._eave_height + 1e-6:
            self.tip_label.setText("ERROR: attach height > eave height")
            self.tip_label.setStyleSheet(f"color: {COLORS['dc_fail']};")
            self.attach_height.edit.setStyleSheet(
                "QLineEdit { color: #f44747; border: 1px solid #f44747; }")
            return
        self.attach_height.edit.setStyleSheet("")
        tip = self.attach_height.get() - self.projection.get() * math.tan(
            math.radians(self.pitch.get())
        )
        ok = tip >= 2.1
        state = "clearance ok" if ok else "LOW CLEARANCE"
        color = COLORS["fg_dim"] if ok else COLORS["dc_fail"]
        self.tip_label.setText(f"Tip height: {tip:.2f} m  ({state})")
        self.tip_label.setStyleSheet(f"color: {color};")

    # --- internal --------------------------------------------------------

    def _on_toggle(self, on: bool) -> None:
        self._fields.setVisible(on)
        self.refresh_tip_label()
        self.toggled.emit(on)

    def _on_field_changed(self, *_) -> None:
        self.refresh_tip_label()
        self.changed.emit()
