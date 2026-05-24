"""OptimiserWorker — runs find_lightest_layout on a QThread.

Construct with all search parameters, move the worker to a QThread, connect
`run` to `thread.started`. Emits `progress(done, total)`, `finished(result)`,
and `error(message)`. Cancel by calling `cancel()` — the in-flight chunk
completes, no further chunks are submitted.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs,
    OptimiserResult,
)


class OptimiserWorker(QObject):
    progress = Signal(int, int)         # done, total
    finished = Signal(object)           # OptimiserResult | None
    error = Signal(str)

    def __init__(
        self,
        inputs: OptimiserInputs,
        *,
        column_family: list[str],
        rafter_family: list[str],
        column_max_segments: int,
        rafter_max_segments: int,
        snap_m: float,
        workers: int,
        mode: str,
        optimise_column: bool,
        optimise_rafter: bool,
        held_column_layout=None,
        held_rafter_layout=None,
    ) -> None:
        super().__init__()
        self._inputs = inputs
        self._kwargs = dict(
            column_family=column_family,
            rafter_family=rafter_family,
            column_max_segments=column_max_segments,
            rafter_max_segments=rafter_max_segments,
            snap_m=snap_m,
            workers=workers,
            mode=mode,
            optimise_column=optimise_column,
            optimise_rafter=optimise_rafter,
            held_column_layout=held_column_layout,
            held_rafter_layout=held_rafter_layout,
        )
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        # Imported lazily so the dialog module stays cheap to import.
        from portal_frame.standards.stiffener_optimiser import find_lightest_layout

        def _progress_cb(done: int, total: int) -> bool:
            self.progress.emit(done, total)
            return not self._cancel

        try:
            result: OptimiserResult | None = find_lightest_layout(
                self._inputs, progress=_progress_cb, **self._kwargs)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))
            return
        self.finished.emit(result)
