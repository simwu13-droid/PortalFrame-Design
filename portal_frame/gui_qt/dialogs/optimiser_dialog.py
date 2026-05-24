"""OptimiserDialog — modal Qt dialog for the Member Optimization workflow.

Run with QDialog.exec(). On Accept, the dialog sets:
    self.optimiser_result : OptimiserResult
    self.apply_column     : bool   (captured at Run time)
    self.apply_rafter     : bool   (captured at Run time)
On Cancel, optimiser_result stays None.
"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from portal_frame.gui_qt.dialogs.optimiser_helpers import (
    _format_layout,
    _related_to_base,
)
from portal_frame.gui_qt.dialogs.optimiser_worker import OptimiserWorker
from portal_frame.models.stiffeners import StiffenerLayout
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


_MODE_LABELS = {
    "Optimal (provably optimal)": "optimal",
    "Fast (>=99% accuracy)": "fast",
    "Quickest (~90-95% accuracy)": "quickest",
}


class OptimiserDialog(QDialog):
    def __init__(
        self,
        parent,
        *,
        inputs: OptimiserInputs,
        available_sections: list[str],
        column_base_name: str = "",
        rafter_base_name: str = "",
        held_column_layout: StiffenerLayout | None = None,
        held_rafter_layout: StiffenerLayout | None = None,
        allow_splits: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Member Optimization")
        self.setModal(True)
        self.resize(540, 620)

        self._inputs = inputs
        self._available_sections = list(available_sections)
        self._column_base_name = column_base_name
        self._rafter_base_name = rafter_base_name
        self._held_column_layout = held_column_layout
        self._held_rafter_layout = held_rafter_layout
        self._allow_splits = allow_splits

        # Result contract — populated only when the user accepts.
        self.optimiser_result = None
        self.apply_column: bool = False
        self.apply_rafter: bool = False

        # Run-time state.
        self._thread: QThread | None = None
        self._worker: OptimiserWorker | None = None
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(100)
        self._elapsed_timer.timeout.connect(self._tick_elapsed)
        self._start_time: float | None = None
        self._apply_column_at_run = False
        self._apply_rafter_at_run = False
        self._pending_result = None

        self._build_ui()

    # ── UI ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        outer.addWidget(self._build_members_group())
        outer.addWidget(self._build_family_group())
        outer.addWidget(self._build_solver_group())

        self._progress = QProgressBar()
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        outer.addWidget(self._progress)

        status_row = QHBoxLayout()
        self._status = QLabel("Idle")
        self._elapsed = QLabel("")
        status_row.addWidget(self._status, stretch=1)
        status_row.addWidget(self._elapsed, stretch=0)
        outer.addLayout(status_row)

        self._preview = QLabel("")
        self._preview.setWordWrap(True)
        outer.addWidget(self._preview)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._cancel_btn)
        self._action_btn = QPushButton("Run")
        self._action_btn.clicked.connect(self._on_run)
        btn_row.addWidget(self._action_btn)
        outer.addLayout(btn_row)

    def _build_members_group(self) -> QGroupBox:
        gb = QGroupBox("Members to optimise")
        h = QHBoxLayout(gb)
        self._opt_column = QCheckBox("Column")
        self._opt_column.setChecked(True)
        self._opt_rafter = QCheckBox("Rafter")
        self._opt_rafter.setChecked(True)
        h.addWidget(self._opt_column)
        h.addWidget(self._opt_rafter)
        h.addStretch(1)
        return gb

    def _build_family_group(self) -> QGroupBox:
        gb = QGroupBox("Section family")
        v = QVBoxLayout(gb)
        defaults = (
            _related_to_base(self._column_base_name, self._available_sections)
            | _related_to_base(self._rafter_base_name, self._available_sections)
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(160)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setVerticalSpacing(2)
        self._section_checks: dict[str, QCheckBox] = {}
        for i, name in enumerate(self._available_sections):
            cb = QCheckBox(name)
            cb.setChecked(name in defaults)
            self._section_checks[name] = cb
            grid.addWidget(cb, i // 3, i % 3)
        scroll.setWidget(inner)
        v.addWidget(scroll)
        return gb

    def _build_solver_group(self) -> QGroupBox:
        gb = QGroupBox("Solver settings")
        g = QGridLayout(gb)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)

        default_seg = 2 if self._allow_splits else 1
        seg_enabled = self._allow_splits

        g.addWidget(QLabel("Max segments — Column"), 0, 0)
        self._col_max_seg = QComboBox()
        self._col_max_seg.addItems(["1", "2", "3"])
        self._col_max_seg.setCurrentText(str(default_seg))
        self._col_max_seg.setEnabled(seg_enabled)
        g.addWidget(self._col_max_seg, 0, 1)

        g.addWidget(QLabel("Rafter"), 0, 2)
        self._raf_max_seg = QComboBox()
        self._raf_max_seg.addItems(["1", "2", "3"])
        self._raf_max_seg.setCurrentText(str(default_seg))
        self._raf_max_seg.setEnabled(seg_enabled)
        g.addWidget(self._raf_max_seg, 0, 3)

        if not self._allow_splits:
            hint = QLabel("(splits disabled — toggle 'Member varies along beam' to enable)")
            hint.setStyleSheet("color: #888;")
            g.addWidget(hint, 1, 0, 1, 4)

        g.addWidget(QLabel("Break-point snap (m)"), 2, 0)
        self._snap = QComboBox()
        self._snap.addItems(["0.25", "0.5", "1.0"])
        self._snap.setCurrentText("0.5")
        g.addWidget(self._snap, 2, 1)

        cpu_max = os.cpu_count() or 1
        g.addWidget(QLabel("CPU cores"), 3, 0)
        self._workers = QComboBox()
        self._workers.addItems([str(i) for i in range(1, cpu_max + 1)])
        self._workers.setCurrentText(str(min(4, cpu_max)))
        g.addWidget(self._workers, 3, 1)
        g.addWidget(QLabel(f"(machine has {cpu_max})"), 3, 2, 1, 2)

        g.addWidget(QLabel("Solver mode"), 4, 0)
        self._mode = QComboBox()
        self._mode.addItems(list(_MODE_LABELS.keys()))
        self._mode.setCurrentText("Optimal (provably optimal)")
        g.addWidget(self._mode, 4, 1, 1, 3)
        return gb

    # ── Run / progress / finish ─────────────────────────────────────────

    def _on_run(self) -> None:
        opt_col = self._opt_column.isChecked()
        opt_raf = self._opt_rafter.isChecked()
        if not (opt_col or opt_raf):
            self._status.setText("Select at least one member to optimise.")
            return
        family = [n for n, cb in self._section_checks.items() if cb.isChecked()]
        if not family:
            self._status.setText("Select at least one section.")
            return

        self._apply_column_at_run = opt_col
        self._apply_rafter_at_run = opt_raf

        col_max_seg = int(self._col_max_seg.currentText())
        raf_max_seg = int(self._raf_max_seg.currentText())
        snap = float(self._snap.currentText())
        workers = int(self._workers.currentText())
        mode = _MODE_LABELS[self._mode.currentText()]
        column_family = family if opt_col else []
        rafter_family = family if opt_raf else []

        self._set_inputs_enabled(False)
        self._action_btn.setEnabled(False)
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._status.setText("Searching...")
        self._preview.setText("")
        self._start_time = time.perf_counter()
        self._elapsed.setText("Elapsed: 0.0s")
        self._elapsed_timer.start()

        self._thread = QThread(self)
        self._worker = OptimiserWorker(
            self._inputs,
            column_family=column_family,
            rafter_family=rafter_family,
            column_max_segments=col_max_seg,
            rafter_max_segments=raf_max_seg,
            snap_m=snap,
            workers=workers,
            mode=mode,
            optimise_column=opt_col,
            optimise_rafter=opt_raf,
            held_column_layout=self._held_column_layout,
            held_rafter_layout=self._held_rafter_layout,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _on_progress(self, done: int, total: int) -> None:
        self._progress.setRange(0, max(total, 1))
        self._progress.setValue(done)
        self._status.setText(f"{done}/{total} layouts evaluated")

    def _on_finished(self, result) -> None:
        self._elapsed_timer.stop()
        self._freeze_elapsed()
        self._worker = None
        self._thread = None
        if result is None:
            self._status.setText("No passing layout found.")
            self._preview.setText("")
            self._set_inputs_enabled(True)
            self._action_btn.setEnabled(True)
            self._action_btn.setText("Run")
            try:
                self._action_btn.clicked.disconnect()
            except (TypeError, RuntimeError):
                pass
            self._action_btn.clicked.connect(self._on_run)
            return

        self._status.setText(
            f"Best layout: {result.mass_kg:.1f} kg total mass — "
            "Accept to apply, Cancel to discard.")
        lines: list[str] = []
        if self._apply_column_at_run:
            lines.append(_format_layout(result.column_layout, "Column"))
        if self._apply_rafter_at_run:
            lines.append(_format_layout(result.rafter_layout, "Rafter"))
        self._preview.setText("\n".join(lines))

        self._pending_result = result
        self._action_btn.setText("Accept")
        self._action_btn.setEnabled(True)
        try:
            self._action_btn.clicked.disconnect()
        except (TypeError, RuntimeError):
            pass
        self._action_btn.clicked.connect(self._on_accept)

    def _on_error(self, msg: str) -> None:
        self._elapsed_timer.stop()
        self._freeze_elapsed()
        self._worker = None
        self._thread = None
        self._status.setText(f"Error: {msg}")
        self._preview.setText("")
        self._set_inputs_enabled(True)
        self._action_btn.setEnabled(True)
        self._action_btn.setText("Run")
        try:
            self._action_btn.clicked.disconnect()
        except (TypeError, RuntimeError):
            pass
        self._action_btn.clicked.connect(self._on_run)

    def _on_accept(self) -> None:
        self.optimiser_result = self._pending_result
        self.apply_column = self._apply_column_at_run
        self.apply_rafter = self._apply_rafter_at_run
        self.accept()

    # ── Lifecycle / utility ─────────────────────────────────────────────

    def reject(self) -> None:
        # Cancel any in-flight worker and wait for it to finish so a late
        # signal does not arrive at a deleted dialog.
        if self._worker is not None:
            self._worker.cancel()
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._elapsed_timer.stop()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt signature)
        self.reject()
        event.accept()

    def _tick_elapsed(self) -> None:
        if self._start_time is None:
            return
        self._elapsed.setText(f"Elapsed: {time.perf_counter() - self._start_time:.1f}s")

    def _freeze_elapsed(self) -> None:
        if self._start_time is None:
            return
        self._elapsed.setText(f"Elapsed: {time.perf_counter() - self._start_time:.1f}s")

    def _set_inputs_enabled(self, enabled: bool) -> None:
        for w in (self._opt_column, self._opt_rafter,
                  self._col_max_seg, self._raf_max_seg,
                  self._snap, self._workers, self._mode):
            w.setEnabled(enabled and (
                w not in (self._col_max_seg, self._raf_max_seg)
                or self._allow_splits))
        for cb in self._section_checks.values():
            cb.setEnabled(enabled)
