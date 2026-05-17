"""SpaceGass 2D Portal Frame Generator — Qt GUI — root wrapper.

Mirrors ``portal_frame_gui.py`` (the Tk wrapper) for ergonomic CLI use:
``python portal_frame_gui_qt.py`` is equivalent to
``python -m portal_frame.run_gui_qt``.

The actual implementation lives in ``portal_frame/gui_qt/``.
"""
from __future__ import annotations

import sys

from portal_frame.run_gui_qt import main


if __name__ == "__main__":
    sys.exit(main())
