"""Gravity load tab — dead and live roof/wall loads."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from portal_frame.gui_qt.widgets.fs import FsField, FsSection


class GravityTab(QWidget):
    """Dead and live load inputs."""

    inputs_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        section = FsSection("Gravity loads", right_text="AS/NZS 1170.1")
        layout.addWidget(section)

        self.dead_roof = FsField("Dead — roof (SDL)", value=0.20, unit="kPa",
                                 step=0.01, minimum=0.0, maximum=10.0)
        self.dead_wall = FsField("Dead — wall", value=0.10, unit="kPa",
                                 step=0.01, minimum=0.0, maximum=10.0)
        self.live_roof = FsField("Live — roof (Q)", value=0.25, unit="kPa",
                                 step=0.01, minimum=0.0, maximum=10.0)
        for w in (self.dead_roof, self.dead_wall, self.live_roof):
            section.addWidget(w)
            w.value_changed.connect(lambda *_: self.inputs_changed.emit())
        layout.addStretch(1)

    def get_inputs(self) -> dict:
        return {
            "dead_load_roof": self.dead_roof.value(),
            "dead_load_wall": self.dead_wall.value(),
            "live_load_roof": self.live_roof.value(),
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
