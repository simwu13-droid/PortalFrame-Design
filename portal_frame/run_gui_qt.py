"""Qt GUI entry point. Mirrors ``portal_frame.run_gui`` for the Tk app."""
from __future__ import annotations


def main() -> int:
    from portal_frame.gui_qt.app import main as app_main
    return app_main()


if __name__ == "__main__":
    import sys
    sys.exit(main())
