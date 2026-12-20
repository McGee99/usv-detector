"""GUI application entry point.

Per ARCHITECTURE-5.md Section 4's dependency rule ("The GUI can open
without any trained models present"), this only imports ``core`` (for
project open/close) and ``ui`` itself — no direct pipeline/model
dependency is required just to browse and review existing CallSets.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtWidgets import QApplication, QDialog

from usv_detector.ui.main_window import USVDetectorMainWindow
from usv_detector.ui.screens.open_project_dialog import OpenProjectDialog


def run_app(argv: Sequence[str] | None = None) -> int:
    app = QApplication(list(argv) if argv is not None else sys.argv)
    app.setApplicationName("USV Detector")
    app.setOrganizationName("Shansky Lab")

    dialog = OpenProjectDialog()
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return 0
    if dialog.result_project is None or dialog.result_database is None:
        return 0

    project = dialog.result_project
    database = dialog.result_database
    project_root = dialog.result_path if dialog.result_path is not None else Path.cwd()

    window = USVDetectorMainWindow(database=database, project=project, project_root=project_root)
    window.show()

    exit_code = app.exec()
    database.close()
    return exit_code


if __name__ == "__main__":
    sys.exit(run_app())
