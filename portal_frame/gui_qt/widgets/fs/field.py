"""FsField — Label · QLineEdit (numeric) · Unit.

Grid: 112 / 1fr / 36. Emits `value_changed(float)` whenever the user
commits a new value.

Focus state: the border colour swaps from `rule` to `energy`. Qt has
no CSS `box-shadow`, so the "halo" effect is approximated as a border-
colour change only.

QSS does not support `letter-spacing`, so the unit label's tracking
is applied via theme.font(letter_spacing_em=0.08).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator, QFont
from PySide6.QtWidgets import (
    QGridLayout, QLabel, QLineEdit, QSizePolicy, QWidget,
)

from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class _Edit(QLineEdit):
    """QLineEdit that emits a custom focus signal so the parent can paint a halo."""
    focus_changed = Signal(bool)

    def focusInEvent(self, e):  # noqa: N802
        super().focusInEvent(e)
        self.focus_changed.emit(True)

    def focusOutEvent(self, e):  # noqa: N802
        super().focusOutEvent(e)
        self.focus_changed.emit(False)


class FsField(QWidget):
    value_changed = Signal(float)

    def __init__(self, label: str, value: float = 0.0, unit: str = "",
                 step: float = 0.1, minimum: float = -1e9, maximum: float = 1e9,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._step = step
        self._min = minimum
        self._max = maximum
        # Last successfully-committed value; restored on bad/empty input so
        # clearing the field or typing junk doesn't silently destroy data.
        self._committed = max(minimum, min(maximum, value))

        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(0)
        g.setColumnMinimumWidth(0, 112)
        g.setColumnStretch(1, 1)
        g.setColumnMinimumWidth(2, 36)

        self._label = QLabel(label)
        self._label.setStyleSheet(
            f"color: {T['steel04']};"
            f"font-family: '{FONTS['text']}';"
            f"font-size: 12px;"
            f"font-weight: 500;"
            f"background: transparent;"
        )
        g.addWidget(self._label, 0, 0)

        self._edit = _Edit(f"{value:g}")
        self._edit.setValidator(QDoubleValidator(minimum, maximum, 6, self._edit))
        self._edit.setStyleSheet(self._edit_style(focused=False))
        self._edit.focus_changed.connect(self._on_focus_change)
        self._edit.editingFinished.connect(self._on_commit)
        self._edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        g.addWidget(self._edit, 0, 1)

        self._unit = QLabel(unit)
        self._unit.setStyleSheet(
            f"color: {T['steel03']};"
            f"background: transparent;"
        )
        # font-family + size + 0.08em tracking via QFont (QSS letter-spacing unsupported).
        self._unit.setFont(_font(10, weight=QFont.Weight.Normal,
                                 family=FONTS["detail"],
                                 letter_spacing_em=0.08))
        g.addWidget(self._unit, 0, 2, Qt.AlignmentFlag.AlignLeft)

    @staticmethod
    def _edit_style(focused: bool) -> str:
        border = T["energy"] if focused else T["rule"]
        return (
            f"background: {T['input']};"
            f"color: {T['white']};"
            f"font-family: '{FONTS['text']}';"
            f"font-size: 13px;"
            f"padding: 5px 9px;"
            f"border: 1px solid {border};"
            f"border-radius: 2px;"
            f"selection-background-color: {T['energy']};"
            f"selection-color: {T['steel01']};"
        )

    def _on_focus_change(self, focused: bool) -> None:
        self._edit.setStyleSheet(self._edit_style(focused))

    def _on_commit(self) -> None:
        text = self._edit.text().strip()
        if not text:
            # Blank field — restore last committed value rather than zero it.
            v = self._committed
        else:
            try:
                v = float(text)
            except ValueError:
                # Intermediate validator states ('-', '.', '1e') land here.
                v = self._committed
        v = max(self._min, min(self._max, v))
        self._committed = v
        self._edit.setText(f"{v:g}")
        self.value_changed.emit(v)

    def value(self) -> float:
        try:
            return float(self._edit.text())
        except ValueError:
            return self._committed

    def set_value(self, v: float) -> None:
        # Emits value_changed only when the value differs from the last
        # committed value. Callers that set multiple fields programmatically
        # (e.g. _auto_restore) should wrap in blockSignals() if they want
        # to suppress cascading renders until all fields are applied.
        v = max(self._min, min(self._max, v))
        changed = (v != self._committed)
        self._committed = v
        self._edit.setText(f"{v:g}")
        if changed:
            self.value_changed.emit(v)

    # ── LabeledLineEdit compatibility shims ──────────────────────────────────
    # These allow FsField to be used as a drop-in where LabeledLineEdit was,
    # including test code that calls .set("25.5"), .text(), .get().

    @property
    def edit(self):
        """Expose the underlying QLineEdit for legacy test reach-ins."""
        return self._edit

    def get(self) -> float:
        """Alias for value() — LabeledLineEdit compat."""
        return self.value()

    def set(self, value) -> None:
        """String-or-float setter — LabeledLineEdit compat."""
        try:
            self.set_value(float(str(value)))
        except (ValueError, TypeError):
            pass

    def text(self) -> str:
        """Return current text — LabeledLineEdit compat."""
        return self._edit.text()
