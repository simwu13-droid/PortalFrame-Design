"""StiffenerEditor — colored segment bar + table multi-segment section layout editor."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import FONT
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


# Section colour palette — matches gui/stiffener_editor.py and frame_render.py
# so the editor bar and canvas are visually consistent.
SECTION_COLORS = {
    "S2":       "#e5c07b",   # amber  — heaviest stiffener variant
    "S1":       "#98c379",   # green  — lighter stiffener variant
    "base":     "#7eb6ff",   # blue   — base (un-stiffened) section
    "fallback": "#888888",   # grey   — any other section name
}


def _color_for_section(name: str, base_name: str) -> str:
    """Return a hex colour for a section name relative to the member's base section."""
    if name.endswith("S2"):
        return SECTION_COLORS["S2"]
    if name.endswith("S1"):
        return SECTION_COLORS["S1"]
    if name == base_name:
        return SECTION_COLORS["base"]
    return SECTION_COLORS["fallback"]


class SegmentBar(QWidget):
    """Horizontal colored bar with draggable boundary handles.

    Each boundary between segments shows a draggable handle the user can grab
    to resize adjacent segments. Colours match SECTION_COLORS so the editor
    and the canvas tell the same visual story: S2=amber, S1=green,
    base section=blue.

    Emits ``boundary_changed(index, position_m)`` while dragging — index is
    the boundary between segment[index] and segment[index+1], position_m is
    the new boundary position along the member (0 → total_length).
    """

    boundary_changed = Signal(int, float)

    HANDLE_HIT_PX = 6     # mouse hit radius around each boundary line
    HANDLE_W_PX = 4       # visible width of the handle
    MIN_SEG_M = 0.1       # matches gui/stiffener_editor_logic.MIN_SEG_M

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(28)
        self.setMouseTracking(True)
        # Stored in metres so pixel/metre conversion stays correct as the
        # widget is resized.
        self._segments: list[tuple[float, str]] = []   # [(length_m, name), …]
        self._total_length: float = 0.0
        self._base_name: str = ""
        self._hover_handle: int = -1
        self._drag_handle: int = -1

    def update_layout(
        self, layout: StiffenerLayout | None, total_length: float, base_name: str = ""
    ) -> None:
        self._total_length = float(total_length)
        self._base_name = base_name
        if layout is None or not layout.segments or total_length <= 0:
            self._segments = []
        else:
            self._segments = [
                (seg.length_m, seg.section_name)
                for seg in layout.segments
                if seg.length_m > 1e-6
            ]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt convention)
        painter = QPainter(self)
        w, h = self.width(), self.height()

        if not self._segments or self._total_length <= 0:
            painter.fillRect(0, 0, w, h, QColor("#2d2d30"))
            painter.end()
            return

        # Draw segments and remember boundary x-positions for handle drawing.
        x = 0
        boundary_xs: list[int] = []
        for i, (length_m, sec_name) in enumerate(self._segments):
            frac = length_m / self._total_length
            # Last segment claims any remaining pixels to avoid rounding gaps.
            seg_w = (w - x) if i == len(self._segments) - 1 else max(
                1, int(round(frac * w)))
            color = _color_for_section(sec_name, self._base_name)
            painter.fillRect(x, 0, seg_w, h, QColor(color))
            if seg_w > 40:
                painter.setPen(QColor("#1e1e1e"))
                painter.drawText(x + 2, 0, seg_w - 4, h,
                                 Qt.AlignmentFlag.AlignCenter, sec_name)
            x += seg_w
            if i < len(self._segments) - 1:
                boundary_xs.append(x)

        # Draw a handle at each interior boundary.
        for i, bx in enumerate(boundary_xs):
            active = (i == self._drag_handle) or (i == self._hover_handle)
            hx = bx - self.HANDLE_W_PX // 2
            painter.fillRect(hx, 0, self.HANDLE_W_PX, h,
                             QColor("#ffffff" if active else "#cccccc"))
            painter.setPen(QColor("#1e1e1e"))
            painter.drawRect(hx, 0, self.HANDLE_W_PX - 1, h - 1)

        painter.end()

    # ── Mouse interaction ────────────────────────────────────────────

    def _boundary_x_positions(self) -> list[int]:
        """x-pixel positions of interior segment boundaries (left → right)."""
        if not self._segments or self._total_length <= 0:
            return []
        w = self.width()
        x = 0
        out: list[int] = []
        for i, (length_m, _) in enumerate(self._segments[:-1]):
            frac = length_m / self._total_length
            x += max(1, int(round(frac * w)))
            out.append(x)
        return out

    def _handle_at(self, x_px: float) -> int:
        for i, bx in enumerate(self._boundary_x_positions()):
            if abs(x_px - bx) <= self.HANDLE_HIT_PX:
                return i
        return -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt convention)
        x = event.position().x()
        if self._drag_handle >= 0:
            self._emit_drag(x)
            return
        h = self._handle_at(x)
        if h != self._hover_handle:
            self._hover_handle = h
            self.setCursor(
                Qt.CursorShape.SizeHorCursor if h >= 0
                else Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt convention)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        h = self._handle_at(event.position().x())
        if h >= 0:
            self._drag_handle = h
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt convention)
        if event.button() == Qt.MouseButton.LeftButton and self._drag_handle >= 0:
            self._drag_handle = -1
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt convention)
        if self._drag_handle < 0 and self._hover_handle >= 0:
            self._hover_handle = -1
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def _emit_drag(self, x_px: float) -> None:
        if self._drag_handle < 0 or self._total_length <= 0:
            return
        w = self.width()
        if w <= 0:
            return
        idx = self._drag_handle
        # Cumulative metres at the start of segment[idx] and end of segment[idx+1].
        before = sum(length for length, _ in self._segments[:idx])
        through = before + self._segments[idx][0] + self._segments[idx + 1][0]
        pos_m = (x_px / w) * self._total_length
        lo = before + self.MIN_SEG_M
        hi = through - self.MIN_SEG_M
        pos_m = max(lo, min(hi, pos_m))
        self.boundary_changed.emit(idx, pos_m)


class StiffenerEditor(QWidget):
    """Multi-segment section layout editor.

    Displays a colored SegmentBar showing proportional sections, plus a
    QTableWidget with From / To / Section columns for precise editing.

    Invariants enforced by the editor:
      * From cells are auto-derived from the previous row's To (read-only).
      * The last row's To is locked at total_length (read-only).
      * To cells are clamped to keep every segment ≥ MIN_SEG_M and within
        [previous boundary, next boundary]; over-length input snaps back.
      * get_layout() normalises rounding so the layout always validates.
    """

    value_changed = Signal()
    MIN_SEG_M = 0.1   # matches gui/stiffener_editor_logic.MIN_SEG_M

    def __init__(
        self,
        section_names: list[str],
        base_section: str,
        total_length_m: float,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._section_names = list(section_names)
        self._total_length = float(total_length_m)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(QLabel("Base:"))
        self.base_combo = QComboBox()
        self.base_combo.addItems(self._section_names)
        if base_section in self._section_names:
            self.base_combo.setCurrentText(base_section)
        self.base_combo.currentTextChanged.connect(lambda _: self.value_changed.emit())
        top.addWidget(self.base_combo, stretch=1)
        layout.addLayout(top)

        self._bar = SegmentBar()
        self._bar.boundary_changed.connect(self._on_bar_drag)
        layout.addWidget(self._bar)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["From (m)", "To (m)", "Section"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        # From cells are auto-derived from the previous row's To, so the user
        # only ever edits the To column. itemChanged propagates a To edit
        # forward to the next row's From, then emits value_changed once.
        self.table.itemChanged.connect(self._on_table_item_changed)
        layout.addWidget(self.table)

        # The table auto-sizes to row content (no internal scrolling) so 3+
        # segments are all visible at once.
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setEditTriggers(self.table.EditTrigger.DoubleClicked
                                   | self.table.EditTrigger.SelectedClicked)

        btns = QHBoxLayout()
        self.add_btn = QPushButton("+ Add segment")
        self.add_btn.clicked.connect(self.add_segment)
        self.remove_btn = QPushButton("- Remove last row")
        self.remove_btn.clicked.connect(self.remove_last_segment)
        btns.addWidget(self.add_btn)
        btns.addWidget(self.remove_btn)
        layout.addLayout(btns)

        self.value_changed.connect(self._update_bar)
        self._set_rows([(0.0, self._total_length, base_section)])
        self._update_bar()

    # ── Public API ────────────────────────────────────────────────────

    def get_layout(self) -> StiffenerLayout:
        segments: list[StiffenerSegment] = []
        for r in range(self.table.rowCount()):
            try:
                t0 = float(self._cell_text(r, 0))
                t1 = float(self._cell_text(r, 1))
                sec = self._cell_section(r)
            except (ValueError, TypeError):
                continue
            length = t1 - t0
            if length < 1e-6:
                continue  # Skip degenerate/zero-length segments.
            segments.append(StiffenerSegment(length_m=length, section_name=sec))
        if not segments:
            segments = [StiffenerSegment(
                length_m=self._total_length,
                section_name=self.base_combo.currentText(),
            )]
        # Normalise so total exactly matches member length — the table shows
        # 2-decimal values (cm precision) but the true member length usually
        # has sub-mm precision (e.g. 11.1081 m for a √-of-sum rafter). The
        # last segment absorbs the rounding delta so validate_layout_length
        # (±1 mm tolerance) never spuriously rejects user-typed values.
        total = sum(s.length_m for s in segments)
        delta = self._total_length - total
        if abs(delta) > 1e-9:
            last = segments[-1]
            new_len = max(1e-6, last.length_m + delta)
            segments[-1] = StiffenerSegment(
                length_m=new_len, section_name=last.section_name)
        return StiffenerLayout(
            base_section=self.base_combo.currentText(),
            segments=segments,
        )

    def set_layout(self, layout: StiffenerLayout) -> None:
        if layout.base_section in self._section_names:
            self.base_combo.setCurrentText(layout.base_section)
        rows: list[tuple[float, float, str]] = []
        cursor = 0.0
        for seg in layout.segments:
            rows.append((cursor, cursor + seg.length_m, seg.section_name))
            cursor += seg.length_m
        self._set_rows(rows)
        self._update_bar()

    def set_total_length(self, length_m: float) -> None:
        self._total_length = float(length_m)

    def add_segment(self) -> None:
        n = self.table.rowCount()
        if n == 0:
            self._append_row(0.0, self._total_length, self.base_combo.currentText())
            self._refresh_editability()
            self.value_changed.emit()
            return
        try:
            last_from = float(self._cell_text(n - 1, 0))
            last_to = float(self._cell_text(n - 1, 1))
        except (ValueError, TypeError):
            last_from = 0.0
            last_to = self._total_length

        if last_to >= self._total_length - 1e-6:
            # Member already fully covered — split the last segment in half
            # rather than appending a zero-length row.
            mid = round((last_from + last_to) / 2.0, 2)
            if mid <= last_from + 1e-6:
                return  # Segment too short to split; ignore.
            sec = self._cell_section(n - 1)
            self.table.blockSignals(True)
            item = self.table.item(n - 1, 1)
            if item:
                item.setText(f"{mid:.2f}")
            self.table.blockSignals(False)
            self._append_row(mid, last_to, sec)
        else:
            new_to = min(last_to + 0.5, self._total_length)
            self._append_row(last_to, new_to, self.base_combo.currentText())
        self._refresh_editability()
        self.value_changed.emit()

    def remove_last_segment(self) -> None:
        """Drop the final segment and extend the new last segment to total_length."""
        n = self.table.rowCount()
        if n <= 1:
            return
        self.table.removeRow(n - 1)
        # Extend the new last row to cover the freed length so the layout
        # still spans the full member.
        self.table.blockSignals(True)
        try:
            new_last = self.table.item(self.table.rowCount() - 1, 1)
            if new_last is not None:
                new_last.setText(f"{self._total_length:.2f}")
        finally:
            self.table.blockSignals(False)
        self._refresh_editability()
        self.value_changed.emit()

    # ── Private helpers ───────────────────────────────────────────────

    def _update_bar(self) -> None:
        self._bar.update_layout(
            self.get_layout(), self._total_length, self.base_combo.currentText()
        )

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        """Validate, clamp, and propagate a To-cell edit.

        From cells are read-only and any sneaked edit is reverted. To cells
        are parsed as float, clamped so the segment and its neighbour stay
        ≥ MIN_SEG_M and within [0, total_length], then propagated to the
        next row's From.
        """
        col = item.column()
        row = item.row()
        if col == 0:
            # From column — restore from previous row's To (or 0 for row 0).
            expected = "0.00"
            if row > 0:
                prev_to = self.table.item(row - 1, 1)
                if prev_to is not None:
                    expected = prev_to.text()
            if item.text() != expected:
                self.table.blockSignals(True)
                try:
                    item.setText(expected)
                finally:
                    self.table.blockSignals(False)
            self.value_changed.emit()
            return
        if col != 1:
            # Anything else (Section column shouldn't fire here, but be safe).
            self.value_changed.emit()
            return

        # ── To column ─────────────────────────────────────────────────
        try:
            requested = float(item.text())
        except (ValueError, TypeError):
            # Invalid — revert to a safe value (From + MIN_SEG_M).
            from_item = self.table.item(row, 0)
            try:
                row_from = float(from_item.text()) if from_item else 0.0
            except (ValueError, TypeError):
                row_from = 0.0
            requested = row_from + self.MIN_SEG_M

        clamped = self._clamp_to_value(row, requested)
        clamped_str = f"{clamped:.2f}"
        if item.text() != clamped_str:
            self.table.blockSignals(True)
            try:
                item.setText(clamped_str)
            finally:
                self.table.blockSignals(False)
        # Propagate the clamped value to the next row's From.
        if row + 1 < self.table.rowCount():
            next_from = self.table.item(row + 1, 0)
            if next_from is not None and next_from.text() != clamped_str:
                self.table.blockSignals(True)
                try:
                    next_from.setText(clamped_str)
                finally:
                    self.table.blockSignals(False)
        self.value_changed.emit()

    def _clamp_to_value(self, row: int, requested: float) -> float:
        """Clamp the To value at the given row.

        Lower bound = row's From + MIN_SEG_M.
        Upper bound = next row's To − MIN_SEG_M, or total_length for the last row.
        Also clamped overall to [0, total_length].
        """
        from_item = self.table.item(row, 0)
        try:
            row_from = float(from_item.text()) if from_item else 0.0
        except (ValueError, TypeError):
            row_from = 0.0
        lo = row_from + self.MIN_SEG_M
        if row + 1 >= self.table.rowCount():
            hi = self._total_length
        else:
            next_to_item = self.table.item(row + 1, 1)
            try:
                next_to = (float(next_to_item.text()) if next_to_item
                           else self._total_length)
            except (ValueError, TypeError):
                next_to = self._total_length
            hi = next_to - self.MIN_SEG_M
        # Outer cap: never exceed the member length.
        hi = min(hi, self._total_length)
        if lo > hi:
            # Degenerate (extremely short member) — pin to From for safety.
            return row_from
        return max(lo, min(hi, requested))

    def _refresh_editability(self) -> None:
        """Lock the last row's To cell at total_length; unlock interior To cells."""
        n = self.table.rowCount()
        for r in range(n):
            item = self.table.item(r, 1)
            if item is None:
                continue
            if r == n - 1:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setForeground(QColor("#888888"))
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
                item.setForeground(QColor("#dcdcdc"))
        self._resize_table_to_rows()

    def _resize_table_to_rows(self) -> None:
        """Size the table so every row is visible without an inner scroll bar."""
        header_h = self.table.horizontalHeader().height()
        total = header_h + 2 * self.table.frameWidth()
        for r in range(self.table.rowCount()):
            total += self.table.rowHeight(r)
        self.table.setFixedHeight(max(total, header_h + 24))

    def _on_bar_drag(self, boundary_index: int, new_pos_m: float) -> None:
        """Apply a segment-bar drag: rewrite the two cells flanking the boundary.

        Boundary index ``b`` sits between table row ``b`` (its To cell) and
        row ``b+1`` (its From cell). Both must update together so the
        adjacent segments resize symmetrically.
        """
        new_pos = round(new_pos_m, 2)
        self.table.blockSignals(True)
        try:
            item_to = self.table.item(boundary_index, 1)
            if item_to is not None:
                item_to.setText(f"{new_pos:.2f}")
            item_from = self.table.item(boundary_index + 1, 0)
            if item_from is not None:
                item_from.setText(f"{new_pos:.2f}")
        finally:
            self.table.blockSignals(False)
        self.value_changed.emit()

    def _cell_text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text() if item else ""

    def _cell_section(self, row: int) -> str:
        w = self.table.cellWidget(row, 2)
        if isinstance(w, QComboBox):
            return w.currentText()
        item = self.table.item(row, 2)
        return item.text() if item else ""

    def _set_rows(self, rows: list[tuple[float, float, str]]) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for t0, t1, sec in rows:
            self._append_row(t0, t1, sec)
        self.table.blockSignals(False)
        self._refresh_editability()

    def _append_row(self, t0: float, t1: float, sec: str) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        # From cell is read-only — it tracks the previous row's To.
        from_item = QTableWidgetItem(f"{t0:.2f}")
        from_item.setFlags(from_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        from_item.setForeground(QColor("#888888"))
        self.table.setItem(r, 0, from_item)
        self.table.setItem(r, 1, QTableWidgetItem(f"{t1:.2f}"))
        combo = QComboBox()
        combo.addItems(self._section_names)
        if sec in self._section_names:
            combo.setCurrentText(sec)
        combo.currentTextChanged.connect(lambda _: self.value_changed.emit())
        self.table.setCellWidget(r, 2, combo)
