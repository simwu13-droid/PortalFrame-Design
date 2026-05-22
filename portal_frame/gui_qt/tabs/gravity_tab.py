"""Gravity load tab — dead and live roof/wall loads."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.theme import FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledLineEdit


class GravityTab(QWidget):
    """Dead and live load inputs."""

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("GRAVITY LOADS")
        header.setFont(FONT_HEADER)
        layout.addWidget(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.dead_roof = LabeledLineEdit("Dead — roof (SDL)", default="0.20", unit="kPa")
        self.dead_wall = LabeledLineEdit("Dead — wall", default="0.10", unit="kPa")
        self.live_roof = LabeledLineEdit("Live — roof (Q)", default="0.25", unit="kPa")
        for row, w in enumerate([self.dead_roof, self.dead_wall, self.live_roof]):
            grid.addWidget(w, row, 0)
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())
        layout.addLayout(grid)
        layout.addStretch(1)

    def get_inputs(self) -> dict:
        return {
            "dead_load_roof": self.dead_roof.get(),
            "dead_load_wall": self.dead_wall.get(),
            "live_load_roof": self.live_roof.get(),
        }

    def get_state(self) -> dict:
        return {
            "dead_load_roof": self.dead_roof.text(),
            "dead_load_wall": self.dead_wall.text(),
            "live_load_roof": self.live_roof.text(),
        }

    def set_state(self, state: dict) -> None:
        if "dead_load_roof" in state:
            self.dead_roof.set(str(state["dead_load_roof"]))
        if "dead_load_wall" in state:
            self.dead_wall.set(str(state["dead_load_wall"]))
        if "live_load_roof" in state:
            self.live_roof.set(str(state["live_load_roof"]))
