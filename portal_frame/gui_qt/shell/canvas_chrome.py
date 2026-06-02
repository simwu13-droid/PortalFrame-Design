"""CanvasChrome — persistent toolbar above the viewport.

Replaces the floating HUD wholesale. Layout (left → right):
  [LoadCaseSelect] [case desc] ───
      [Dims Node Mem] | [L M V N R D SLS ULS] | [Fit] | [− Norm +] | [Hide results ›]

Two grouped toggle strips drive the canvas:
  - Annotations group: Dims · Node · Mem  → layers_changed(dict)
  - Diagram/overlay group: L(oads) · M(oment) · V(shear) · N(axial) ·
    R(eactions) · D(eflection) · SLS · ULS
      · the diagram/overlay keys feed layers_changed(dict)
      · SLS / ULS are mutually exclusive and feed util_changed(str)

Emitted signals:
  - load_case_changed(str)
  - layers_changed(dict)   — {"dims","loads","moment","defl","nodes",
                              "members","reactions","shear","axial"} → bool
  - util_changed(str)      — "off" | "sls" | "uls"
  - results_toggled()      — show/hide right results rail
  - fit_requested(), scale_up_requested(), scale_down_requested(),
    normalize_requested()

Note: Qt QSS does NOT support ``letter-spacing`` (silently ignored). Letter
spacing is applied programmatically via QFont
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
from portal_frame.gui_qt.widgets.fs.select import FsSelect
from portal_frame.gui_qt.widgets.fs.tokens import FONTS, T


# Annotation toggles: layer-state keys → button labels.
_ANNOT_ITEMS = (
    ("dims", "Dims"), ("nodes", "Node"), ("members", "Mem"),
)
# Diagram / overlay toggles. "sls"/"uls" are util-mode keys (mutually
# exclusive); the rest are layer-state keys.
_DIAG_ITEMS = (
    ("loads", "L"), ("moment", "M"), ("shear", "V"), ("axial", "N"),
    ("reactions", "R"), ("defl", "D"), ("sls", "SLS"), ("uls", "ULS"),
)
# Layer-state keys carried in the layers_changed(dict) payload.
_LAYER_KEYS = (
    "dims", "nodes", "members",
    "loads", "moment", "shear", "axial", "reactions", "defl",
)
# Util keys live in the diagram group but route to util_changed instead.
_UTIL_KEYS = ("sls", "uls")

_DEFAULTS = {
    "dims": True, "nodes": True, "members": True,
    "loads": False, "moment": False, "shear": False, "axial": False,
    "reactions": False, "defl": False,
    "sls": False, "uls": False,
}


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

    fit_requested      = Signal()
    scale_up_requested = Signal()
    scale_down_requested = Signal()
    normalize_requested  = Signal()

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

        # --- Annotation toggle group: Dims · Node · Mem
        self.annot_group = _ToggleGroup(_ANNOT_ITEMS, _DEFAULTS, self)
        self.annot_group.toggled.connect(self._on_annot_toggled)
        h.addWidget(self.annot_group)

        h.addWidget(_VRule())

        # --- Diagram / overlay group: L M V N R D SLS ULS
        self.diag_group = _ToggleGroup(_DIAG_ITEMS, _DEFAULTS, self)
        self.diag_group.toggled.connect(self._on_diag_toggled)
        h.addWidget(self.diag_group)

        h.addWidget(_VRule())

        # --- Fit (zoom-extents) button ----------------------------------
        self.fit_btn = FsBtnGhost("⊡", dense=True)
        self.fit_btn.setToolTip("Fit view (zoom extents)")
        self.fit_btn.clicked.connect(self.fit_requested.emit)
        h.addWidget(self.fit_btn)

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
        self._results_open = False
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

    # --- Toggle handlers ------------------------------------------------

    def _on_annot_toggled(self, key: str, active: bool) -> None:
        self.layers_changed.emit(self.layer_state())

    def _on_diag_toggled(self, key: str, active: bool) -> None:
        if key in _UTIL_KEYS:
            # SLS and ULS are mutually exclusive — turning one on clears the
            # other (silently, without re-emitting). util_mode() resolves the
            # net state, so toggling either off lands on "off".
            if active:
                other = "uls" if key == "sls" else "sls"
                if self.diag_group.is_active(other):
                    self.diag_group.set_active(other, False)
            self.util_changed.emit(self.util_mode())
        else:
            self.layers_changed.emit(self.layer_state())

    # --- Public API -----------------------------------------------------

    def set_results_open(self, open: bool) -> None:
        """Update the results toggle button label to match rail visibility."""
        self._results_open = open
        self.results_btn.setText("Hide results ›" if open else "‹ Results")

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
        """Current dict of layer visibility flags (excludes util sls/uls)."""
        out: dict[str, bool] = {}
        for k in _LAYER_KEYS:
            if self.annot_group.has(k):
                out[k] = self.annot_group.is_active(k)
            elif self.diag_group.has(k):
                out[k] = self.diag_group.is_active(k)
        return out

    def util_mode(self) -> str:
        if self.diag_group.is_active("uls"):
            return "uls"
        if self.diag_group.is_active("sls"):
            return "sls"
        return "off"


class _VRule(QFrame):
    """Vertical 1px separator at toolbar height."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(1)
        self.setFixedHeight(20)
        self.setStyleSheet(f"background: {T['rule']};")


class _ToggleGroup(QWidget):
    """Connected strip of independent toggle buttons.

    Active button = lighter-grey fill + whiter, slightly heavier text;
    inactive = transparent + steel-04 text. Emits ``toggled(key, active)``
    on every user click. Mutual-exclusion / signal routing is the owner's
    job — this widget only tracks per-key on/off and repaints.
    """

    toggled = Signal(str, bool)

    def __init__(self, items, defaults: dict,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("_ToggleGroup")
        self._items = list(items)
        self._state: dict[str, bool] = {
            k: bool(defaults.get(k, False)) for k, _ in self._items
        }

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setStyleSheet(
            f"QWidget#_ToggleGroup {{"
            f"  border: 1px solid {T['rule']}; border-radius: 2px;"
            f"}}"
        )

        self._buttons: dict[str, QPushButton] = {}
        for i, (key, label) in enumerate(self._items):
            b = QPushButton(label)
            b.setProperty("toggleKey", key)
            b.clicked.connect(lambda *_a, k=key: self._on_click(k))
            b.setStyleSheet(self._style(active=self._state[key], first=(i == 0)))
            self._buttons[key] = b
            h.addWidget(b)

    @staticmethod
    def _style(*, active: bool, first: bool) -> str:
        bg = "rgba(255,255,255,0.08)" if active else "transparent"
        fg = T["white"] if active else T["steel04"]
        weight = 500 if active else 400
        border_left = (
            "border-left: none;" if first
            else f"border-left: 1px solid {T['rule']};"
        )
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

    def _restyle(self) -> None:
        for i, (key, _) in enumerate(self._items):
            self._buttons[key].setStyleSheet(
                self._style(active=self._state[key], first=(i == 0))
            )

    def _on_click(self, key: str) -> None:
        self._state[key] = not self._state[key]
        self._restyle()
        self.toggled.emit(key, self._state[key])

    # --- Public API -----------------------------------------------------

    def has(self, key: str) -> bool:
        return key in self._state

    def is_active(self, key: str) -> bool:
        return self._state.get(key, False)

    def set_active(self, key: str, active: bool) -> None:
        """Set a button's state without emitting ``toggled``."""
        if key not in self._state:
            return
        self._state[key] = bool(active)
        self._restyle()

    def set_state(self, state: dict) -> None:
        """Bulk update — only known keys are applied; no signal emitted."""
        for k in self._state:
            if k in state:
                self._state[k] = bool(state[k])
        self._restyle()
