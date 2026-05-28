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
    attempted = 0
    failed = 0
    for path in _FONTS_DIR.iterdir():
        if path.suffix.lower() in (".ttf", ".woff2", ".otf"):
            attempted += 1
            if QFontDatabase.addApplicationFont(str(path)) == -1:
                failed += 1
    if failed:
        print(f"[fonts] warning: {failed}/{attempted} bundled fonts failed to register",
              file=sys.stderr)
    # Diagnostic: show which brand families actually registered so low-contrast
    # fallback fonts are immediately obvious in the run log.
    registered = [
        f for f in QFontDatabase.families()
        if "Haas" in f or "Supply" in f or "Neue" in f
    ]
    if registered:
        print(f"[fonts] registered: {registered}", file=sys.stderr)
    else:
        print("[fonts] warning: no Neue Haas / PP Supply Sans families found — "
              "UI will use system fallback fonts (may look low-contrast)",
              file=sys.stderr)


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    _register_bundled_fonts()
    from portal_frame.gui_qt.app import main as app_main
    assert QApplication.instance() is app, "gui_qt.app.main() must reuse the existing QApplication"
    return app_main()


if __name__ == "__main__":
    sys.exit(main())
