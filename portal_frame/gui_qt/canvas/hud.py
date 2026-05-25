"""Heads-up display (HUD) overlay for the FrameCanvas.

Buttons (left to right):
    [Fit] [Nodes] [DIM] [SLS] [L] [ULS]  [M] [V] [N] [d]  [-] [Normalize] [+]

State:
- dim_visible, uls_visible, sls_visible (uls/sls mutually exclusive)
- load_arrows_visible (independent of uls/sls; default OFF)
- active_diagram_types: set[str] — multiple simultaneous diagrams allowed
- amplitudes: dict[type -> float], default 1.0 each

Signals (Hud is purely declarative — consumers wire to these):
- dim_toggled(bool)
- uls_toggled(bool)
- sls_toggled(bool)
- load_arrows_toggled(bool)
- diagram_type_changed(str)   — emits the toggled key (not state; consumers re-read active set)
- amplitude_changed(str, float)
- normalize_requested()
"""
from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QWidget,
)


DIAGRAM_TYPES: tuple[str, ...] = ("M", "V", "N", "d")

_AMPLITUDE_STEP_UP = 1.5
_AMPLITUDE_STEP_DOWN = 1 / 1.5
_AMPLITUDE_MIN = 0.01
_AMPLITUDE_MAX = 100.0


class Hud(QWidget):
    """Overlay toolbar — buttons + amplitude controls."""

    dim_toggled = Signal(bool)
    nodes_toggled = Signal(bool)
    uls_toggled = Signal(bool)
    sls_toggled = Signal(bool)
    load_arrows_toggled = Signal(bool)
    reactions_toggled = Signal(bool)
    diagram_type_changed = Signal(str)
    amplitude_changed = Signal(str, float)
    normalize_requested = Signal()
    fit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        # VTK's QtInteractor paints to a native OpenGL surface that bypasses
        # Qt's normal Z-compositor — without WA_AlwaysStackOnTop, child Qt
        # widgets drawn over it can get clobbered when the camera rotates or
        # pans and frame geometry crosses the HUD region.
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, False)
        self.setStyleSheet(
            "Hud { background: rgba(45, 45, 48, 220); border-radius: 4px; }"
            "QPushButton {"
            "  padding: 4px 8px; min-width: 30px;"
            "  background: #3e3e42; color: #cccccc;"
            "  border: none; border-radius: 2px;"
            "}"
            "QPushButton:hover { background: #4a4a4f; }"
            "QPushButton:checked { background: #007acc; color: #ffffff; }"
            "QPushButton:pressed { background: #005f9e; }"
            "QPushButton:disabled { background: #2d2d30; color: #505050; }"
        )

        # State
        self.dim_visible = True
        self.nodes_visible = True
        self.uls_visible = False
        self.sls_visible = False
        self.load_arrows_visible = False  # Fix 4: default OFF
        self.reactions_visible = False
        # Fix 5: multiple simultaneous diagram types
        self.active_diagram_types: set[str] = set()  # all off by default
        self.amplitudes: dict[str, float] = {t: 1.0 for t in DIAGRAM_TYPES}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.fit_button = QPushButton("Fit")
        self.fit_button.clicked.connect(self.fit_requested.emit)
        layout.addWidget(self.fit_button)

        self.nodes_button = QPushButton("Nodes")
        self.nodes_button.setCheckable(True)
        self.nodes_button.setChecked(True)
        self.nodes_button.clicked.connect(self._on_nodes_clicked)
        layout.addWidget(self.nodes_button)

        self.dim_button = QPushButton("DIM")
        self.dim_button.setCheckable(True)
        self.dim_button.setChecked(True)
        self.dim_button.clicked.connect(self._on_dim_clicked)
        layout.addWidget(self.dim_button)

        self.sls_button = QPushButton("SLS")
        self.sls_button.setCheckable(True)
        self.sls_button.clicked.connect(self._on_sls_clicked)
        layout.addWidget(self.sls_button)

        self.load_arrows_button = QPushButton("L")
        self.load_arrows_button.setCheckable(True)
        self.load_arrows_button.setChecked(False)  # Fix 4: default OFF
        self.load_arrows_button.setToolTip("Toggle load arrows")
        self.load_arrows_button.clicked.connect(self._on_load_arrows_clicked)
        layout.addWidget(self.load_arrows_button)

        self.uls_button = QPushButton("ULS")
        self.uls_button.setCheckable(True)
        self.uls_button.clicked.connect(self._on_uls_clicked)
        layout.addWidget(self.uls_button)

        self.reactions_button = QPushButton("R")
        self.reactions_button.setCheckable(True)
        self.reactions_button.setChecked(False)
        self.reactions_button.setToolTip("Toggle support reactions")
        self.reactions_button.clicked.connect(self._on_reactions_clicked)
        layout.addWidget(self.reactions_button)

        # Fix 5 + Fix 8: diagram buttons come BEFORE scale controls
        self._diagram_buttons: dict[str, QPushButton] = {}
        _btn_labels = {"M": "M", "V": "V", "N": "N", "d": "δ"}
        _btn_tooltips = {
            "M": "Bending moment",
            "V": "Shear",
            "N": "Axial force",
            "d": "Deflection",
        }
        for key, label in _btn_labels.items():
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(False)  # Fix 5: all start unchecked
            btn.setToolTip(_btn_tooltips[key])
            btn.clicked.connect(lambda checked, k=key: self._on_diagram_btn_clicked(k))
            self._diagram_buttons[key] = btn
            layout.addWidget(btn)

        # Fix 8: scale controls AFTER diagram buttons as a group
        self.minus_button = QPushButton("-")
        self.minus_button.clicked.connect(lambda: self._scale(_AMPLITUDE_STEP_DOWN))
        layout.addWidget(self.minus_button)

        self.normalize_button = QPushButton("Norm")
        self.normalize_button.clicked.connect(self._on_normalize_clicked)
        layout.addWidget(self.normalize_button)

        self.plus_button = QPushButton("+")
        self.plus_button.clicked.connect(lambda: self._scale(_AMPLITUDE_STEP_UP))
        layout.addWidget(self.plus_button)

        self.adjustSize()

    # --- Handlers --------------------------------------------------------

    def _on_nodes_clicked(self) -> None:
        self.nodes_visible = self.nodes_button.isChecked()
        self.nodes_toggled.emit(self.nodes_visible)

    def _on_dim_clicked(self) -> None:
        self.dim_visible = self.dim_button.isChecked()
        self.dim_toggled.emit(self.dim_visible)

    def _on_uls_clicked(self) -> None:
        if self.uls_button.isChecked():
            self.uls_visible = True
            self.sls_visible = False
            self.sls_button.setChecked(False)
            self.sls_toggled.emit(False)
        else:
            self.uls_visible = False
        self.uls_toggled.emit(self.uls_visible)

    def _on_sls_clicked(self) -> None:
        if self.sls_button.isChecked():
            self.sls_visible = True
            self.uls_visible = False
            self.uls_button.setChecked(False)
            self.uls_toggled.emit(False)
        else:
            self.sls_visible = False
        self.sls_toggled.emit(self.sls_visible)

    def _on_normalize_clicked(self) -> None:
        for t in DIAGRAM_TYPES:
            self.amplitudes[t] = 1.0
        self.normalize_requested.emit()

    def _on_diagram_btn_clicked(self, key: str) -> None:
        """Toggle diagram type `key` independently (Fix 5)."""
        if key in self.active_diagram_types:
            self.active_diagram_types.discard(key)
            self._diagram_buttons[key].setChecked(False)
        else:
            self.active_diagram_types.add(key)
            self._diagram_buttons[key].setChecked(True)
        self.diagram_type_changed.emit(key)

    def _on_load_arrows_clicked(self) -> None:
        self.load_arrows_visible = self.load_arrows_button.isChecked()
        self.load_arrows_toggled.emit(self.load_arrows_visible)

    def _on_reactions_clicked(self) -> None:
        self.reactions_visible = self.reactions_button.isChecked()
        self.reactions_toggled.emit(self.reactions_visible)

    def set_load_arrows_visible(self, on: bool) -> None:
        """Set load-arrows state programmatically and emit the signal."""
        self.load_arrows_visible = bool(on)
        self.load_arrows_button.setChecked(self.load_arrows_visible)
        self.load_arrows_toggled.emit(self.load_arrows_visible)

    def scale_up(self) -> None:
        """Public shortcut target — increase active diagram scale."""
        self._scale(_AMPLITUDE_STEP_UP)

    def scale_down(self) -> None:
        """Public shortcut target — decrease active diagram scale."""
        self._scale(_AMPLITUDE_STEP_DOWN)

    def normalize(self) -> None:
        """Public shortcut target — reset all diagram scales to 1.0."""
        self._on_normalize_clicked()

    def scale_type(self, dtype: str, factor: float) -> None:
        """Scale a specific diagram type (used by held-key+scroll shortcuts)."""
        if dtype not in self.amplitudes:
            return
        new = self.amplitudes[dtype] * factor
        new = max(_AMPLITUDE_MIN, min(_AMPLITUDE_MAX, new))
        self.amplitudes[dtype] = new
        self.amplitude_changed.emit(dtype, new)

    def _scale(self, factor: float) -> None:
        """Scale all active diagram types. Fix 5: operates on the whole active set."""
        for t in list(self.active_diagram_types):
            new = self.amplitudes[t] * factor
            new = max(_AMPLITUDE_MIN, min(_AMPLITUDE_MAX, new))
            self.amplitudes[t] = new
            self.amplitude_changed.emit(t, new)

    # --- Backward-compat property ----------------------------------------

    @property
    def current_diagram_type(self) -> str:
        """First active type, or '' if none active. Backward-compat for canvas code."""
        return next(iter(self.active_diagram_types), "")

    @current_diagram_type.setter
    def current_diagram_type(self, value: str) -> None:
        """Backward-compat setter: clears active set and sets a single type (or '')."""
        self.active_diagram_types.clear()
        for btn in self._diagram_buttons.values():
            btn.setChecked(False)
        if value and value in DIAGRAM_TYPES:
            self.active_diagram_types.add(value)
            self._diagram_buttons[value].setChecked(True)
