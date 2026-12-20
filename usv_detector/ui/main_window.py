"""Main application window (ARCHITECTURE-5.md Section 7, Screens 3 & 4:
"Project Dashboard" + "Review", minimal Slice-2 version).

Three-screen rule (Section 7): recording list (left) and spectrogram
review canvas (right) live in one window; heavier screens (Model Manager,
Export, full Job Center) are Slice 5 polish, not part of this minimal GUI.
"""

from __future__ import annotations

import getpass
from pathlib import Path
from uuid import UUID

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import QMainWindow, QMessageBox, QSplitter, QWidget

from usv_detector.audio.errors import AudioError
from usv_detector.core.database import Database
from usv_detector.core.repositories.callset_repository import SqliteCallSetRepository
from usv_detector.core.repositories.recording_repository import (
    SqliteRecordingRepository,
)
from usv_detector.domain.entities import CallSet, Project, Recording
from usv_detector.domain.enums import AudioMode, CallSetProducerType, CallSetStatus
from usv_detector.review import (
    NothingToRedoError,
    NothingToUndoError,
    ReviewController,
    ReviewSession,
)
from usv_detector.ui.spectrogram_loader import load_channel_spectrogram
from usv_detector.ui.widgets import RecordingListWidget, SpectrogramCanvas

#: "Working state auto-saved every N seconds" (Section 5, Step 4).
AUTOSAVE_INTERVAL_MS = 15_000


class USVDetectorMainWindow(QMainWindow):
    def __init__(
        self,
        database: Database,
        project: Project,
        project_root: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._database = database
        self._project = project
        self._project_root = project_root

        self._recording_repo = SqliteRecordingRepository(database)
        self._callset_repo = SqliteCallSetRepository(database)
        self._review_controller = ReviewController(database)

        self._session: ReviewSession | None = None
        self._current_recording: Recording | None = None
        self._current_callset: CallSet | None = None

        self.setWindowTitle(f"USV Detector — {project.name}")
        self.resize(1200, 800)

        self._recording_list = RecordingListWidget(self)
        self._canvas = SpectrogramCanvas(self)

        splitter = QSplitter(self)
        splitter.addWidget(self._recording_list)
        splitter.addWidget(self._canvas)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 940])
        self.setCentralWidget(splitter)

        self.statusBar().showMessage("Select a recording to begin review.")

        self._setup_actions()
        self._wire_signals()
        self._reload_recording_list()

        self._autosave_timer = QTimer(self)
        self._autosave_timer.timeout.connect(self._on_autosave_tick)
        self._autosave_timer.start(AUTOSAVE_INTERVAL_MS)

    # --- setup -------------------------------------------------------

    def _setup_actions(self) -> None:
        undo_action = QAction("Undo", self)
        undo_action.setShortcut(QKeySequence("Ctrl+Z"))
        undo_action.triggered.connect(self._on_undo)
        self.addAction(undo_action)

        redo_action = QAction("Redo", self)
        redo_action.setShortcut(QKeySequence("Ctrl+Y"))
        redo_action.triggered.connect(self._on_redo)
        self.addAction(redo_action)

        save_action = QAction("Save", self)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self._on_save)
        self.addAction(save_action)

        self._undo_action = undo_action
        self._redo_action = redo_action
        self._save_action = save_action

    def _wire_signals(self) -> None:
        self._recording_list.recording_selected.connect(self._on_recording_selected)
        self._canvas.call_selected.connect(self._on_call_selected)
        self._canvas.accept_requested.connect(self._on_accept)
        self._canvas.reject_requested.connect(self._on_reject)
        self._canvas.delete_requested.connect(self._on_delete)
        self._canvas.draw_requested.connect(self._on_draw)
        self._canvas.draw_mode_toggled.connect(self._on_draw_mode_toggled)

    def _reload_recording_list(self) -> None:
        recordings = list(self._recording_repo.list_for_project(self._project.id))
        self._recording_list.load(recordings, self._callset_repo)
        if recordings:
            self._recording_list.setCurrentRow(0)

    # --- recording / session selection -------------------------------------------------

    def _select_callset_for_recording(self, recording_id: UUID) -> CallSet | None:
        """Pick the most relevant CallSet to review for a recording: one
        already in progress, else the most recently hand-scored one, else
        the most recent completed detection."""
        callsets = list(self._callset_repo.list_for_recording(recording_id))
        if not callsets:
            return None

        in_progress = [cs for cs in callsets if cs.status == CallSetStatus.WORKING]
        if in_progress:
            return max(in_progress, key=lambda cs: cs.modified_at)

        hand_scored = [cs for cs in callsets if cs.producer_type == CallSetProducerType.HAND_SCORED]
        if hand_scored:
            return max(hand_scored, key=lambda cs: cs.modified_at)

        detections = [cs for cs in callsets if cs.producer_type == CallSetProducerType.DETECTION]
        if detections:
            return max(detections, key=lambda cs: cs.created_at)

        return max(callsets, key=lambda cs: cs.created_at)

    def _resolve_audio_path(self, recording: Recording) -> Path:
        if self._project.audio_mode == AudioMode.ABSOLUTE:
            return Path(recording.file_path)
        return self._project_root / recording.file_path

    def _on_recording_selected(self, recording_id: UUID) -> None:
        if self._session is not None:
            self._review_controller.auto_save(self._session)

        recording = self._recording_repo.get(recording_id)
        if recording is None:
            return
        self._current_recording = recording

        callset = self._select_callset_for_recording(recording_id)
        if callset is None:
            QMessageBox.information(
                self,
                "No detections yet",
                f'"{recording.filename}" has no CallSet yet. Run detection first '
                "(e.g. via `usv-detector detect`).",
            )
            self._session = None
            self._current_callset = None
            self._canvas.set_calls([])
            return

        if self._review_controller.has_unsaved_edits(callset.id):
            choice = QMessageBox.question(
                self,
                "Unsaved edits found",
                "You have unsaved edits for this recording. Resume them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if choice == QMessageBox.StandardButton.No:
                self._review_controller.discard_unsaved_edits(callset.id)

        self._current_callset = callset
        self._session = self._review_controller.open_session(callset.id, actor=_actor_name())
        self._canvas.set_calls(self._session.list_calls())

        audio_path = self._resolve_audio_path(recording)
        try:
            freqs, times, magnitude = load_channel_spectrogram(audio_path)
        except AudioError as exc:
            QMessageBox.warning(self, "Audio error", str(exc))
            return

        self._canvas.set_spectrogram(freqs, times, magnitude)
        self._update_status(f'Loaded "{recording.filename}"')

    def _on_call_selected(self, call_id: object) -> None:
        pass  # reserved for a future call-details panel; selection itself lives in the canvas

    # --- editing actions -------------------------------------------------

    def _on_accept(self, call_id: UUID) -> None:
        if self._session is None:
            return
        self._review_controller.accept(self._session, call_id)
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Accepted")

    def _on_reject(self, call_id: UUID) -> None:
        if self._session is None:
            return
        self._review_controller.reject(self._session, call_id)
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Rejected")

    def _on_delete(self, call_id: UUID) -> None:
        if self._session is None:
            return
        self._review_controller.delete(self._session, call_id)
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Deleted")

    def _on_draw(self, time_start_s: float, time_end_s: float, freq_min_hz: float, freq_max_hz: float) -> None:
        if self._session is None:
            return
        self._review_controller.draw(self._session, time_start_s, time_end_s, freq_min_hz, freq_max_hz)
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Drew new call")

    def _on_draw_mode_toggled(self, enabled: bool) -> None:
        self.statusBar().showMessage(
            "Draw mode ON — drag on the spectrogram to create a box" if enabled else "Draw mode off"
        )

    # --- undo / redo / save -------------------------------------------------

    def _on_undo(self) -> None:
        if self._session is None:
            return
        try:
            self._review_controller.undo(self._session)
        except NothingToUndoError:
            self.statusBar().showMessage("Nothing to undo", 3000)
            return
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Undid last action")

    def _on_redo(self) -> None:
        if self._session is None:
            return
        try:
            self._review_controller.redo(self._session)
        except NothingToRedoError:
            self.statusBar().showMessage("Nothing to redo", 3000)
            return
        self._canvas.set_calls(self._session.list_calls())
        self._update_status("Redid action")

    def _on_save(self) -> None:
        if self._session is None:
            return
        snapshot = self._review_controller.commit(self._session)
        self.statusBar().showMessage(f"Saved snapshot {snapshot.id}", 5000)
        self._reload_recording_list()  # status labels may have changed

    def _on_autosave_tick(self) -> None:
        if self._session is None:
            return
        saved_count = self._review_controller.auto_save(self._session)
        if saved_count:
            self.statusBar().showMessage(f"Auto-saved {saved_count} action(s)", 3000)

    def _update_status(self, message: str) -> None:
        pending = self._session.pending_action_count if self._session is not None else 0
        self.statusBar().showMessage(f"{message} — {pending} uncommitted action(s)")

    # --- lifecycle -------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._session is not None:
            self._review_controller.auto_save(self._session)
        super().closeEvent(event)


def _actor_name() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return "unknown"
