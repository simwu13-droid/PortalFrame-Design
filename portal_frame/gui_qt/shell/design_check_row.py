"""DesignCheckRow — one row per logical member in the rail.

Driven by a LogicalMemberSummary. Clickable; emits `clicked(role_id)`.
Highlight state shows a full-height status-coloured bar on the left edge
of the entire card (transparent when not highlighted, status colour when
clicked — red for FAIL, amber for WARN, green for PASS).

Two render modes:
  - Normal (is_sub=False): full-height bar + two-row header (pill + section
    + PASS) plus a collapsible detail row (N/φN, M/φMb, V/φV). Collapsed
    by default; the ▼/▲ button in the governing row toggles it.
  - Compact (is_sub=True): pill + section name + Σ only (no detail, no bar).

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=...).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.shell.status_badge import StatusBadge
from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class UtilBar(QWidget):
    """Solid utilisation bar — used by serviceability_row.py."""
    def __init__(self, util: float, fill_color: str,
                 track_color: str | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._util = max(0.0, util or 0.0)
        self._fill = QColor(fill_color)
        self._track = QColor(track_color or T["input"])
        self.setFixedHeight(3)

    def set_util(self, util: float, fill_color: str) -> None:
        self._util = max(0.0, util or 0.0)
        self._fill = QColor(fill_color)
        self.update()

    def paintEvent(self, ev):  # noqa: N802
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return
        frac = min(1.0, self._util)
        fill_w = int(round(frac * w))
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        if fill_w > 0:
            p.fillRect(0, 0, fill_w, h, self._fill)
        if fill_w < w:
            p.fillRect(fill_w, 0, w - fill_w, h, self._track)
        p.end()


def bar_color(util: float) -> str:
    """Solid-bar / Σ / clause colour for a utilisation ratio.

    >1.0 → fail (red); >0.9 → warn (yellow); else pass (green).
    """
    if util is None:
        return T["energy"]
    if util > 1.0:
        return T["fail"]
    if util > 0.9:
        return T["warn"]
    return T["energy"]


def _short_clause(util_combined, util_mv, util_shear) -> str:
    """Short check-type label for the governing row (M+N, M+V, or V)."""
    util_combined = util_combined or 0.0
    util_mv = util_mv or 0.0
    util_shear = util_shear or 0.0
    worst = max(util_combined, util_mv, util_shear)
    if worst == util_shear and worst > 0:
        return "V"
    if worst == util_mv and worst > 0:
        return "M+V"
    return "M+N"


def _dominant_combo(wc) -> str:
    """Return the controlling combo name corresponding to the dominant check."""
    util_combined = wc.util_combined or 0.0
    util_mv = wc.util_mv or 0.0
    util_shear = wc.util_shear or 0.0
    worst = max(util_combined, util_mv, util_shear)
    if worst == util_shear and worst > 0:
        return wc.controlling_combo_v or wc.controlling_combo_n
    if worst == util_mv and worst > 0:
        return wc.controlling_combo_mv or wc.controlling_combo_n
    return wc.controlling_combo_n


class DesignCheckRow(QWidget):
    clicked = Signal(str)         # emits role_id ("M1".."M4" or "M5"+)

    def __init__(self, summary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.summary = summary
        self._highlight = False
        self._expanded = False
        self._highlight_bar: QWidget | None = None
        self._status_col = self._status_color()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent;")

        self._build_full()

    # ------------------------------------------------------------------
    # Build helpers
    # ------------------------------------------------------------------

    def _build_full(self) -> None:
        """Full row for M1–M4 parent entries.

        Layout (collapsed):
          │ pill · section name · · · · · · · ● PASS
          │ Governing ULS-X  M+N · · · · Σ 0.74 ▼

        Layout (expanded):
          │ pill · section name · · · · · · · ● PASS
          │ Governing ULS-X  M+N · · · · Σ 0.74 ▲
          │ N/φN 0.12   M/φMb 0.63   V/φV 0.16

        The │ represents the full-height highlight bar (3px, status colour
        when highlighted, transparent otherwise).
        """
        summary = self.summary
        col = self._status_col

        # Root: highlight bar (left) + content (right)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Full-height highlight bar — always in layout, colour toggled on click
        self._highlight_bar = QWidget()
        self._highlight_bar.setFixedWidth(3)
        self._highlight_bar.setStyleSheet("background: transparent;")
        root.addWidget(self._highlight_bar)

        # Content container
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(content)
        outer.setContentsMargins(8, 10, 0, 10)
        outer.setSpacing(6)
        root.addWidget(content, 1)

        # ── Row 1: pill + section name + PASS badge ────────────────────
        head = QHBoxLayout()
        head.setSpacing(8)

        self._pill = FsPill(summary.role_id, color=col)
        head.addWidget(self._pill)

        sec_name = (summary.worst_check.section_name
                    if summary.worst_check else "—")
        self._sec = QLabel(sec_name)
        self._sec.setStyleSheet(
            f"color: {T['white']}; background: transparent;"
        )
        self._sec.setFont(_font(13, weight=QFont.Weight.Normal,
                                family=FONTS["text"]))
        head.addWidget(self._sec)

        head.addStretch(1)

        self._badge = StatusBadge(summary.status)
        head.addWidget(self._badge)
        outer.addLayout(head)

        # ── Row 2: governing combo + short clause + Σ + toggle ─────────
        if summary.worst_check:
            wc = summary.worst_check
            gov = QHBoxLayout()
            gov.setSpacing(8)

            gov_text = QLabel(f"Governing {_dominant_combo(wc)}")
            gov_text.setStyleSheet(
                f"color: {T['steel03']}; background: transparent;"
            )
            gov_text.setFont(_font(10, weight=QFont.Weight.Normal,
                                   family=FONTS["detail"],
                                   letter_spacing_em=0.06))
            gov.addWidget(gov_text)

            clause_short = QLabel(
                _short_clause(wc.util_combined, wc.util_mv, wc.util_shear)
            )
            clause_short.setStyleSheet(
                f"color: {col}; background: transparent;"
            )
            clause_short.setFont(_font(10, weight=QFont.Weight.Normal,
                                       family=FONTS["detail"],
                                       letter_spacing_em=0.06))
            gov.addWidget(clause_short)

            gov.addStretch(1)

            sigma = QLabel(f"Σ {summary.worst_util:.2f}")
            sigma.setStyleSheet(f"color: {col}; background: transparent;")
            sigma.setFont(_font(13, weight=QFont.Weight.Medium,
                                family=FONTS["display"], tabular=True))
            sigma.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            sigma.setFixedWidth(58)
            gov.addWidget(sigma)

            self._expand_btn = QPushButton("▼")
            self._expand_btn.setFixedSize(20, 20)
            self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._expand_btn.setStyleSheet(
                f"QPushButton {{"
                f"  background: transparent;"
                f"  color: {T['steel03']};"
                f"  border: none;"
                f"  font-size: 9px;"
                f"  padding: 0px;"
                f"}}"
                f"QPushButton:hover {{ color: {T['white']}; }}"
            )
            self._expand_btn.clicked.connect(self._toggle_detail)
            gov.addWidget(self._expand_btn)

            outer.addLayout(gov)

            # ── Row 3: N/φN, M/φMb, V/φV detail (hidden by default) ───
            self._detail_panel = QWidget()
            self._detail_panel.setStyleSheet("background: transparent;")
            dp = QHBoxLayout(self._detail_panel)
            dp.setContentsMargins(0, 2, 0, 0)
            dp.setSpacing(10)

            for key, val in [
                ("N/φN", f"{wc.util_axial:.2f}"),
                ("M/φMb", f"{wc.util_bending:.2f}"),
                ("V/φV", f"{wc.util_shear:.2f}"),
            ]:
                cell = QLabel(
                    f"<span style='color:{T['steel03']}'>{key} </span>"
                    f"<span style='color:{T['white']}'>{val}</span>"
                )
                cell.setStyleSheet("background: transparent;")
                cell.setFont(_font(11, weight=QFont.Weight.Normal,
                                   family=FONTS["text"], tabular=True))
                dp.addWidget(cell)

            dp.addStretch(1)
            self._detail_panel.setVisible(False)
            outer.addWidget(self._detail_panel)

    # ------------------------------------------------------------------
    # Expand / collapse
    # ------------------------------------------------------------------

    def _toggle_detail(self) -> None:
        self._expanded = not self._expanded
        self._detail_panel.setVisible(self._expanded)
        self._expand_btn.setText("▲" if self._expanded else "▼")

    # ------------------------------------------------------------------
    # Style helpers
    # ------------------------------------------------------------------

    def _status_color(self) -> str:
        # Drive colour from the actual worst_util so Σ text and clause label
        # stay in lock-step with ratio thresholds (>1.0 fail, >0.9 warn,
        # else pass). NO_DATA falls through to grey.
        if self.summary.status == "NO_DATA":
            return T["steel03"]
        return bar_color(self.summary.worst_util)

    def set_highlight(self, on: bool) -> None:
        if on == self._highlight:
            return
        self._highlight = on
        bg = "rgba(255,255,255,0.04)" if on else "transparent"
        self.setStyleSheet(f"background: {bg};")
        if self._highlight_bar is not None:
            bar_col = self._status_col if on else "transparent"
            self._highlight_bar.setStyleSheet(f"background: {bar_col};")

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.summary.role_id)
        super().mousePressEvent(e)