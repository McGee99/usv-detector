"""Minimal PySide6 desktop GUI (ARCHITECTURE-5.md Section 7).

Depends on ``domain``, ``core``, ``audio``, ``review`` and PySide6 only —
never depends on ``models`` or ``pipeline`` directly for browsing/review
("The GUI can open without any trained models present", Section 4).
Detection itself is triggered from the CLI in this slice; the GUI's own
"run detection" affordance is a Slice 5 polish item.

Public entry points:

- :func:`run_app` — launches the application (shows the Open Project
  dialog, then the main window).
- :class:`USVDetectorMainWindow` — the main window, if you want to embed
  or drive it directly (e.g. in tests) rather than going through
  :func:`run_app`.
- :class:`OpenProjectDialog` — the project-loader dialog on its own.
- :class:`SpectrogramCanvas` — the spectrogram + Call-box overlay widget
  on its own, if reused elsewhere.
"""

from usv_detector.ui.app import run_app
from usv_detector.ui.main_window import USVDetectorMainWindow
from usv_detector.ui.screens.open_project_dialog import OpenProjectDialog
from usv_detector.ui.widgets.spectrogram_canvas import SpectrogramCanvas

__all__ = [
    "OpenProjectDialog",
    "SpectrogramCanvas",
    "USVDetectorMainWindow",
    "run_app",
]
