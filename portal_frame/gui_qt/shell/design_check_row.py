"""DesignCheckRow — one row per logical member in the rail.

Driven by a LogicalMemberSummary. Clickable; emits `clicked(role_id)`.
Highlight state styles the row with a faint surface tint.

QSS does not support `letter-spacing`, so tracking is applied
programmatically via theme.font(letter_spacing_em=...).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.shell.status_badge import StatusBadge
from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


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


class UtilBar(QWidget):
    """Solid utilisation bar.

    Two side-by-side filled rects: filled portion (fill_color) for
    ``min(util, 1.0)`` of the width, remainder painted in track_color.
    Full width when util ≥ 1.0.
    """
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


def _dominant_clause(util_combined, util_mv, util_shear) -> str:
    """Return the AS/NZS 4600 clause label matching the dominant check."""
    util_combined = util_combined or 0.0
    util_mv = util_mv or 0.0
    util_shear = util_shear or 0.0
    worst = max(util_combined, util_mv, util_shear)
    if worst == util_shear and worst > 0:
        return "AS/NZS 4600 · Cl 3.3.2"
    if worst == util_mv and worst > 0:
        return "AS/NZS 4600 · Cl 3.3.5"
    return "AS/NZS 4600 · Cl 3.5.1"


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
    clicked = Signal(str)         # emits role_id ("M1".."M4")

    def __init__(self, summary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.summary = summary
        self._highlight = False
        self._status_col = self._status_color()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(self._wrap_style(False))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 10, 0, 10)
        outer.setSpacing(8)

        # Header row
        head = QHBoxLayout()
        head.setSpacing(8)
        col = self._status_color()
        self._pill = FsPill(summary.role_id, color=col)
        head.addWidget(self._pill)
        self._label = QLabel(summary.role_label)
        self._label.setStyleSheet(
            f"color: {T['white']}; background: transparent;"
        )
        self._label.setFont(_font(13, weight=QFont.Weight.Normal,
                                  family=FONTS["text"]))
        head.addWidget(self._label)
        sec_name = (summary.worst_check.section_name
                    if summary.worst_check else "—")
        self._sec = QLabel(sec_name)
        self._sec.setStyleSheet(
            f"color: {T['steel03']}; background: transparent;"
        )
        self._sec.setFont(_font(10, weight=QFont.Weight.Normal,
                                family=FONTS["detail"],
                                letter_spacing_em=0.04))
        head.addWidget(self._sec)
        head.addStretch(1)
        self._badge = StatusBadge(summary.status)
        head.addWidget(self._badge)
        outer.addLayout(head)

        # Breakdown row
        if summary.worst_check:
            g = QGridLayout()
            g.setHorizontalSpacing(10)
            g.setVerticalSpacing(0)
            wc = summary.worst_check
            for ix, (key, val) in enumerate([
                ("N/φN", f"{wc.util_axial:.2f}"),
                ("M/φMb", f"{wc.util_bending:.2f}"),
                ("V/φV", f"{wc.util_shear:.2f}"),
            ]):
                cell = QLabel(
                    f"<span style='color:{T['steel03']}'>{key} </span>"
                    f"<span style='color:{T['white']}'>{val}</span>"
                )
                cell.setStyleSheet(f"background: transparent;")
                cell.setFont(_font(11, weight=QFont.Weight.Normal,
                                   family=FONTS["text"], tabular=True))
                g.addWidget(cell, 0, ix)
            # Σ bar + value — solid fill, ratio-based colour.
            bar = UtilBar(summary.worst_util, col)
            g.addWidget(bar, 0, 3)
            sigma = QLabel(f"Σ {summary.worst_util:.2f}")
            sigma.setStyleSheet(
                f"color: {col}; background: transparent;"
            )
            sigma.setFont(_font(13, weight=QFont.Weight.Medium,
                                family=FONTS["display"], tabular=True))
            g.addWidget(sigma, 0, 4)
            outer.addLayout(g)

            # Footer
            foot = QHBoxLayout()
            foot.setContentsMargins(0, 0, 0, 0)
            gov_text = QLabel(f"governing {_dominant_combo(wc)}")
            gov_text.setStyleSheet(
                f"color: {T['steel03']}; background: transparent;"
            )
            gov_text.setFont(_font(10, weight=QFont.Weight.Normal,
                                   family=FONTS["detail"],
                                   letter_spacing_em=0.06))
            foot.addWidget(gov_text)
            foot.addStretch(1)
            clause = QLabel(_dominant_clause(
                wc.util_combined, wc.util_mv, wc.util_shear))
            clause.setStyleSheet(
                f"color: {col}; background: transparent;"
            )
            clause.setFont(_font(10, weight=QFont.Weight.Normal,
                                 family=FONTS["detail"],
                                 letter_spacing_em=0.06))
            foot.addWidget(clause)
            outer.addLayout(foot)

        # Sub-segment rows — only shown when member varies along beam
        # and segments use different sections.
        sub_sections = [sc.section_name for sc in summary.sub_checks]
        if len(summary.sub_checks) > 1 and len(set(sub_sections)) > 1:
            sep = QLabel("sub-segments")
            sep.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
            sep.setFont(_font(9, weight=QFont.Weight.Normal, family=FONTS["detail"],
                              letter_spacing_em=0.08))
            outer.addWidget(sep)
            for i, sc in enumerate(summary.sub_checks):
                sc_util = max(sc.util_combined or 0, sc.util_mv or 0, sc.util_shear or 0)
                sc_col = bar_color(sc_util)
                sc_row = QHBoxLayout()
                sc_row.setSpacing(8)
                idx_lbl = QLabel(f"{i+1}")
                idx_lbl.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
                idx_lbl.setFont(_font(10, weight=QFont.Weight.Normal, family=FONTS["detail"]))
                sc_row.addWidget(idx_lbl)
                sec_lbl = QLabel(sc.section_name or "—")
                sec_lbl.setStyleSheet(f"color: {T['white']}; background: transparent;")
                sec_lbl.setFont(_font(10, weight=QFont.Weight.Normal, family=FONTS["text"]))
                sc_row.addWidget(sec_lbl)
                sc_row.addStretch(1)
                util_lbl = QLabel(f"Σ {sc_util:.2f}")
                util_lbl.setStyleSheet(f"color: {sc_col}; background: transparent;")
                util_lbl.setFont(_font(10, weight=QFont.Weight.Medium, family=FONTS["display"],
                                       tabular=True))
                sc_row.addWidget(util_lbl)
                outer.addLayout(sc_row)

    def _status_color(self) -> str:
        # Drive colour from the actual worst_util so the bar, Σ text, and
        # clause label stay in lock-step with the ratio thresholds
        # (>1.0 fail, >0.9 warn, else pass). NO_DATA falls through to
        # the pass colour since worst_util is 0.0 in that case.
        if self.summary.status == "NO_DATA":
            return T["steel03"]
        return bar_color(self.summary.worst_util)

    def _wrap_style(self, highlight: bool) -> str:
        bg = "rgba(255,255,255,0.04)" if highlight else "transparent"
        col = getattr(self, "_status_col", T["steel03"])
        left = (
            f"border-left: 2px solid {col};"
            if highlight
            else "border-left: 2px solid transparent;"
        )
        return (
            f"DesignCheckRow {{"
            f"  background: {bg};"
            f"  border-top: 1px solid {T['rule']};"
            f"  {left}"
            f"  padding-left: 2px;"
            f"}}"
        )

    def set_highlight(self, on: bool) -> None:
        if on == self._highlight:
            return
        self._highlight = on
        self.setStyleSheet(self._wrap_style(on))

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.summary.role_id)
        super().mousePressEvent(e)
