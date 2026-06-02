# Qt UI Foundation — M0: Project Skeleton

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up an empty PySide6 + pyvistaqt skeleton (`portal_frame/gui_qt/`) that launches a blank `QMainWindow`, embeds a `pyvistaqt.QtInteractor` 2D canvas, and passes a stderr-clean smoke test — without touching any Tk code.

**Architecture:** New parallel package `portal_frame/gui_qt/` next to existing `portal_frame/gui/`. New launcher `portal_frame/run_gui_qt.py` and root wrapper `portal_frame_gui_qt.py`. Existing Tk app and 244 backend tests stay untouched. Skeleton has no real widgets yet — just enough to verify the toolkit installs, the window opens, the embedded VTK canvas initialises, and `pytest-qt` runs.

**Tech Stack:** Python 3.11+ · PySide6 (LGPL) · pyvistaqt (MIT) · pytest-qt (MIT) · existing PyVista 0.44.1 / VTK 9.3.1 (pulled in by pyvistaqt).

**Scope note:** The design spec (`docs/superpowers/specs/2026-05-18-qt-ui-foundation-design.md`) originally combined the orchestration lift with M0. On inspection the lift requires refactoring ~17 functions to drop their `app` parameter — that's its own milestone and gets a separate plan when needed. M0 here is **skeleton only**.

---

### Task 1: Add Qt dependencies to pyproject.toml

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Read current pyproject.toml**

Run: `type pyproject.toml` (or `cat`).

Confirm current contents:

```toml
[project]
name = "portal-frame"
version = "0.1.0"
description = "SpaceGass 2D portal frame generator for Formsteel CFS sections with NZ loading"
requires-python = ">=3.10"
dependencies = [
    "PyNiteFEA==2.4.1",
]

[project.scripts]
portal-frame = "portal_frame.cli:main"
portal-frame-gui = "portal_frame.run_gui:main"
```

- [ ] **Step 2: Edit pyproject.toml to add Qt deps + Qt launcher script**

Replace the file's contents with:

```toml
[project]
name = "portal-frame"
version = "0.1.0"
description = "SpaceGass 2D portal frame generator for Formsteel CFS sections with NZ loading"
requires-python = ">=3.10"
dependencies = [
    "PyNiteFEA==2.4.1",
    "PySide6>=6.6,<7",
    "pyvistaqt>=0.11,<0.12",
    "pyvista>=0.44,<0.45",
]

[project.optional-dependencies]
dev = [
    "pytest>=8",
    "pytest-qt>=4.4,<5",
]

[project.scripts]
portal-frame = "portal_frame.cli:main"
portal-frame-gui = "portal_frame.run_gui:main"
portal-frame-gui-qt = "portal_frame.run_gui_qt:main"
```

Licence sanity: PySide6 is LGPLv3, pyvistaqt is MIT, pyvista/VTK are BSD-3, pytest-qt is MIT. All free for commercial distribution.

- [ ] **Step 3: Install new deps**

Run: `pip install -e ".[dev]"`

Expected: PySide6, pyvistaqt, pytest-qt download and install. No error.

If a wheel fails to build on Windows, ensure you have the latest pip: `python -m pip install --upgrade pip`, then retry.

- [ ] **Step 4: Verify imports work**

Run: `python -c "import PySide6; import pyvistaqt; from PySide6.QtWidgets import QApplication; print('ok'); print('PySide6', PySide6.__version__); print('pyvistaqt', pyvistaqt.__version__)"`

Expected: prints `ok` and two version lines. No error.

- [ ] **Step 5: Confirm 244 existing tests still pass**

Run: `python -m pytest tests/ -q`

Expected: 244 passed (or whatever the current count is — must be the same as before this task).

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml
git commit -m "build(qt-m0): add PySide6, pyvistaqt, pytest-qt deps + Qt launcher script"
```

---

### Task 2: Create empty gui_qt package skeleton

**Files:**
- Create: `portal_frame/gui_qt/__init__.py`
- Create: `portal_frame/gui_qt/canvas/__init__.py`
- Create: `portal_frame/gui_qt/tabs/__init__.py`
- Create: `portal_frame/gui_qt/dialogs/__init__.py`

- [ ] **Step 1: Create gui_qt package init**

Create `portal_frame/gui_qt/__init__.py` with contents:

```python
"""Qt + pyvistaqt GUI for the portal frame generator.

Parallel build alongside ``portal_frame.gui`` (Tkinter). See
``docs/superpowers/specs/2026-05-18-qt-ui-foundation-design.md`` for the
full design rationale. The Tk app remains the production GUI until this
package reaches feature parity (milestone M7).
"""
```

- [ ] **Step 2: Create subpackage inits**

Create three more files, each with a one-line module docstring:

`portal_frame/gui_qt/canvas/__init__.py`:

```python
"""pyvistaqt canvas — frame rendering, overlays, picking, HUD."""
```

`portal_frame/gui_qt/tabs/__init__.py`:

```python
"""Tab builders (Frame, Wind, Earthquake, Crane, Combos)."""
```

`portal_frame/gui_qt/dialogs/__init__.py`:

```python
"""Modal/non-modal dialogs (Wind Surface, Optimiser, Member Popout)."""
```

- [ ] **Step 3: Verify package imports**

Run: `python -c "import portal_frame.gui_qt; import portal_frame.gui_qt.canvas; import portal_frame.gui_qt.tabs; import portal_frame.gui_qt.dialogs; print('ok')"`

Expected: prints `ok`. No error.

- [ ] **Step 4: Commit**

```bash
git add portal_frame/gui_qt/
git commit -m "feat(qt-m0): scaffold gui_qt/ package + canvas/tabs/dialogs subpackages"
```

---

### Task 3: Create QMainWindow shell with embedded QtInteractor

**Files:**
- Create: `portal_frame/gui_qt/app.py`

This is the only non-trivial code in M0. It defines `PortalFrameQtApp`, a `QMainWindow` with a `QTabWidget` (5 empty tabs matching the Tk app) and an embedded `pyvistaqt.QtInteractor` in the central widget. No widgets inside the tabs yet — those are M2+.

- [ ] **Step 1: Create the app module**

Create `portal_frame/gui_qt/app.py`:

```python
"""Qt main window skeleton — M0.

Provides ``PortalFrameQtApp`` (a ``QMainWindow``) with:

- An empty ``QTabWidget`` carrying placeholder tabs that mirror the Tk
  app's structure (Frame, Wind, Earthquake, Crane, Combos).
- A central area split between the tab widget (left) and a ``pyvistaqt``
  ``QtInteractor`` 2D canvas (right). The canvas is configured for
  parallel projection looking down +Z — i.e. the XY plane is the view
  plane, matching the Tk app's convention.
- A menu bar with a File menu (Quit only, for M0).
- A status bar with a fixed "Ready" label.

No tab content, no real canvas geometry, no menu actions beyond Quit.
M1 onwards adds those.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QWidget,
)
from pyvistaqt import QtInteractor


TAB_NAMES = ("Frame", "Wind", "Earthquake", "Crane", "Combos")


class PortalFrameQtApp(QMainWindow):
    """Top-level window for the Qt port. M0 skeleton only."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Portal Frame Generator — Qt (M0 skeleton)")
        self.resize(1400, 900)

        self._build_menu()
        self._build_central()
        self._build_status_bar()

    # --- UI construction ------------------------------------------------

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

    def _build_central(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        self.tabs = QTabWidget(splitter)
        for name in TAB_NAMES:
            placeholder = QWidget()
            self.tabs.addTab(placeholder, name)
        splitter.addWidget(self.tabs)

        # pyvistaqt canvas — 2D parallel projection looking down +Z so
        # the XY plane is the drawing plane (Y up, matches Tk app).
        self.plotter = QtInteractor(splitter)
        self.plotter.enable_parallel_projection()
        self.plotter.view_xy()
        self.plotter.set_background("#1a1a1a")
        splitter.addWidget(self.plotter.interactor)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([420, 980])

        self.setCentralWidget(splitter)

    def _build_status_bar(self) -> None:
        bar = QStatusBar(self)
        bar.showMessage("Ready")
        self.setStatusBar(bar)

    # --- Lifecycle ------------------------------------------------------

    def closeEvent(self, event):  # noqa: N802 — Qt API
        # Cleanly tear down the VTK render window before the Qt event
        # loop exits. Skipping this causes a Windows crash on some VTK
        # builds when the interactor's destructor runs after Qt has
        # already gone.
        try:
            self.plotter.close()
        except Exception:  # noqa: BLE001 — defensive
            pass
        super().closeEvent(event)


def main() -> int:
    """Entry point used by ``portal_frame.run_gui_qt``."""
    app = QApplication.instance() or QApplication(sys.argv)
    window = PortalFrameQtApp()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Sanity-import the module**

Run: `python -c "from portal_frame.gui_qt.app import PortalFrameQtApp; print('ok')"`

Expected: prints `ok`. No error. (This only imports — it does NOT launch the window. Window launch is Task 5.)

- [ ] **Step 3: Commit**

```bash
git add portal_frame/gui_qt/app.py
git commit -m "feat(qt-m0): QMainWindow shell with embedded pyvistaqt 2D canvas"
```

---

### Task 4: Create Qt launcher script

**Files:**
- Create: `portal_frame/run_gui_qt.py`

- [ ] **Step 1: Create launcher**

Create `portal_frame/run_gui_qt.py`:

```python
"""Qt GUI entry point. Mirrors ``portal_frame.run_gui`` for the Tk app."""
from __future__ import annotations


def main() -> int:
    from portal_frame.gui_qt.app import main as app_main
    return app_main()


if __name__ == "__main__":
    import sys
    sys.exit(main())
```

- [ ] **Step 2: Commit**

```bash
git add portal_frame/run_gui_qt.py
git commit -m "feat(qt-m0): add portal_frame.run_gui_qt launcher"
```

---

### Task 5: Create root-level Qt wrapper (parity with portal_frame_gui.py)

**Files:**
- Create: `portal_frame_gui_qt.py` (at repo root)

- [ ] **Step 1: Create wrapper**

Create `portal_frame_gui_qt.py`:

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add portal_frame_gui_qt.py
git commit -m "feat(qt-m0): add root-level portal_frame_gui_qt.py wrapper"
```

---

### Task 6: Write a smoke-test launch helper

The Tk app uses a "launch + grep stderr for Traceback" pattern (see memory `feedback_gui_smoke_test.md`). Reuse the same shape for Qt. This is a developer-facing script, not a test.

**Files:**
- Create: `scripts/qt_smoke.py`

- [ ] **Step 1: Create scripts/ directory if missing**

Run: `if not exist scripts mkdir scripts` (PowerShell: `New-Item -ItemType Directory -Force scripts`).

- [ ] **Step 2: Create the smoke helper**

Create `scripts/qt_smoke.py`:

```python
"""Headless smoke test for the Qt GUI.

Launches ``PortalFrameQtApp``, schedules a close after ``--seconds`` (default
2.5 s), and exits non-zero if any of these occur:

- An exception escapes the Qt event loop.
- Qt prints anything matching /traceback|qfatal|segfault/i to stderr.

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
```

- [ ] **Step 3: Run the smoke test**

Run: `python scripts/qt_smoke.py`

Expected output: window opens for ~2.5 seconds, then closes, then `[qt_smoke] OK` is printed. Exit code 0.

If you see a `vtkOutputWindow` modal popup or a black flash, that's normal — VTK on Windows occasionally prints initialisation messages to a debug window. As long as the script exits 0 and prints `OK`, it's fine.

**If it fails:** the most common cause is a missing VTK Qt plugin. Try `pip install --force-reinstall pyvistaqt` and re-run. If still failing, capture the traceback and investigate — do not move on.

- [ ] **Step 4: Commit**

```bash
git add scripts/qt_smoke.py
git commit -m "test(qt-m0): add scripts/qt_smoke.py headless launch gate"
```

---

### Task 7: Add a pytest-qt sanity test

Bare-minimum check that pytest-qt is wired up correctly so M1+ can lean on it. One test, one assertion.

**Files:**
- Create: `tests/test_gui_qt_skeleton.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_skeleton.py`:

```python
"""Smoke tests for the Qt GUI skeleton.

These tests run under pytest-qt. They MUST stay light — heavier UI
testing is deferred to per-tab tests in later milestones.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.app import PortalFrameQtApp, TAB_NAMES


@pytest.mark.usefixtures("qtbot")
def test_window_constructs_and_has_expected_tabs(qtbot):
    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.tabs.count() == len(TAB_NAMES)
    for i, expected in enumerate(TAB_NAMES):
        assert window.tabs.tabText(i) == expected

    assert window.statusBar().currentMessage() == "Ready"


@pytest.mark.usefixtures("qtbot")
def test_canvas_is_attached_and_uses_parallel_projection(qtbot):
    window = PortalFrameQtApp()
    qtbot.addWidget(window)

    assert window.plotter is not None
    # parallel projection is the M0 requirement — 2D view of XY plane
    assert window.plotter.camera.GetParallelProjection() == 1
```

- [ ] **Step 2: Run test to verify it passes**

Run: `python -m pytest tests/test_gui_qt_skeleton.py -v`

Expected: `2 passed`. No `XFAIL`, no `XPASS`, no errors.

If pytest-qt complains about no display (`Could not connect to display` on a CI box), this is normal locally because Windows has a display server. If you're SSH-ing in, set `QT_QPA_PLATFORM=offscreen` and re-run.

- [ ] **Step 3: Run the full backend suite to confirm no regressions**

Run: `python -m pytest tests/ -q`

Expected: original 244 tests still pass + 2 new passes = 246 passed total.

- [ ] **Step 4: Commit**

```bash
git add tests/test_gui_qt_skeleton.py
git commit -m "test(qt-m0): pytest-qt sanity tests for QMainWindow skeleton"
```

---

### Task 8: Verify the Tk app still launches (parity gate)

The whole point of "parallel build" is that the Tk app must keep working. Verify this before declaring M0 done.

- [ ] **Step 1: Launch the existing Tk app**

Run (PowerShell):

```powershell
$proc = Start-Process -FilePath "python" `
    -ArgumentList "-m","portal_frame.run_gui" `
    -RedirectStandardError "tk_launch.log" `
    -PassThru
Start-Sleep -Seconds 3
$alive = -not $proc.HasExited
Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
Write-Host "Tk alive after 3s: $alive"
Get-Content tk_launch.log
```

Expected: `Tk alive after 3s: True`. Log file is empty OR contains nothing matching `Traceback`. If a Traceback appears, M0 has broken the Tk app and must be debugged before continuing — but since M0 doesn't touch any `gui/` file, this should not happen.

- [ ] **Step 2: Clean up the log**

Run: `Remove-Item tk_launch.log -ErrorAction SilentlyContinue` (or `rm` on bash).

- [ ] **Step 3: Re-run Qt smoke as final gate**

Run: `python scripts/qt_smoke.py`

Expected: `[qt_smoke] OK`, exit code 0.

- [ ] **Step 4: Confirm no untracked junk files**

Run: `git status`

Expected: working tree clean. Any leftover `.log`, `__pycache__`, or other transient files should be cleaned up or added to `.gitignore` first.

- [ ] **Step 5: Tag the milestone (optional but recommended)**

Run:

```bash
git tag -a qt-m0-complete -m "Qt UI Foundation M0: skeleton complete"
```

This provides a rollback anchor before M1 work begins. (Tags are local until pushed; do not push without an explicit user ask.)

---

## Acceptance criteria for M0

All of these must be true before declaring M0 done and starting M1's plan:

1. `pip install -e ".[dev]"` succeeds on a fresh checkout.
2. `python scripts/qt_smoke.py` exits 0 with `[qt_smoke] OK`.
3. `python -m pytest tests/ -q` reports the original 244 backend tests + 2 new Qt tests = **246 passed**, 0 failures.
4. `python -m portal_frame.run_gui` (the Tk app) still launches and runs as before — no Traceback in stderr.
5. `python -m portal_frame.run_gui_qt` opens a window with: a tab bar containing **Frame / Wind / Earthquake / Crane / Combos** (all empty), a dark canvas area on the right, a "Ready" status bar, and a File→Quit menu.
6. All commits from this plan are on `feature/qt-ui-foundation`. No commits made to `main`.
7. No file under `portal_frame/gui/` has been modified (verify with `git diff main -- portal_frame/gui/` → empty).

## What M0 does NOT include

- Any widget inside any tab (just empty placeholders).
- Any frame geometry rendering on the canvas (it's blank).
- Any orchestration lift (`analysis_runner` etc. remain `app`-coupled under `gui/`; the lift is its own milestone).
- Any `theme.py`, `widgets.py`, `persistence.py` under `gui_qt/` (M1+).
- PyInstaller spec changes (M7).

## Out-of-band tasks for the user

Two small jobs the user said to do *as part of this push* but separate from the M0 plan above:

1. **Update `cad3d/CLAUDE.md`** to note the Qt UI direction (user explicitly limited cad3d work to this file only). One-line edit; do as a single commit on `cad3d`'s repo, not this one.
2. **Decide v1 PyInstaller exclusions list** — defer to M7; no action needed now.
