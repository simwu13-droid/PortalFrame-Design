"""Deflection Limits tab — apex deflection + eave drift + canopy tip limits."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.theme import COLORS, FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledLineEdit


class DeflectionLimitsTab(QWidget):
    """SLS deflection limit inputs.

    Sections:
    - APEX DEFLECTION (vertical) — span/X for wind and earthquake.
    - EAVE DRIFT (horizontal) — h/X for wind and earthquake.
    - CANOPY TIP (vertical) — P/X for wind and earthquake.
      Hidden until at least one canopy is enabled; call
      set_canopy_enabled(True) to show it.
    """

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        def _grid() -> QGridLayout:
            g = QGridLayout()
            g.setHorizontalSpacing(8)
            g.setVerticalSpacing(6)
            return g

        # ── Apex deflection ──────────────────────────────────────────────────
        apex_header = QLabel("APEX DEFLECTION  (vertical)")
        apex_header.setFont(FONT_HEADER)
        layout.addWidget(apex_header)

        apex_grid = _grid()
        self.apex_wind = LabeledLineEdit("Wind limit   span /", default="180")
        self.apex_eq   = LabeledLineEdit("EQ limit     span /", default="360")
        apex_grid.addWidget(self.apex_wind, 0, 0)
        apex_grid.addWidget(self.apex_eq,   1, 0)
        layout.addLayout(apex_grid)

        # ── Eave drift ───────────────────────────────────────────────────────
        drift_header = QLabel("EAVE DRIFT  (horizontal)")
        drift_header.setFont(FONT_HEADER)
        layout.addWidget(drift_header)

        drift_grid = _grid()
        self.drift_wind = LabeledLineEdit("Wind limit   h /", default="150")
        self.drift_eq   = LabeledLineEdit("EQ limit     h /",  default="300")
        drift_grid.addWidget(self.drift_wind, 0, 0)
        drift_grid.addWidget(self.drift_eq,   1, 0)
        layout.addLayout(drift_grid)

        # ── Canopy tip (hidden until canopy is enabled) ──────────────────────
        self._canopy_header = QLabel("CANOPY TIP  (vertical)")
        self._canopy_header.setFont(FONT_HEADER)
        layout.addWidget(self._canopy_header)

        self._canopy_section = QWidget()
        canopy_grid = _grid()
        self.canopy_wind = LabeledLineEdit("Wind limit   P /", default="120")
        self.canopy_eq   = LabeledLineEdit("EQ limit     P /",  default="240")
        canopy_grid.addWidget(self.canopy_wind, 0, 0)
        canopy_grid.addWidget(self.canopy_eq,   1, 0)
        canopy_layout = QVBoxLayout(self._canopy_section)
        canopy_layout.setContentsMargins(0, 0, 0, 0)
        canopy_layout.addLayout(canopy_grid)
        layout.addWidget(self._canopy_section)

        # Hidden until a canopy is actually enabled
        self._canopy_header.setVisible(False)
        self._canopy_section.setVisible(False)

        layout.addStretch(1)

        for w in (self.apex_wind, self.apex_eq,
                  self.drift_wind, self.drift_eq,
                  self.canopy_wind, self.canopy_eq):
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())

    # ── Public API ───────────────────────────────────────────────────────────

    def set_canopy_enabled(self, enabled: bool) -> None:
        """Show or hide the Canopy Tip section."""
        self._canopy_header.setVisible(enabled)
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
