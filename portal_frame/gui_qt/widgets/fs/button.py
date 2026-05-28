"""FsBtnPrimary / FsBtnGhost — the two button variants.

Primary = energy bg, steel01 text. The ONLY widget allowed to fill with
energy. Use sparingly — typically one per surface (the main CTA).

Ghost = transparent bg, steel04 text, hairline border. Use for
everything else: secondary actions, toggles, menubar promotions.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QWidget

from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class FsBtnPrimary(QPushButton):
    def __init__(self, text: str, dense: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        padding = "7px 14px" if dense else "11px 18px"
        size = "12px" if dense else "14px"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: {T['energy']};"
            f"  color: {T['steel01']};"
            f"  border: none; border-radius: 2px;"
            f"  padding: {padding};"
            f"  font-family: '{FONTS['display']}';"
            f"  font-size: {size};"
            f"  font-weight: 500;"
            f"}}"
            f"QPushButton:hover {{ background: {T['energy_hover']}; }}"
            f"QPushButton:disabled {{"
            f"  background: {T['steel02']};"
            f"  color: {T['steel03']};"
            f"}}"
        )


class FsBtnGhost(QPushButton):
    def __init__(self, text: str, active: bool = False, dense: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dense = dense
        self.set_active(active)

    def set_active(self, on: bool) -> None:
        padding = "5px 10px" if self._dense else "6px 12px"
        size = "11.5px" if self._dense else "12.5px"
        bg = "rgba(255,255,255,0.08)" if on else "transparent"
        fg = T["white"] if on else T["steel04"]
        border = T["steel03"] if on else T["rule"]
        weight = 500 if on else 400
        self.setStyleSheet(
            f"QPushButton {{"
            f"  background: {bg};"
            f"  color: {fg};"
            f"  border: 1px solid {border};"
            f"  border-radius: 2px;"
            f"  padding: {padding};"
            f"  font-family: '{FONTS['text']}';"
            f"  font-size: {size};"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); }}"
        )
