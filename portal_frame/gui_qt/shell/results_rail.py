"""ResultsRail — right column. Header + scrollable body.

Rendered empty until `set_output(...)` is called with envelope + design
+ SLS data dicts. Subscribes to design-check row clicks and re-emits
`member_highlighted` so the canvas (Chunk 6+) can highlight that
logical member.

Header layout (matches prototype):
  RESULTS                                (FsEyebrow)
  ● PASS  4 / 4 pass  [STALE]    ›      (status badge + count + close btn)
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.shell.design_check_row import DesignCheckRow
from portal_frame.gui_qt.shell.envelope_pill import EnvelopePill
from portal_frame.gui_qt.shell.serviceability_row import ServiceabilityRow
from portal_frame.gui_qt.shell.status_badge import StatusBadge
from portal_frame.gui_qt.theme import font as _font
from portal_frame.gui_qt.widgets.fs.eyebrow import FsEyebrow
from portal_frame.gui_qt.widgets.fs.pill import FsPill
from portal_frame.gui_qt.widgets.fs.tokens import T, FONTS


class ResultsRail(QWidget):
    member_highlighted = Signal(str)      # role_id or "" to clear
    close_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"ResultsRail {{"
            f"  background: {T['rail']};"
            f"  border-left: 1px solid {T['rule']};"
            f"}}"
        )
        self._highlight_id: str | None = None
        self._rows: dict[str, DesignCheckRow] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # --- Header -------------------------------------------------------
        hdr = QWidget()
        hdr.setObjectName("RailHeader")
        hdr.setStyleSheet(
            f"#RailHeader {{ border-bottom: 1px solid rgba(255,255,255,0.20);"
            f" background: transparent; }}"
        )
        hv = QVBoxLayout(hdr)
        hv.setContentsMargins(18, 12, 18, 12)
        hv.setSpacing(6)

        # Row 1: "RESULTS" eyebrow
        hv.addWidget(FsEyebrow("Results"))

        # Row 2: status badge + "X / Y pass" + [STALE pill] + ›
        self._status_row = QHBoxLayout()
        self._status_row.setSpacing(8)

        self._status_badge = StatusBadge("PASS")
        self._status_row.addWidget(self._status_badge)

        self._count_label = QLabel("")
        self._count_label.setStyleSheet(
            f"color: {T['steel04']}; background: transparent;"
        )
        self._count_label.setFont(_font(12, weight=QFont.Weight.Normal,
                                        family=FONTS["text"], tabular=True))
        self._status_row.addWidget(self._count_label)

        self._stale_pill: FsPill | None = None  # created lazily when stale

        self._status_row.addStretch(1)

        close_btn = QPushButton("›")
        close_btn.setToolTip("Hide results rail")
        close_btn.setStyleSheet(
            f"QPushButton {{"
            f"  background: transparent; color: {T['steel03']};"
            f"  border: none; font-size: 18px; padding: 2px 6px;"
            f"}}"
            f"QPushButton:hover {{ color: {T['white']}; }}"
        )
        close_btn.clicked.connect(self.close_requested.emit)
        self._status_row.addWidget(close_btn)

        hv.addLayout(self._status_row)
        outer.addWidget(hdr)

        # --- Scrollable body ---------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(18, 4, 18, 18)
        self._body_layout.setSpacing(0)
        scroll.setWidget(self._body)
        outer.addWidget(scroll, 1)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _add_section_header(self, title: str, right: str = "") -> None:
        """Hairline rule + eyebrow. Matches prototype section separator."""
        rule = QWidget()
        rule.setFixedHeight(1)
        rule.setStyleSheet(f"background: rgba(255,255,255,0.20);")
        self._body_layout.addSpacing(16)
        self._body_layout.addWidget(rule)
        self._body_layout.addSpacing(10)
        self._body_layout.addWidget(FsEyebrow(title, right))
        self._body_layout.addSpacing(4)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_output(self, summaries: list, envelope_pills_data: list,
                   serviceability_data: list,
                   stale: bool = False) -> None:
        # Clear body
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            w = item.widget() if item is not None else None
            if w is not None:
                w.deleteLater()
        self._rows.clear()

        # --- Update header status row ---
        # Count only non-header, non-NO_DATA entries for the pass tally.
        # Headers aggregate sub-members; only the physical (leaf) entries count.
        leaf_summaries = [s for s in summaries if not s.is_header]
        passed = sum(1 for s in leaf_summaries if s.status == "PASS")
        total = sum(1 for s in leaf_summaries if s.status != "NO_DATA")
        failed = sum(1 for s in leaf_summaries if s.status == "FAIL")
        warned = sum(1 for s in leaf_summaries if s.status == "WARN")

        overall = "FAIL" if failed else ("WARN" if warned else "PASS")
        if not total:
            overall = "PASS"

        self._status_badge.set_status(overall)
        count_text = f"{passed} / {total} pass"
        if stale:
            count_text += "  ·  stale"
        self._count_label.setText(count_text)

        # Envelope section
        if envelope_pills_data:
            self._body_layout.addWidget(FsEyebrow("Envelope", "ULS"))
            for d in envelope_pills_data:
                self._body_layout.addWidget(EnvelopePill(**d))

        # Design check section — hairline rule above
        self._add_section_header("Design check", "AS/NZS 4600")
        first_check_row = True
        for s in summaries:
            if s.status == "NO_DATA":
                continue
            if s.is_header:
                continue
            if not first_check_row:
                sep = QWidget()
                sep.setFixedHeight(1)
                sep.setStyleSheet("background: rgba(255,255,255,0.30);")
                self._body_layout.addWidget(sep)
            first_check_row = False
            row = DesignCheckRow(s)
            row.clicked.connect(self._on_row_clicked)
            self._rows[s.role_id] = row
            self._body_layout.addWidget(row)

        # Serviceability — hairline rule above
        if serviceability_data:
            self._add_section_header("Serviceability", "SLS")
            for d in serviceability_data:
                self._body_layout.addWidget(ServiceabilityRow(**d))

        self._body_layout.addStretch(1)

    def _on_row_clicked(self, role_id: str) -> None:
        new = "" if role_id == self._highlight_id else role_id
        self.highlight(new)
        self.member_highlighted.emit(new)

    def highlight(self, role_id: str) -> None:
        for rid, row in self._rows.items():
            row.set_highlight(rid == role_id)
        self._highlight_id = role_id or None


class _RoleHeader(QWidget):
    """Non-interactive group header shown above compact sub-rows.

    Displays the role label (Col L, Raf L, etc.) as an eyebrow-style label
    with an overall status pill on the right.  No click interaction.
    """

    def __init__(self, summary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            "background: transparent;"
            f"border-top: 1px solid rgba(255,255,255,0.20);"
        )
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 10, 0, 4)
        h.setSpacing(8)

        lbl = QLabel(summary.role_label.upper())
        f = _font(9, weight=QFont.Weight.Bold, family=FONTS["detail"],
                  letter_spacing_em=0.08)
        lbl.setFont(f)
        lbl.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
        h.addWidget(lbl)
        h.addStretch(1)

        pill = FsPill(summary.status, dense=True)
        h.addWidget(pill)
