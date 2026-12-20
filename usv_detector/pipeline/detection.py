"""Detection pipeline orchestration (ARCHITECTURE-5.md Section 5, Step 3).

    ui/cli -> pipeline -> models + audio -> core

For each recording: audio provides chunked spectrograms with PCEN ->
models runs the detector, returns raw bounding boxes + scores ->
pipeline/postprocess.py merges overlapping boxes and filters by score
threshold -> pipeline creates a new CallSet (producer_type: detection,
parent: null) -> inserts Call rows -> updates JobRun status. Failed
recordings are logged, batch continues (Section 9).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from usv_detector.audio.errors import AudioError
from usv_detector.audio.preprocessing import (
    DEFAULT_CHUNK_SECONDS,
    DEFAULT_OVERLAP_SECONDS,
    preprocess_recording,
)
from usv_detector.core.database import Database
from usv_detector.core.repositories.call_repository import SqliteCallRepository
from usv_detector.core.repositories.callset_repository import SqliteCallSetRepository
from usv_detector.core.repositories.job_run_repository import SqliteJobRunRepository
from usv_detector.core.repositories.recording_repository import (
    SqliteRecordingRepository,
)
from usv_detector.domain.detection import DetectionBox
from usv_detector.domain.entities import Call, CallSet, JobRun, JobRunRefs, Recording
from usv_detector.domain.enums import (
    AcceptState,
    AudioMode,
    CallSetProducerType,
    CallSetStatus,
    JobStatus,
    JobType,
    RecordingStatus,
    TriggeredBy,
)
from usv_detector.models.base import DetectionMetadata, Detector
from usv_detector.pipeline.postprocess import (
    DEFAULT_FREQ_IOU_THRESHOLD,
    DEFAULT_SCORE_THRESHOLD,
    DEFAULT_TIME_IOU_THRESHOLD,
    merge_boxes,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RecordingDetectionResult:
    """Outcome of running detection on a single Recording."""

    recording_id: UUID
    callset_id: UUID | None
    call_count: int
    succeeded: bool
    error_summary: str | None = None


@dataclass(frozen=True, slots=True)
class DetectionJobResult:
    """Outcome of a full detection JobRun across one or more recordings."""

    job_run_id: UUID
    status: JobStatus
    results: tuple[RecordingDetectionResult, ...]

    @property
    def total_calls(self) -> int:
        return sum(r.call_count for r in self.results)

    @property
    def succeeded_recordings(self) -> tuple[RecordingDetectionResult, ...]:
        return tuple(r for r in self.results if r.succeeded)

    @property
    def failed_recordings(self) -> tuple[RecordingDetectionResult, ...]:
        return tuple(r for r in self.results if not r.succeeded)


def _resolve_audio_path(recording: Recording, project_root: Path, audio_mode: AudioMode) -> Path:
    """Resolve ``Recording.file_path`` to an absolute path on disk.

    In ``AudioMode.RELATIVE`` projects, ``file_path`` is stored relative to
    the project root (e.g. ``"audio/rec1.wav"``); in ``AudioMode.ABSOLUTE``
    projects it is already absolute.
    """
    if audio_mode == AudioMode.ABSOLUTE:
        return Path(recording.file_path)
    return project_root / recording.file_path


def run_detection(
    database: Database,
    project_id: UUID,
    project_root: Path,
    audio_mode: AudioMode,
    recording_ids: Sequence[UUID],
    model: Detector,
    *,
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS,
    overlap_seconds: float = DEFAULT_OVERLAP_SECONDS,
    score_threshold: float = DEFAULT_SCORE_THRESHOLD,
    time_iou_threshold: float = DEFAULT_TIME_IOU_THRESHOLD,
    freq_iou_threshold: float = DEFAULT_FREQ_IOU_THRESHOLD,
    model_id: UUID | None = None,
    triggered_by: TriggeredBy = TriggeredBy.HUMAN,
) -> DetectionJobResult:
    """Run detection for each recording in ``recording_ids``, sequentially.

    Creates one JobRun for the whole batch (``queued`` -> ``running`` ->
    ``complete``/``failed``) and, per recording, one CallSet plus its Call
    rows. A failure on one recording (missing/corrupt audio, an
    unavailable Recording status, or any other exception) is logged and
    does **not** stop the batch — "Failed recordings are logged, batch
    continues" (Section 9). The overall JobRun is marked ``failed`` only
    if every recording in the batch failed; otherwise ``complete``.

    This function performs I/O (database writes, audio file reads) and is
    therefore not itself a pure function — the merging step it delegates
    to (``pipeline.postprocess.merge_boxes``) is.
    """
    recording_repo = SqliteRecordingRepository(database)
    callset_repo = SqliteCallSetRepository(database)
    call_repo = SqliteCallRepository(database)
    job_run_repo = SqliteJobRunRepository(database)

    job_run = JobRun(
        id=uuid4(),
        project_id=project_id,
        job_type=JobType.DETECTION,
        status=JobStatus.QUEUED,
        triggered_by=triggered_by,
        input_refs=JobRunRefs(recording_ids=tuple(recording_ids)),
        output_refs=JobRunRefs(),
        started_at=datetime.now(timezone.utc),
        model_id=model_id,
        parameters={
            "model_name": model.name,
            "chunk_seconds": chunk_seconds,
            "overlap_seconds": overlap_seconds,
            "score_threshold": score_threshold,
            "time_iou_threshold": time_iou_threshold,
            "freq_iou_threshold": freq_iou_threshold,
        },
    )
    job_run_repo.add(job_run)

    job_run.status = JobStatus.RUNNING
    job_run_repo.update(job_run)

    results: list[RecordingDetectionResult] = []
    created_callset_ids: list[UUID] = []

    for recording_id in recording_ids:
        recording = recording_repo.get(recording_id)

        if recording is None:
            logger.error("Recording %s not found; skipping", recording_id)
            results.append(
                RecordingDetectionResult(
                    recording_id=recording_id,
                    callset_id=None,
                    call_count=0,
                    succeeded=False,
                    error_summary="Recording not found",
                )
            )
            continue

        if recording.status != RecordingStatus.AVAILABLE:
            logger.warning(
                "Recording %s has status %s; skipping detection",
                recording_id,
                recording.status.value,
            )
            results.append(
                RecordingDetectionResult(
                    recording_id=recording_id,
                    callset_id=None,
                    call_count=0,
                    succeeded=False,
                    error_summary=f"Recording status is '{recording.status.value}', expected 'available'",
                )
            )
            continue

        try:
            result = _detect_one_recording(
                callset_repo=callset_repo,
                call_repo=call_repo,
                recording=recording,
                project_root=project_root,
                audio_mode=audio_mode,
                model=model,
                job_run_id=job_run.id,
                model_id=model_id,
                chunk_seconds=chunk_seconds,
                overlap_seconds=overlap_seconds,
                score_threshold=score_threshold,
                time_iou_threshold=time_iou_threshold,
                freq_iou_threshold=freq_iou_threshold,
            )
        except Exception as exc:  # non-fatal per-recording: log, continue batch
            logger.exception("Detection failed for recording %s", recording_id)
            result = RecordingDetectionResult(
                recording_id=recording_id,
                callset_id=None,
                call_count=0,
                succeeded=False,
                error_summary=str(exc),
            )

        results.append(result)
        if result.callset_id is not None:
            created_callset_ids.append(result.callset_id)

    all_failed = all(not r.succeeded for r in results) if results else True
    final_status = JobStatus.FAILED if all_failed else JobStatus.COMPLETE

    job_run.status = final_status
    job_run.output_refs = JobRunRefs(callset_ids=tuple(created_callset_ids))
    job_run.completed_at = datetime.now(timezone.utc)
    if final_status == JobStatus.FAILED:
        job_run.error_summary = "All recordings failed detection"
    job_run_repo.update(job_run)

    return DetectionJobResult(job_run_id=job_run.id, status=final_status, results=tuple(results))


def _detect_one_recording(
    *,
    callset_repo: SqliteCallSetRepository,
    call_repo: SqliteCallRepository,
    recording: Recording,
    project_root: Path,
    audio_mode: AudioMode,
    model: Detector,
    job_run_id: UUID,
    model_id: UUID | None,
    chunk_seconds: float,
    overlap_seconds: float,
    score_threshold: float,
    time_iou_threshold: float,
    freq_iou_threshold: float,
) -> RecordingDetectionResult:
    """Run the full detect -> merge -> persist flow for one Recording.

    Raises on any audio or unexpected error; the caller (``run_detection``)
    catches and converts that into a failed :class:`RecordingDetectionResult`
    so one bad recording never aborts the batch.
    """
    now = datetime.now(timezone.utc)
    callset = CallSet(
        id=uuid4(),
        recording_id=recording.id,
        producer_type=CallSetProducerType.DETECTION,
        status=CallSetStatus.WORKING,
        created_at=now,
        modified_at=now,
        parent_id=None,
        model_id=model_id,
        job_run_id=job_run_id,
    )
    callset_repo.add(callset)

    audio_path = _resolve_audio_path(recording, project_root, audio_mode)

    try:
        absolute_boxes = _collect_detections(audio_path, recording.id, model, chunk_seconds, overlap_seconds)
    except AudioError:
        callset.status = CallSetStatus.FAILED
        callset.modified_at = datetime.now(timezone.utc)
        callset_repo.update(callset)
        raise

    merged_boxes = merge_boxes(
        absolute_boxes,
        score_threshold=score_threshold,
        time_iou_threshold=time_iou_threshold,
        freq_iou_threshold=freq_iou_threshold,
        audio_duration_s=recording.duration_s,
    )

    call_time = datetime.now(timezone.utc)
    calls = [
        Call(
            id=uuid4(),
            callset_id=callset.id,
            time_start_s=box.time_start_s,
            time_end_s=box.time_end_s,
            freq_min_hz=box.freq_min_hz,
            freq_max_hz=box.freq_max_hz,
            score=box.score,
            accept_state=AcceptState.UNREVIEWED,
            label=box.label,
            created_at=call_time,
            modified_at=call_time,
        )
        for box in merged_boxes
    ]
    if calls:
        call_repo.add_many(calls)

    callset.status = CallSetStatus.COMPLETE
    callset.call_count = len(calls)
    callset.modified_at = datetime.now(timezone.utc)
    callset_repo.update(callset)

    return RecordingDetectionResult(
        recording_id=recording.id,
        callset_id=callset.id,
        call_count=len(calls),
        succeeded=True,
    )


def _collect_detections(
    audio_path: Path,
    recording_id: UUID,
    model: Detector,
    chunk_seconds: float,
    overlap_seconds: float,
) -> list[DetectionBox]:
    """Stream ``audio_path``, run ``model`` on every chunk/channel, and
    return all raw detections shifted to recording-absolute time.

    All channels' detections are pooled together before merging: the
    ``Call`` schema has no per-channel field, so a call that shows up on
    multiple channels is expected to be reconciled by
    ``merge_boxes`` (identical or near-identical time/frequency boxes
    across channels merge into one), not tracked separately.
    """
    absolute_boxes: list[DetectionBox] = []
    for chunk in preprocess_recording(
        audio_path, chunk_seconds=chunk_seconds, overlap_seconds=overlap_seconds
    ):
        for channel_index, spectrogram in enumerate(chunk.channel_spectrograms):
            metadata = DetectionMetadata(
                recording_id=recording_id,
                channel_index=channel_index,
                chunk_index=chunk.chunk_index,
                chunk_start_time_s=chunk.start_time_s,
                sample_rate=chunk.sample_rate,
            )
            for box in model.detect(spectrogram, metadata):
                absolute_boxes.append(
                    DetectionBox(
                        time_start_s=box.time_start_s + chunk.start_time_s,
                        time_end_s=box.time_end_s + chunk.start_time_s,
                        freq_min_hz=box.freq_min_hz,
                        freq_max_hz=box.freq_max_hz,
                        score=box.score,
                        label=box.label,
                    )
                )
    return absolute_boxes
