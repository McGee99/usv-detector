"""Recording Selector sidebar (ARCHITECTURE-5.md Section 7, "Screen 3:
Project Dashboard" — "Left panel: recording list with per-recording status
(not started / detection complete / scored / denoised / exported)").
"""

from __future__ import annotations

from uuid import UUID

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from usv_detector.core.repositories.callset_repository import SqliteCallSetRepository
from usv_detector.domain.entities import CallSet, Recording
from usv_detector.domain.enums import (
    CallSetProducerType,
    CallSetStatus,
    RecordingStatus,
)

_RECORDING_ID_ROLE = 32  # first custom Qt.ItemDataRole value


def _status_label(recording: Recording, callsets: list[CallSet]) -> str:
    """A short human-readable status string for one recording's row."""
    if recording.status == RecordingStatus.MISSING:
        return "Missing audio"
    if recording.status == RecordingStatus.CORRUPT:
        return "Corrupt audio"

    if not callsets:
        return "Not started"

    has_denoised = any(cs.producer_type == CallSetProducerType.DENOISED for cs in callsets)
    has_hand_scored = any(cs.producer_type == CallSetProducerType.HAND_SCORED for cs in callsets)
    has_working = any(cs.status == CallSetStatus.WORKING for cs in callsets)
    has_complete_detection = any(
        cs.producer_type == CallSetProducerType.DETECTION and cs.status == CallSetStatus.COMPLETE
        for cs in callsets
    )

    if has_denoised:
        return "Denoised"
    if has_working:
        return "In review"
    if has_hand_scored:
        return "Scored"
    if has_complete_detection:
        return "Detection complete"
    return "Not started"


class RecordingListWidget(QListWidget):
    """Lists a project's recordings with a review-status suffix per row."""

    recording_selected = Signal(object)  # emits UUID

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.currentItemChanged.connect(self._on_current_item_changed)
        self.itemClicked.connect(self._on_item_clicked)

    def load(self, recordings: list[Recording], callset_repo: SqliteCallSetRepository) -> None:
        """Populate the list from ``recordings``, looking up each one's
        CallSets via ``callset_repo`` to compute its status label."""
        self.clear()
        for recording in recordings:
            callsets = list(callset_repo.list_for_recording(recording.id))
            status = _status_label(recording, callsets)
            item = QListWidgetItem(f"{recording.filename}  —  {status}")
            item.setData(_RECORDING_ID_ROLE, str(recording.id))
            self.addItem(item)

    def _on_current_item_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            return
        recording_id_text = current.data(_RECORDING_ID_ROLE)
        if recording_id_text:
            self.recording_selected.emit(UUID(recording_id_text))

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        rec_id = item.data(_RECORDING_ID_ROLE)
        if rec_id is not None:
            self.recording_selected.emit(rec_id)
