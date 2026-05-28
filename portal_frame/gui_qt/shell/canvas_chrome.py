"""CanvasChrome — persistent toolbar above the viewport.

Replaces the floating HUD wholesale. Layout:
  [LoadCaseSelect] [case description] ─── [Dims|Loads|Moment|delta] [UTIL Off|SLS|ULS] [< Results]

Emits granular signals for every control so the app can wire each one
to the relevant slot:
  - load_case_changed(str)
  - layers_changed(dict)   — {"dims": bool, "loads": bool, "moment": bool, "defl": bool}
  - util_changed(str)      — "off" | "sls" | "uls"
  - results_toggled()      — show/hide right results rail

Note: Qt QSS does NOT support ``letter-spacing`` or ``font-variant-numeric``
(silently ignored). Letter spacing is applied programmatically via QFont
``setLetterSpacing(QFont.SpacingType.PercentageSpacing, ...)``.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from portal_frame.gui_qt.widgets.fs.button import FsBtnGhost
from portal_frame.gui_qt.widgets.fs.segmented import FsSegmented
from portal_frame.gui_qt.widgets.fs.select import FsSelect
from portal_frame.gui_qt.widgets.fs.tokens import FONTS, T


def _font(family: str, size_px: float, *,
          weight: int = QFont.Weight.Normal,
          letter_spacing_percent: float | None = None,
          uppercase: bool = False) -> QFont:
    """Build a QFont with optional letter spacing (QSS can't do letter spacing)."""
    f = QFont(family)
    f.setPixelSize(int(round(size_px)))
    f.setWeight(weight)
    if letter_spacing_percent is not None:
        # PercentageSpacing: 100 = normal. 108 == 0.08em.
        f.setLetterSpacing(
            QFont.SpacingType.PercentageSpacing,
            100.0 + float(letter_spacing_percent),
        )
    if uppercase:
        f.setCapitalization(QFont.Capitalization.AllUppercase)
    return f


class CanvasChrome(QWidget):
    """Persistent toolbar that sits above the FrameCanvas viewport."""

    load_case_changed = Signal(str)
    layers_changed = Signal(dict)
    util_changed = Signal(str)
    results_toggled = Signal()

    # --- New signals added for missing toolbar controls (Bug #2) ----------
    fit_requested      = Signal()
    scale_up_requested = Signal()
    scale_down_requested = Signal()
    normalize_requested  = Signal()
    nodes_toggled      = Signal(bool)
    reactions_toggled  = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CanvasChrome")

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)

        # --- Load-case selector (placeholder options; app.set_load_cases overrides)
        self.load_case_sel = FsSelect(
            value="G",
            options=[{"value": "G", "label": "G  Dead Load", "detail": ""}],
        )
        self.load_case_sel.value_changed.connect(self.load_case_changed.emit)
        h.addWidget(self.load_case_sel)

        # --- Case description (small uppercase steel-03 label)
        self._desc = QLabel("")
        self._desc.setFont(_font(
            FONTS["detail"], 10.5,
            letter_spacing_percent=8.0,  # ~0.08em
        ))
        self._desc.setStyleSheet(f"color: {T['steel03']};")
        h.addWidget(self._desc)

        h.addStretch(1)

        # --- Layer toggle group (multi-select segmented)
        self.layer_group = _LayerGroup(self)
        self.layer_group.layers_changed.connect(self.layers_changed.emit)
        h.addWidget(self.layer_group)

        h.addWidget(_VRule())

        # --- Util segmented (Off / SLS / ULS)
        self.util_seg = FsSegmented(value="off", options=[
            {"value": "off", "label": "Off"},
            {"value": "sls", "label": "SLS"},
            {"value": "uls", "label": "ULS"},
        ])
        self.util_seg.value_changed.connect(self.util_changed.emit)
        h.addWidget(_LabelledSeg("UTIL", self.util_seg))

        h.addWidget(_VRule())

        # --- Fit (zoom-extents) button ----------------------------------
        self.fit_btn = FsBtnGhost("⊡", dense=True)
        self.fit_btn.setToolTip("Fit view (zoom extents)")
        self.fit_btn.clicked.connect(self.fit_requested.emit)
        h.addWidget(self.fit_btn)

        # --- Nodes toggle -----------------------------------------------
        self.nodes_btn = FsBtnGhost("Nod", dense=True)
        self.nodes_btn.setToolTip("Toggle node labels")
        self._nodes_on = True
        self.nodes_btn.clicked.connect(self._on_nodes_toggle)
        h.addWidget(self.nodes_btn)

        # --- Reactions toggle -------------------------------------------
        self.react_btn = FsBtnGhost("Rxn", dense=True)
        self.react_btn.setToolTip("Toggle reaction arrows")
        self._react_on = False
        self.react_btn.clicked.connect(self._on_react_toggle)
        h.addWidget(self.react_btn)

        h.addWidget(_VRule())

        # --- Scale controls: [−] [Norm] [+] ----------------------------
        self._scale_minus = FsBtnGhost("−", dense=True)
        self._scale_minus.setToolTip("Scale diagram down")
        self._scale_minus.clicked.connect(self.scale_down_requested.emit)
        h.addWidget(self._scale_minus)

        self._norm_btn = FsBtnGhost("Norm", dense=True)
        self._norm_btn.setToolTip("Reset diagram scale")
        self._norm_btn.clicked.connect(self.normalize_requested.emit)
        h.addWidget(self._norm_btn)

        self._scale_plus = FsBtnGhost("+", dense=True)
        self._scale_plus.setToolTip("Scale diagram up")
        self._scale_plus.clicked.connect(self.scale_up_requested.emit)
        h.addWidget(self._scale_plus)

        h.addWidget(_VRule())

        # --- Results toggle button
        self.results_btn = QPushButton("‹ Results")
        self.results_btn.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent; color: {T['steel04']};"
            f"  border: 1px solid {T['rule']}; border-radius: 2px;"
            f"  padding: 5px 10px;"
            f"  font-family: '{FONTS['text']}'; font-size: 12px;"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.04); color: {T['white']}; }}"
        )
        self.results_btn.clicked.connect(self.results_toggled.emit)
        h.addWidget(self.results_btn)

    # --- Public API -----------------------------------------------------

    def set_description(self, text: str) -> None:
        """Set the small description label next to the load-case selector."""
        self._desc.setText((text or "").upper())

    def set_load_cases(self, cases: list[dict]) -> None:
        """Replace the load-case selector's options. Items: {value, label, detail?}."""
        self.load_case_sel.set_options(cases)

    def set_load_case(self, value: str) -> None:
        """Programmatically select a load case (does not emit if unchanged)."""
        self.load_case_sel.set_value(value)

    def current_load_case(self) -> str:
        return self.load_case_sel.value()

    def layer_state(self) -> dict:
        """Current dict of layer visibility flags."""
        return dict(self.layer_group._state)  # noqa: SLF001

    def util_mode(self) -> str:
        return self.util_seg.value()

    # --- Toggle helpers (Bug #2) ----------------------------------------

    def _on_nodes_toggle(self) -> None:
        self._nodes_on = not self._nodes_on
        if hasattr(self.nodes_btn, "set_active"):
            self.nodes_btn.set_active(self._nodes_on)
        self.nodes_toggled.emit(self._nodes_on)

    def _on_react_toggle(self) -> None:
        self._react_on = not self._react_on
        if hasattr(self.react_btn, "set_active"):
            self.react_btn.set_active(self._react_on)
        self.reactions_toggled.emit(self._react_on)


class _VRule(QFrame):
    """Vertical 1px separator at toolbar height."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(1)
        self.setFixedHeight(20)
        self.setStyleSheet(f"background: {T['rule']};")


class _LabelledSeg(QWidget):
    """A small uppercase label paired with a segmented control."""

    def __init__(self, label: str, seg: FsSegmented) -> None:
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        lbl = QLabel(label)
        # Letter spacing must be programmatic — Qt QSS ignores it.
        lbl.setFont(_font(
            FONTS["detail"], 9.5,
            letter_spacing_percent=10.0,  # ~0.1em
        ))
        lbl.setStyleSheet(f"color: {T['steel03']};")
        h.addWidget(lbl)
        h.addWidget(seg)


class _LayerGroup(QWidget):
    """Four-button multi-select segmented for Dims/Loads/Moment/delta."""

    layers_changed = Signal(dict)

    _ITEMS = (("dims", "Dims"), ("loads", "Loads"),
              ("moment", "Moment"), ("defl", "δ"))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("_LayerGroup")
        self._state: dict[str, bool] = {k: (k == "dims") for k, _ in self._ITEMS}

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setStyleSheet(
            f"QWidget#_LayerGroup {{"
            f"  border: 1px solid {T['rule']}; border-radius: 2px;"
            f"}}"
        )

        self._buttons: dict[str, QPushButton] = {}
        for i, (key, label) in enumerate(self._ITEMS):
            b = QPushButton(label)
            b.setProperty("layer", key)
            b.clicked.connect(lambda *_a, k=key: self._toggle(k))
            border_left = (
                f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            )
            b.setStyleSheet(self._style(active=self._state[key], border_left=border_left))
            self._buttons[key] = b
            h.addWidget(b)

    @staticmethod
    def _style(*, active: bool, border_left: str) -> str:
        bg = "rgba(255,255,255,0.08)" if active else "transparent"
        fg = T["white"] if active else T["steel04"]
        weight = 500 if active else 400
        return (
            f"QPushButton {{"
            f"  background: {bg}; color: {fg}; border: none;"
            f"  {border_left}"
            f"  padding: 5px 10px;"
            f"  font-family: '{FONTS['text']}'; font-size: 11.5px;"
            f"  font-weight: {weight};"
            f"}}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.06); }}"
        )

    def _toggle(self, key: str) -> None:
        self._state[key] = not self._state[key]
        for i, (k, _) in enumerate(self._ITEMS):
            border_left = (
                f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            )
            self._buttons[k].setStyleSheet(
                self._style(active=self._state[k], border_left=border_left)
            )
        self.layers_changed.emit(dict(self._state))

    def set_state(self, state: dict) -> None:
        """Bulk update — only known keys are applied, others left alone."""
        for k in self._state:
            if k in state:
                self._state[k] = bool(state[k])
        for i, (k, _) in enumerate(self._ITEMS):
            border_left = (
                f"border-left: 1px solid {T['rule']};" if i else "border-left: none;"
            )
            self._buttons[k].setStyleSheet(
                self._style(active=self._state[k], border_left=border_left)
            )
