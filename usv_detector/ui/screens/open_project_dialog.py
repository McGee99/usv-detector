"""Project Loader / Open Project dialog (ARCHITECTURE-5.md Section 7,
"Screen 1: Home / Project Manager" — minimal version: browse to a project
folder and open it. The fuller tile-based recent-projects view is Slice 5
polish; this dialog covers the Slice 2 requirement of "Project Loader /
Open Project dialog.")
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from usv_detector.core.database import Database
from usv_detector.core.errors import CoreError
from usv_detector.core.project import open_project
from usv_detector.domain.entities import Project


class OpenProjectDialog(QDialog):
    """Prompts for a project folder, validates it, and opens it.

    On acceptance, ``result_project`` and ``result_database`` are set;
    the caller (``ui.app.main``) is responsible for closing
    ``result_database`` when the application exits.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Open USV Detector Project")
        self.setMinimumWidth(420)

        self.result_project: Project | None = None
        self.result_database: Database | None = None
        self.result_path: Path | None = None

        self._path_edit = QLineEdit(self)
        self._path_edit.setPlaceholderText("Path to project folder...")
        browse_button = QPushButton("Browse...", self)
        browse_button.clicked.connect(self._on_browse)

        path_row = QHBoxLayout()
        path_row.addWidget(self._path_edit)
        path_row.addWidget(browse_button)

        self._error_label = QLabel("", self)
        self._error_label.setStyleSheet("color: #c0392b;")
        self._error_label.setWordWrap(True)

        open_button = QPushButton("Open", self)
        open_button.setDefault(True)
        open_button.clicked.connect(self._on_open)
        cancel_button = QPushButton("Cancel", self)
        cancel_button.clicked.connect(self.reject)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(cancel_button)
        button_row.addWidget(open_button)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select a USV Detector project folder:", self))
        layout.addLayout(path_row)
        layout.addWidget(self._error_label)
        layout.addStretch(1)
        layout.addLayout(button_row)

    def _on_browse(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Select Project Folder")
        if directory:
            self._path_edit.setText(directory)

    def _on_open(self) -> None:
        path_text = self._path_edit.text().strip()
        if not path_text:
            self._error_label.setText("Please choose a project folder.")
            return

        try:
            project, database = open_project(Path(path_text))
        except CoreError as exc:
            self._error_label.setText(str(exc))
            return

        self.result_project = project
        self.result_database = database
        self.result_path = Path(path_text)
        self.accept()

    @staticmethod
    def prompt(parent: QWidget | None = None) -> tuple[Project | None, Database | None]:
        """Convenience helper: show the dialog and return ``(project,
        database)``, or ``(None, None)`` if the user cancelled."""
        dialog = OpenProjectDialog(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.result_project, dialog.result_database
        return None, None
