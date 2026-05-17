"""Headless smoke test for the Qt GUI.

Launches ``PortalFrameQtApp``, schedules a close after ``--seconds`` (default
2.5 s), and exits non-zero if any of these occur:

- An exception escapes the Qt event loop (non-zero exit code).
- Python's stderr contains text matching /traceback|qfatal|segfault/i.

Note: ``redirect_stderr`` intercepts Python-level ``sys.stderr`` only.
C-level Qt messages (e.g. ``qFatal``, ``qCritical``) write to OS fd 2
and are NOT captured by this mechanism. The gate catches Python tracebacks
and explicit Python-level prints, not low-level Qt crashes.

Use:

    python scripts/qt_smoke.py
    python scripts/qt_smoke.py --seconds 5

This is not a pytest test (because pytest-qt does its own qApp management).
It's a CLI gate — run it at the end of each milestone.
"""
from __future__ import annotations

import argparse
import io
import re
import sys
from contextlib import redirect_stderr

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from portal_frame.gui_qt.app import PortalFrameQtApp


BAD_PATTERN = re.compile(r"traceback|qfatal|segfault", re.IGNORECASE)


def run(seconds: float) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    window = PortalFrameQtApp()
    window.show()

    QTimer.singleShot(int(seconds * 1000), window.close)

    captured = io.StringIO()
    with redirect_stderr(captured):
        rc = app.exec()

    text = captured.getvalue()
    sys.stderr.write(text)

    if rc != 0:
        print(f"[qt_smoke] Qt event loop exited with rc={rc}", file=sys.stderr)
        return rc

    match = BAD_PATTERN.search(text)
    if match:
        print(
            f"[qt_smoke] Detected error pattern {match.group(0)!r} in stderr",
            file=sys.stderr,
        )
        return 1

    print("[qt_smoke] OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Qt GUI smoke test")
    parser.add_argument("--seconds", type=float, default=2.5)
    args = parser.parse_args()
    return run(args.seconds)


if __name__ == "__main__":
    sys.exit(main())
