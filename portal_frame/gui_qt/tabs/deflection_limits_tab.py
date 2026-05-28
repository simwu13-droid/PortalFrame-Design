"""Deflection Limits tab — apex deflection + eave drift + canopy tip limits."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets import LabeledLineEdit
from portal_frame.gui_qt.widgets.fs import FsSection


class DeflectionLimitsTab(QWidget):
    """SLS deflection limit inputs.

    Sections:
    - SLS limits — apex (span/X) and drift (h/X) for wind and earthquake.
    - Canopy tip — P/X for wind and earthquake. Hidden until at least one
      canopy is enabled; call set_canopy_enabled(True) to show it.
    """

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        sls = FsSection("SLS limits")
        layout.addWidget(sls)

        self.apex_wind = LabeledLineEdit("Apex δy — wind   span /", default="180")
        self.apex_eq   = LabeledLineEdit("Apex δy — EQ     span /", default="360")
        self.drift_wind = LabeledLineEdit("Eave drift — wind   h /", default="150")
        self.drift_eq   = LabeledLineEdit("Eave drift — EQ     h /",  default="300")
        for w in (self.apex_wind, self.apex_eq, self.drift_wind, self.drift_eq):
            sls.addWidget(w)

        # Canopy tip section — hidden until a canopy is enabled.
        self._canopy_section = FsSection("Canopy tip")
        layout.addWidget(self._canopy_section)
        self.canopy_wind = LabeledLineEdit("Canopy tip — wind   P /", default="120")
        self.canopy_eq   = LabeledLineEdit("Canopy tip — EQ     P /",  default="240")
        self._canopy_section.addWidget(self.canopy_wind)
        self._canopy_section.addWidget(self.canopy_eq)
        self._canopy_section.setVisible(False)

        layout.addStretch(1)

        for w in (self.apex_wind, self.apex_eq,
                  self.drift_wind, self.drift_eq,
                  self.canopy_wind, self.canopy_eq):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ── Public API ───────────────────────────────────────────────────────────

    def set_canopy_enabled(self, enabled: bool) -> None:
        """Show or hide the Canopy Tip section."""
        self._canopy_section.setVisible(enabled)

    def get_inputs(self) -> dict:
        return {
            "apex_limit_wind":       int(self.apex_wind.get() or 180),
            "apex_limit_eq":         int(self.apex_eq.get() or 360),
            "drift_limit_wind":      int(self.drift_wind.get() or 150),
            "drift_limit_eq":        int(self.drift_eq.get() or 300),
            "canopy_tip_ratio_wind": int(self.canopy_wind.get() or 120),
            "canopy_tip_ratio_eq":   int(self.canopy_eq.get() or 240),
        }

    def get_state(self) -> dict:
        return {
            "apex_limit_wind":  self.apex_wind.text(),
            "apex_limit_eq":    self.apex_eq.text(),
            "drift_limit_wind": self.drift_wind.text(),
            "drift_limit_eq":   self.drift_eq.text(),
            "canopy_tip_wind":  self.canopy_wind.text(),
            "canopy_tip_eq":    self.canopy_eq.text(),
        }

    def set_state(self, state: dict) -> None:
        if "apex_limit_wind"  in state: self.apex_wind.set(str(state["apex_limit_wind"]))
        if "apex_limit_eq"    in state: self.apex_eq.set(str(state["apex_limit_eq"]))
        if "drift_limit_wind" in state: self.drift_wind.set(str(state["drift_limit_wind"]))
        if "drift_limit_eq"   in state: self.drift_eq.set(str(state["drift_limit_eq"]))
        if "canopy_tip_wind"  in state: self.canopy_wind.set(str(state["canopy_tip_wind"]))
        if "canopy_tip_eq"    in state: self.canopy_eq.set(str(state["canopy_tip_eq"]))
