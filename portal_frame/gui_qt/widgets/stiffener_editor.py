"""SegmentEditor — proportional preview bar + from/to/section table.

Replaces the previous StiffenerEditor (M6) with the simpler dict-based API
from the prototype (pf-tabs.jsx::SegmentEditor).  Segment state is plain
``list[dict]`` with keys ``from``, ``to``, ``sectionId`` — no dataclass
dependency.  The pure ``tidy_segments`` function is importable without Qt.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.widgets.fs import FsBtnGhost, FsEyebrow, FsSelect
from portal_frame.gui_qt.widgets.fs.tokens import FONTS, T
from portal_frame.gui_qt.theme import font as _font

# ── Palette ──────────────────────────────────────────────────────────────────
# Mirror of pf-tabs.jsx lines 21–29.  Hash-based fallback for any section
# not in this map (same palette logic as section_colors.py for canvas).
SEG_PALETTE: dict[str, str] = {
    "50015N":  "#818181",
    "63015N":  "#CDCDCD",
    "63020N":  "#3A8ECF",   # steel-blue
    "63020S1": "#E07A3C",   # warm copper
    "75020N":  "#9B7BD1",   # muted violet
    "75020S1": "#E0A93C",   # amber-copper
    # Span-table names (optimiser uses these)
    "G550 63020N":              "#3A8ECF",
    "G550 63020NS1":            "#E07A3C",
    "G550 63020NS2":            "#C0392B",
    "G550 50020":               "#818181",
    "G550 270115":              "#27AE60",
    "Superspan 650x180x2.95 2S": "#8E44AD",
}

_PALETTE_CYCLE = [
    "#3A8ECF", "#E07A3C", "#9B7BD1", "#E0A93C",
    "#27AE60", "#C0392B", "#8E44AD", "#CDCDCD",
]


def _color_for_seg(section_id: str) -> str:
    if section_id in SEG_PALETTE:
        return SEG_PALETTE[section_id]
    # Deterministic hash-based fallback (no import of section_colors to keep
    # this module importable without Qt installed for pure-logic tests).
    idx = hash(section_id) % len(_PALETTE_CYCLE)
    return _PALETTE_CYCLE[idx]


# ── Pure logic ────────────────────────────────────────────────────────────────

def tidy_segments(segs: list[dict], total_length: float) -> list[dict]:
    """Normalise a list of segment dicts.

    Each dict has 'from', 'to', 'sectionId'. Produces a list sorted by
    'from', with each segment's 'to' >= the previous segment's 'from'
    (contiguous, gaps closed by extending the earlier segment's 'to'),
    all clamped to [0, total_length], last 'to' forced to total_length.
    Returns a new list; does not mutate inputs.
    """
    if not segs:
        return []
    out = sorted(({k: s[k] for k in ("from", "to", "sectionId")} for s in segs),
                 key=lambda s: s["from"])
    cursor = 0.0
    for i, s in enumerate(out):
        s["from"] = round(max(cursor, min(total_length, s["from"])), 2)
        s["to"]   = round(max(s["from"], min(total_length, s["to"])), 2)
        # Close gap: if next segment starts later than our `to`, extend our `to`
        if i + 1 < len(out):
            next_from = min(total_length, out[i + 1]["from"])
            if next_from > s["to"]:
                s["to"] = round(next_from, 2)
        cursor = s["to"]
    # Preserve full precision of total_length on the last segment so the
    # layout passes validate_layout_length() (1 mm tol) against the real
    # member length, which may differ from round(total, 2) by ~2 mm.
    out[-1]["to"] = total_length
    return out


def default_segs(total_length: float, base_id: str) -> list[dict]:
    """Seed two-segment layout when 'varies' first toggles on.

    The end value preserves the full precision of ``total_length`` so the
    resulting layout passes validate_layout_length() against the real member.
    """
    alt_map = {
        "63020N": "63020S1", "75020N": "75020S1",
        "63015N": "63020N",  "50015N": "63015N",
    }
    alt = alt_map.get(base_id, base_id)
    mid = round(total_length / 2, 2)
    return [
        {"from": 0.0,  "to": mid,          "sectionId": base_id},
        {"from": mid,  "to": total_length, "sectionId": alt},
    ]


# ── Preview bar ───────────────────────────────────────────────────────────────

class _PreviewBar(QWidget):
    """Proportional coloured segment bar with draggable boundary handles.

    Segment boundaries (except the first start and last end) can be dragged
    left/right to resize adjacent segments.  ``boundary_moved`` is emitted
    during the drag so SegmentEditor can update its model and table live.
    """

    H = 24
    # Half-width (px) of the invisible grab zone around each boundary line.
    _GRAB_PX = 5

    boundary_moved = Signal(int, float)  # (seg_index_after_boundary, new_from_value)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(self.H)
        self._segs: list[dict] = []
        self._total: float = 1.0
        self._drag_idx: int | None = None   # index of seg whose 'from' is dragged
        self._drag_x0: int = 0
        self._drag_val0: float = 0.0
        self.setMouseTracking(True)

    def update_segs(self, segs: list[dict], total_length: float) -> None:
        self._segs = list(segs)
        self._total = max(total_length, 1e-6)
        self.update()

    # ── Drag helpers ──────────────────────────────────────────────────────

    def _boundary_at_x(self, x: int) -> int | None:
        """Return the index (1..N-1) of the segment whose 'from' is near x."""
        if not self._segs or self._total <= 0 or self.width() <= 0:
            return None
        w = self.width()
        for i in range(1, len(self._segs)):
            bx = int(self._segs[i]["from"] / self._total * w)
            if abs(x - bx) <= self._GRAB_PX:
                return i
        return None

    def mousePressEvent(self, e) -> None:  # noqa: N802
        idx = self._boundary_at_x(e.pos().x())
        if idx is not None:
            self._drag_idx = idx
            self._drag_x0 = e.pos().x()
            self._drag_val0 = self._segs[idx]["from"]
            self.setCursor(Qt.CursorShape.SizeHorCursor)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._drag_idx is None:
            # Cursor shape feedback near boundaries
            if self._boundary_at_x(e.pos().x()) is not None:
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        dx = e.pos().x() - self._drag_x0
        new_val = self._drag_val0 + dx / max(self.width(), 1) * self._total
        # Clamp between the previous boundary's 'from' and the current seg's 'to'.
        lo = self._segs[self._drag_idx - 1]["from"] + 0.01
        hi = self._segs[self._drag_idx]["to"] - 0.01
        new_val = max(lo, min(hi, round(new_val, 2)))
        self.boundary_moved.emit(self._drag_idx, new_val)
        e.accept()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        self._drag_idx = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(e)

    # ── Painting ──────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        w, h = self.width(), self.height()

        if not self._segs:
            painter.fillRect(0, 0, w, h, QColor(T["input"]))
            painter.end()
            return

        x = 0
        n = len(self._segs)
        label_font = _font(10, family=FONTS["detail"])
        painter.setFont(label_font)

        for i, seg in enumerate(self._segs):
            frac = (seg["to"] - seg["from"]) / self._total
            seg_w = (w - x) if i == n - 1 else max(1, int(round(frac * w)))
            col = QColor(_color_for_seg(seg["sectionId"]))
            painter.fillRect(x, 0, seg_w, h, col)
            if seg_w > 32:
                # Dark text on coloured bg
                painter.setPen(QColor("#0a0a0a"))
                painter.drawText(x + 4, 0, seg_w - 8, h,
                                 Qt.AlignmentFlag.AlignVCenter
                                 | Qt.AlignmentFlag.AlignLeft,
                                 seg["sectionId"])
            # Divider
            if i < n - 1:
                painter.fillRect(x + seg_w - 1, 0, 1, h, QColor(T["bg"]))
            x += seg_w

        # Border
        painter.setPen(QColor(T["rule_strong"]))
        painter.drawRect(0, 0, w - 1, h - 1)
        painter.end()


# ── Row helpers ───────────────────────────────────────────────────────────────

class _NumCell(QDoubleSpinBox):
    """Compact spinbox for From/To cells."""

    def __init__(self, value: float, read_only: bool,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setDecimals(2)
        self.setRange(0.0, 9999.0)
        self.setSingleStep(0.05)
        self.setValue(value)
        self.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.setFont(_font(12, family=FONTS["text"], tabular=True))
        dim = T["steel03"] if read_only else T["white"]
        self.setStyleSheet(
            f"QDoubleSpinBox {{"
            f"  background: {T['input']};"
            f"  color: {dim};"
            f"  border: 1px solid {T['rule']};"
            f"  border-radius: 2px;"
            f"  padding: 3px 6px;"
            f"}}"
            f"QDoubleSpinBox:focus {{ border: 1px solid {T['steel03']}; }}"
        )
        if read_only:
            self.setReadOnly(True)
            self.setEnabled(False)


# ── Main widget ───────────────────────────────────────────────────────────────

class SegmentEditor(QWidget):
    """Inline segment editor — proportional preview bar + from/to/section table.

    Signals
    -------
    segments_changed(list)
        Emitted after every edit; payload is the tidied segment list.
    base_changed(str)
        Emitted when the base-section dropdown changes.
    """

    segments_changed = Signal(list)
    base_changed = Signal(str)

    # Keep value_changed as an alias so frame_tab.py wiring still works
    # without modification during this chunk.
    value_changed = Signal()

    MIN_SEG_M = 0.1

    def __init__(
        self,
        title: str,
        subtitle: str,
        base: str,
        total_length: float,
        segments: list[dict],
        sections_list: list[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sections = list(sections_list)
        self._total = max(float(total_length), 1e-3)
        self._segs: list[dict] = list(segments) or [
            {"from": 0.0, "to": round(self._total, 2), "sectionId": base}
        ]
        self._building = False   # guard re-entrant _rebuild_table
        # Debounce rebuilds during drag (Bug C1) — destroying/recreating
        # row widgets at 60fps causes visible flicker.
        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.timeout.connect(self._rebuild_table)

        vlay = QVBoxLayout(self)
        vlay.setContentsMargins(0, 4, 0, 8)
        vlay.setSpacing(6)

        # ── Header row ────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        eyebrow = FsEyebrow(title)
        hdr.addWidget(eyebrow, 1)
        subtitle_lbl = QLabel(f"{self._total:.2f} m · {subtitle}")
        subtitle_lbl.setFont(_font(10, family=FONTS["detail"],
                                   letter_spacing_em=0.06))
        subtitle_lbl.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
        hdr.addWidget(subtitle_lbl, 0, Qt.AlignmentFlag.AlignRight)
        vlay.addLayout(hdr)

        # ── Base dropdown ─────────────────────────────────────────────────
        base_row = QHBoxLayout()
        base_row.setContentsMargins(0, 0, 0, 0)
        base_row.setSpacing(8)
        base_lbl = QLabel("Base")
        base_lbl.setFont(_font(12, family=FONTS["text"]))
        base_lbl.setStyleSheet(f"color: {T['steel04']}; background: transparent;")
        base_lbl.setFixedWidth(50)
        self._base_select = FsSelect(base, options=sections_list)
        self._base_select.value_changed.connect(self._on_base_changed)
        base_row.addWidget(base_lbl)
        base_row.addWidget(self._base_select, 1)
        vlay.addLayout(base_row)

        # ── Preview bar ───────────────────────────────────────────────────
        self._bar = _PreviewBar()
        self._bar.boundary_moved.connect(self._on_boundary_drag)
        vlay.addWidget(self._bar)

        # ── Table header ──────────────────────────────────────────────────
        thdr = QHBoxLayout()
        thdr.setContentsMargins(0, 4, 0, 0)
        thdr.setSpacing(6)
        for txt, stretch in [("#", 0), ("From (m)", 1), ("To (m)", 1),
                              ("Section", 2), ("", 0)]:
            lbl = QLabel(txt)
            lbl.setFont(_font(10, family=FONTS["detail"],
                              letter_spacing_em=0.06))
            lbl.setStyleSheet(f"color: {T['steel03']}; background: transparent;")
            if txt == "#":
                lbl.setFixedWidth(18)
            elif txt == "":
                lbl.setFixedWidth(22)
            thdr.addWidget(lbl, stretch)
        # bottom hairline
        thdr_w = QWidget()
        thdr_w.setLayout(thdr)
        thdr_w.setStyleSheet(
            f"border-bottom: 1px solid {T['rule']}; background: transparent;")
        vlay.addWidget(thdr_w)

        # ── Rows container ────────────────────────────────────────────────
        self._rows_widget = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_widget)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(0)
        vlay.addWidget(self._rows_widget)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 4, 0, 0)
        btn_row.setSpacing(6)
        self.add_btn = FsBtnGhost("+ Add segment", dense=True)
        self.add_btn.clicked.connect(self._on_add)
        self.remove_btn = FsBtnGhost("− Remove last row", dense=True)
        self.remove_btn.clicked.connect(self._on_remove_last)
        btn_row.addWidget(self.add_btn)
        btn_row.addWidget(self.remove_btn)
        btn_row.addStretch(1)
        vlay.addLayout(btn_row)

        self._rebuild_table()

    # ── Public API ────────────────────────────────────────────────────────────

    def get_segments(self) -> list[dict]:
        """Return the current tidied segment list."""
        return list(self._segs)

    def set_segments(self, segs: list[dict]) -> None:
        """Replace segments from outside (e.g. optimiser result)."""
        self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()

    def get_base(self) -> str:
        return self._base_select.value()

    def set_base(self, name: str) -> None:
        self._base_select.set_value(name)

    def set_total_length(self, length_m: float) -> None:
        """Update total length and re-tidy segments proportionally."""
        self._total = max(float(length_m), 1e-3)
        self._segs = tidy_segments(self._segs, self._total)
        self._rebuild_table()

    # Legacy StiffenerLayout bridge so optimiser_dialog can still call
    # get_layout() / set_layout() without changes this chunk.
    def get_layout(self):  # -> StiffenerLayout
        from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
        segs = [
            StiffenerSegment(
                length_m=round(s["to"] - s["from"], 4),
                section_name=s["sectionId"],
            )
            for s in self._segs
            if s["to"] - s["from"] > 1e-6
        ]
        if not segs:
            segs = [StiffenerSegment(
                length_m=self._total,
                section_name=self.get_base(),
            )]
        return StiffenerLayout(base_section=self.get_base(), segments=segs)

    def set_layout(self, layout) -> None:  # layout: StiffenerLayout
        segs = []
        cursor = 0.0
        for seg in layout.segments:
            segs.append({
                "from": round(cursor, 4),
                "to":   round(cursor + seg.length_m, 4),
                "sectionId": seg.section_name,
            })
            cursor += seg.length_m
        self._segs = tidy_segments(segs, self._total)
        if layout.base_section in self._sections:
            self._base_select.set_value(layout.base_section)
        self._rebuild_table()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _rebuild_table(self) -> None:
        if self._building:
            return
        self._building = True
        try:
            # Clear old rows
            while self._rows_layout.count():
                item = self._rows_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            n = len(self._segs)
            for i, seg in enumerate(self._segs):
                row_w = self._make_row(i, seg, n)
                self._rows_layout.addWidget(row_w)

            self._bar.update_segs(self._segs, self._total)
        finally:
            self._building = False

    def _make_row(self, i: int, seg: dict, n: int) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 3, 0, 3)
        h.setSpacing(6)
        w.setStyleSheet(f"border-bottom: 1px solid {T['rule']}; background: transparent;")

        # Row index label
        idx_lbl = QLabel(str(i + 1))
        idx_lbl.setFixedWidth(18)
        idx_lbl.setFont(_font(10, family=FONTS["detail"]))
        idx_lbl.setStyleSheet(f"color: {T['steel04']}; background: transparent; border: none;")
        h.addWidget(idx_lbl, 0)

        # From cell — disabled for row 0
        from_cell = _NumCell(seg["from"], read_only=(i == 0))
        from_cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if i > 0:
            from_cell.valueChanged.connect(
                lambda v, _i=i: self._on_from_changed(_i, v))
        h.addWidget(from_cell, 1)

        # To cell — disabled for last row
        to_cell = _NumCell(seg["to"], read_only=(i == n - 1))
        to_cell.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if i < n - 1:
            to_cell.valueChanged.connect(
                lambda v, _i=i: self._on_to_changed(_i, v))
        h.addWidget(to_cell, 1)

        # Section select
        sec_sel = FsSelect(seg["sectionId"], options=self._sections)
        sec_sel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sec_sel.value_changed.connect(
            lambda v, _i=i: self._on_section_changed(_i, v))
        h.addWidget(sec_sel, 2)

        # Remove button (hidden when only 1 segment)
        if n > 1:
            rm_btn = QPushButton("×")
            rm_btn.setFixedWidth(22)
            rm_btn.setFont(_font(14, family=FONTS["text"]))
            rm_btn.setStyleSheet(
                f"QPushButton {{ background: transparent; color: {T['steel03']};"
                f" border: none; padding: 0; }}"
                f"QPushButton:hover {{ color: {T['white']}; }}"
            )
            rm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            rm_btn.clicked.connect(lambda *_, _i=i: self._on_remove_at(_i))
            h.addWidget(rm_btn, 0)
        else:
            spacer = QWidget()
            spacer.setFixedWidth(22)
            spacer.setStyleSheet("background: transparent; border: none;")
            h.addWidget(spacer, 0)

        return w

    def _emit(self) -> None:
        self.segments_changed.emit(list(self._segs))
        self.value_changed.emit()

    def _on_base_changed(self, value: str) -> None:
        self.base_changed.emit(value)
        self.value_changed.emit()

    def _on_from_changed(self, i: int, v: float) -> None:
        if self._building:
            return
        segs = [dict(s) for s in self._segs]
        segs[i]["from"] = v
        self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()
        self._emit()

    def _on_to_changed(self, i: int, v: float) -> None:
        if self._building:
            return
        segs = [dict(s) for s in self._segs]
        segs[i]["to"] = v
        self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()
        self._emit()

    def _on_section_changed(self, i: int, v: str) -> None:
        if self._building:
            return
        segs = [dict(s) for s in self._segs]
        segs[i]["sectionId"] = v
        # Deliberately skips _rebuild_table — section changes don't move boundaries,
        # so table row widgets stay valid; only the preview bar colour needs updating.
        self._segs = segs
        self._bar.update_segs(self._segs, self._total)
        self._emit()

    def _on_add(self) -> None:
        if not self._segs:
            self._segs = [{"from": 0.0, "to": round(self._total, 2),
                           "sectionId": self.get_base()}]
        else:
            last = self._segs[-1]
            midpoint = round((last["from"] + last["to"]) / 2, 2)
            if midpoint <= last["from"] + 1e-6:
                return   # Segment too short to split
            alt_map = {"63020N": "63020S1", "75020N": "75020S1"}
            new_sec = alt_map.get(last["sectionId"], last["sectionId"])
            segs = [dict(s) for s in self._segs]
            segs[-1]["to"] = midpoint
            segs.append({"from": midpoint, "to": last["to"], "sectionId": new_sec})
            self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()
        self._emit()

    def _on_remove_last(self) -> None:
        if len(self._segs) <= 1:
            return
        segs = [dict(s) for s in self._segs[:-1]]
        self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()
        self._emit()

    def _on_remove_at(self, i: int) -> None:
        if len(self._segs) <= 1:
            return
        segs = [dict(s) for j, s in enumerate(self._segs) if j != i]
        self._segs = tidy_segments(segs, self._total)
        self._rebuild_table()
        self._emit()

    def _on_boundary_drag(self, idx: int, new_from: float) -> None:
        """Handle a segment-boundary drag from _PreviewBar (Bug #4).

        Updates the model + preview bar immediately, but debounces the table
        rebuild (Bug C1) so 60fps drag events don't destroy/recreate widgets.
        """
        if self._building:
            return
        segs = [dict(s) for s in self._segs]
        segs[idx]["from"] = new_from
        segs[idx - 1]["to"] = new_from
        self._segs = tidy_segments(segs, self._total)
        self._bar.update_segs(self._segs, self._total)
        # Debounce the table rebuild — final state lands 100ms after the
        # user stops dragging.
        self._rebuild_timer.start(100)
        self._emit()
