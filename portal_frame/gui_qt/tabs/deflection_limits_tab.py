"""Deflection Limits tab — apex deflection + eave drift + canopy tip limits."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs import FsField, FsSection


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

        self.apex_wind  = FsField("Apex δy — wind   span /",  value=180, unit="",
                                  step=10, minimum=10, maximum=9999)
        self.apex_eq    = FsField("Apex δy — EQ     span /",  value=360, unit="",
                                  step=10, minimum=10, maximum=9999)
        self.apex_dead  = FsField("Apex δy — dead   span /",  value=300, unit="",
                                  step=10, minimum=10, maximum=9999)
        self.drift_wind = FsField("Eave drift — wind   h /",  value=150, unit="",
                                  step=10, minimum=10, maximum=9999)
        self.drift_eq   = FsField("Eave drift — EQ     h /",  value=300, unit="",
                                  step=10, minimum=10, maximum=9999)
        for w in (self.apex_wind, self.apex_eq, self.apex_dead,
                  self.drift_wind, self.drift_eq):
            sls.addWidget(w)

        # Canopy tip section — hidden until a canopy is enabled.
        self._canopy_section = FsSection("Canopy tip")
        layout.addWidget(self._canopy_section)
        self.canopy_wind = FsField("Canopy tip — wind   P /", value=120, unit="",
                                   step=10, minimum=10, maximum=9999)
        self.canopy_eq   = FsField("Canopy tip — EQ     P /", value=240, unit="",
                                   step=10, minimum=10, maximum=9999)
        self._canopy_section.addWidget(self.canopy_wind)
        self._canopy_section.addWidget(self.canopy_eq)
        self._canopy_section.setVisible(False)

        layout.addStretch(1)

        for w in (self.apex_wind, self.apex_eq, self.apex_dead,
                  self.drift_wind, self.drift_eq,
                  self.canopy_wind, self.canopy_eq):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ── Public API ───────────────────────────────────────────────────────────

    def set_canopy_enabled(self, enabled: bool) -> None:
        """Show or hide the Canopy Tip section."""
        self._canopy_section.setVisible(enabled)

    def get_inputs(self) -> dict:
        return {
            "apex_limit_wind":       int(self.apex_wind.value() or 180),
            "apex_limit_eq":         int(self.apex_eq.value() or 360),
            "apex_limit_dead":       int(self.apex_dead.value() or 300),
            "drift_limit_wind":      int(self.drift_wind.value() or 150),
            "drift_limit_eq":        int(self.drift_eq.value() or 300),
            "canopy_tip_ratio_wind": int(self.canopy_wind.value() or 120),
            "canopy_tip_ratio_eq":   int(self.canopy_eq.value() or 240),
        }

    def get_state(self) -> dict:
        return {
            "apex_limit_wind":  self.apex_wind.text(),
            "apex_limit_eq":    self.apex_eq.text(),
            "apex_limit_dead":  self.apex_dead.text(),
            "drift_limit_wind": self.drift_wind.text(),
            "drift_limit_eq":   self.drift_eq.text(),
            "canopy_tip_wind":  self.canopy_wind.text(),
            "canopy_tip_eq":    self.canopy_eq.text(),
        }

    def set_state(self, state: dict) -> None:
        if "apex_limit_wind"  in state: self.apex_wind.set(str(state["apex_limit_wind"]))
        if "apex_limit_eq"    in state: self.apex_eq.set(str(state["apex_limit_eq"]))
        if "apex_limit_dead"  in state: self.apex_dead.set(str(state["apex_limit_dead"]))
        if "drift_limit_wind" in state: self.drift_wind.set(str(state["drift_limit_wind"]))
        if "drift_limit_eq"   in state: self.drift_eq.set(str(state["drift_limit_eq"]))
        if "canopy_tip_wind"  in state: self.canopy_wind.set(str(state["canopy_tip_wind"]))
        if "canopy_tip_eq"    in state: self.canopy_eq.set(str(state["canopy_tip_eq"]))
