"""Qt GUI entry point. Registers bundled brand fonts before QApplication."""
from __future__ import annotations

import sys
from pathlib import Path


_FONTS_DIR = Path(__file__).resolve().parent / "gui_qt" / "fonts"


def _register_bundled_fonts() -> None:
    """Load every .ttf/.woff2 under gui_qt/fonts/ into Qt's font database.

    Must be called AFTER QApplication is constructed (Qt constraint) but
    BEFORE any widget is created so the family names resolve correctly.
    Silently skips missing files — the app still launches with system
    fallback fonts if the bundle is incomplete.
    """
    if not _FONTS_DIR.exists():
        return
    from PySide6.QtGui import QFontDatabase
    for path in _FONTS_DIR.iterdir():
        if path.suffix.lower() in (".ttf", ".woff2", ".otf"):
            QFontDatabase.addApplicationFont(str(path))


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    _register_bundled_fonts()
    from portal_frame.gui_qt.app import main as app_main
    return app_main()


if __name__ == "__main__":
    sys.exit(main())
