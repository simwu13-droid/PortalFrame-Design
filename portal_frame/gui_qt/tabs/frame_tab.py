"""Frame tab — geometry inputs + section combos + Render/Analyse buttons.

Owns no analysis logic. Exposes:
- get_inputs() returning a dict of current values.
- render_requested / analyse_requested Qt signals wired by app.py.
"""
from __future__ import annotations

from typing import Iterable

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledCombo, LabeledLineEdit


class FrameTab(QWidget):
    """Frame tab — geometry + sections + Render/Analyse buttons."""

    render_requested = Signal()
    analyse_requested = Signal()

    def __init__(
        self,
        sections: Iterable[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        section_list = list(sections)
        first = section_list[0] if section_list else ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        geom_header = QLabel("GEOMETRY")
        geom_header.setFont(FONT_HEADER)
        layout.addWidget(geom_header)

        geom_grid = QGridLayout()
        geom_grid.setHorizontalSpacing(8)
        geom_grid.setVerticalSpacing(6)

        self.span = LabeledLineEdit("Span", default="20.0", unit="m")
        self.eave = LabeledLineEdit("Eave height", default="6.0", unit="m")
        self.pitch_l = LabeledLineEdit("Pitch (L)", default="10.0", unit="deg")
        self.pitch_r = LabeledLineEdit("Pitch (R)", default="10.0", unit="deg")
        self.bay_spacing = LabeledLineEdit("Bay spacing", default="6.0", unit="m")
        self.building_depth = LabeledLineEdit("Building depth", default="30.0", unit="m")
        self.roof_type = LabeledCombo(
            "Roof type", values=["gable", "mono"], default="gable")

        for row, w in enumerate(
            [self.span, self.eave, self.pitch_l, self.pitch_r, self.bay_spacing,
             self.building_depth, self.roof_type]
        ):
            geom_grid.addWidget(w, row, 0)
        layout.addLayout(geom_grid)

        self.roof_type.value_changed.connect(self._on_roof_type_changed)

        # Auto-render on any input change (debounced so mid-typing doesn't thrash).
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(350)
        self._render_timer.timeout.connect(self.render_requested.emit)

        for w in (self.span, self.eave, self.pitch_l, self.pitch_r,
                  self.bay_spacing, self.building_depth):
            w.value_changed.connect(self._schedule_render)

        sec_header = QLabel("MEMBER SECTIONS")
        sec_header.setFont(FONT_HEADER)
        layout.addWidget(sec_header)

        self.column_section = LabeledCombo(
            "Column", values=section_list, default=first
        )
        self.rafter_section = LabeledCombo(
            "Rafter", values=section_list, default=first
        )
        layout.addWidget(self.column_section)
        layout.addWidget(self.rafter_section)
        self.column_section.value_changed.connect(self._schedule_render)
        self.rafter_section.value_changed.connect(self._schedule_render)

        # --- Loads group ----------------------------------------------
        load_header = QLabel("LOADS")
        load_header.setFont(FONT_HEADER)
        layout.addWidget(load_header)

        load_grid = QGridLayout()
        load_grid.setHorizontalSpacing(8)
        load_grid.setVerticalSpacing(6)

        self.dead_roof = LabeledLineEdit("Dead — roof", default="0.20", unit="kPa")
        self.dead_wall = LabeledLineEdit("Dead — wall", default="0.10", unit="kPa")
        self.live_roof = LabeledLineEdit("Live — roof", default="0.25", unit="kPa")
        for row, w in enumerate([self.dead_roof, self.dead_wall, self.live_roof]):
            load_grid.addWidget(w, row, 0)
        layout.addLayout(load_grid)

        layout.addStretch(1)

        self.analyse_button = QPushButton("Analyse")
        self.analyse_button.clicked.connect(self.analyse_requested.emit)
        layout.addWidget(self.analyse_button)

    def _schedule_render(self) -> None:
        self._render_timer.start()

    def _on_roof_type_changed(self, value: str) -> None:
        is_mono = value == "mono"
        self.pitch_l._label.setText("Roof pitch" if is_mono else "Pitch (L)")
        self.pitch_r.setVisible(not is_mono)
        self._render_timer.stop()
        self.render_requested.emit()  # Immediate — discrete selection change.

    def get_inputs(self) -> dict:
        """Return current input values as a dict."""
        is_mono = self.roof_type.get() == "mono"
        return {
            "span": self.span.get(),
            "eave_height": self.eave.get(),
            "roof_pitch": self.pitch_l.get(),
            "roof_pitch_2": None if is_mono else self.pitch_r.get(),
            "bay_spacing": self.bay_spacing.get(),
            "building_depth": self.building_depth.get(),
            "roof_type": self.roof_type.get(),
            "column_section": self.column_section.get(),
            "rafter_section": self.rafter_section.get(),
            "dead_load_roof": self.dead_roof.get(),
            "dead_load_wall": self.dead_wall.get(),
            "live_load_roof": self.live_roof.get(),
        }
