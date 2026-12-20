"""End-to-end integration test proving Slice 1's exit criteria.

ARCHITECTURE-5.md Appendix B, Slice 1 exit criteria: "Integration test:
one command proves project creation -> audio import -> database writes ->
CallSet/Call storage -> box merging all work" and "Green integration
test. Foundation proven without any GUI."

This test exercises the full stack (core, audio, models, pipeline)
directly — the same functions ``cli/main.py``'s commands call — without
going through the CLI or touching ``ui/``.

Requires the real ``soundfile`` and ``librosa`` packages to be installed
(they are project dependencies; see ``Appendix A: Technology Stack``).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
import soundfile as sf

from usv_detector.audio.reader import read_metadata
from usv_detector.core.project import create_project
from usv_detector.core.repositories.call_repository import SqliteCallRepository
from usv_detector.core.repositories.callset_repository import SqliteCallSetRepository
from usv_detector.core.repositories.recording_repository import SqliteRecordingRepository
from usv_detector.domain.entities import Recording
from usv_detector.domain.enums import AudioMode, CallSetStatus, JobStatus, RecordingStatus
from usv_detector.models.classical import ClassicalDetector
from usv_detector.pipeline.detection import run_detection

#: Realistic native sample rate for USV-capable recording hardware
#: (Nyquist = 150 kHz, comfortably above the 125 kHz bandpass upper
#: cutoff — see ARCHITECTURE-5.md Section 6's preprocessing pipeline).
_SAMPLE_RATE = 300_000


def _write_synthetic_recording(path: Path, duration_s: float = 3.0) -> None:
    """Write a synthetic WAV with a few short chirps in the rodent USV band.

    Three short (20ms) upward-swept chirps centered near 50-90 kHz,
    against a low-level noise floor — enough signal for the classical
    detector to find real, well-separated calls without depending on any
    specific detector-internal tuning.
    """
    n_samples = int(_SAMPLE_RATE * duration_s)
    t = np.arange(n_samples) / _SAMPLE_RATE
    signal = np.zeros(n_samples, dtype=np.float64)

    for onset_s in (0.3, 1.1, 2.4):
        mask = (t >= onset_s) & (t < onset_s + 0.02)
        local_t = t[mask] - onset_s
        signal[mask] += 0.6 * np.sin(2 * np.pi * (50_000 + 800_000 * local_t) * local_t)

    rng = np.random.RandomState(42)
    signal += 0.01 * rng.randn(n_samples)

    sf.write(str(path), signal, _SAMPLE_RATE, subtype="PCM_16")


def _import_recording(database, project, wav_path: Path, relative_file_path: str) -> Recording:
    metadata = read_metadata(wav_path)
    recording = Recording(
        id=uuid4(),
        project_id=project.id,
        filename=wav_path.name,
        file_path=relative_file_path,
        sha256=metadata.sha256,
        sample_rate=metadata.sample_rate,
        duration_s=metadata.duration_s,
        channel_count=metadata.channel_count,
        imported_at=datetime.now(timezone.utc),
        status=RecordingStatus.AVAILABLE,
    )
    SqliteRecordingRepository(database).add(recording)
    return recording


def test_slice1_end_to_end(tmp_path: Path) -> None:
    """create-project -> import-audio -> detect -> merge -> verify DB rows."""
    project_root = tmp_path / "test_project"

    # --- 1. Project creation ---
    project, database = create_project(
        project_root, name="Integration Test Project", audio_mode=AudioMode.RELATIVE
    )
    try:
        for subdir in ("audio", "exports", "models", "logs"):
            assert (project_root / subdir).is_dir()
        assert (project_root / "project.json").exists()
        assert (project_root / "project.db").exists()

        # --- 2. Audio import ---
        wav_path = project_root / "audio" / "test_rec.wav"
        _write_synthetic_recording(wav_path)

        recording = _import_recording(
            database, project, wav_path, relative_file_path=str(Path("audio") / wav_path.name)
        )

        stored = SqliteRecordingRepository(database).get(recording.id)
        assert stored is not None
        assert stored.channel_count == 1
        assert stored.sample_rate == _SAMPLE_RATE
        assert stored.status == RecordingStatus.AVAILABLE

        # --- 3. Detection (preprocess -> classical detector -> merge_boxes) ---
        model = ClassicalDetector()
        job_result = run_detection(
            database=database,
            project_id=project.id,
            project_root=project_root,
            audio_mode=project.audio_mode,
            recording_ids=[recording.id],
            model=model,
        )

        assert job_result.status == JobStatus.COMPLETE
        assert len(job_result.results) == 1

        recording_result = job_result.results[0]
        assert recording_result.succeeded
        assert recording_result.callset_id is not None
        # Three distinct synthetic chirps -- a broken pipeline would
        # produce exactly zero calls; the exact count depends on the
        # adaptive threshold, so we only assert "found something real".
        assert recording_result.call_count >= 1

        # --- 4. Verify CallSet + Call rows directly in project.db ---
        callset_repo = SqliteCallSetRepository(database)
        call_repo = SqliteCallRepository(database)

        callset = callset_repo.get(recording_result.callset_id)
        assert callset is not None
        assert callset.status == CallSetStatus.COMPLETE
        assert callset.call_count == recording_result.call_count
        assert callset.recording_id == recording.id
        assert callset.parent_id is None  # detection root, per Section 2

        calls = list(call_repo.list_for_callset(callset.id))
        assert len(calls) == callset.call_count

        for call in calls:
            assert 0.0 <= call.time_start_s < call.time_end_s <= stored.duration_s + 1e-6
            assert 20_000.0 <= call.freq_min_hz < call.freq_max_hz <= 125_000.0
            assert call.score is not None
            assert 0.0 <= call.score <= 1.0
    finally:
        database.close()


def test_slice1_handles_missing_recording_non_fatally(tmp_path: Path) -> None:
    """A Recording row whose file never made it to disk must fail that one
    recording without aborting the whole detection batch (Section 9:
    "Failed recordings are logged, batch continues")."""
    project_root = tmp_path / "test_project_missing_file"
    project, database = create_project(
        project_root, name="Failure Test", audio_mode=AudioMode.RELATIVE
    )
    try:
        recording = Recording(
            id=uuid4(),
            project_id=project.id,
            filename="ghost.wav",
            file_path=str(Path("audio") / "ghost.wav"),  # intentionally never written
            sha256="0" * 64,
            sample_rate=250_000,
            duration_s=1.0,
            channel_count=1,
            imported_at=datetime.now(timezone.utc),
            status=RecordingStatus.AVAILABLE,
        )
        SqliteRecordingRepository(database).add(recording)

        result = run_detection(
            database=database,
            project_id=project.id,
            project_root=project_root,
            audio_mode=project.audio_mode,
            recording_ids=[recording.id],
            model=ClassicalDetector(),
        )

        # The only recording in the batch failed, so the overall JobRun
        # is marked failed -- but critically, run_detection did not raise.
        assert result.status == JobStatus.FAILED
        assert len(result.results) == 1
        assert not result.results[0].succeeded
        assert result.results[0].error_summary is not None
        assert result.results[0].callset_id is None
    finally:
        database.close()


def test_slice1_multi_recording_batch_continues_after_one_failure(tmp_path: Path) -> None:
    """One bad recording in a multi-recording batch must not prevent the
    good recordings from completing successfully."""
    project_root = tmp_path / "test_project_mixed_batch"
    project, database = create_project(
        project_root, name="Mixed Batch Test", audio_mode=AudioMode.RELATIVE
    )
    try:
        good_wav = project_root / "audio" / "good.wav"
        _write_synthetic_recording(good_wav, duration_s=2.0)
        good_recording = _import_recording(
            database, project, good_wav, relative_file_path=str(Path("audio") / good_wav.name)
        )

        bad_recording = Recording(
            id=uuid4(),
            project_id=project.id,
            filename="missing.wav",
            file_path=str(Path("audio") / "missing.wav"),
            sha256="1" * 64,
            sample_rate=250_000,
            duration_s=1.0,
            channel_count=1,
            imported_at=datetime.now(timezone.utc),
            status=RecordingStatus.AVAILABLE,
        )
        SqliteRecordingRepository(database).add(bad_recording)

        result = run_detection(
            database=database,
            project_id=project.id,
            project_root=project_root,
            audio_mode=project.audio_mode,
            recording_ids=[good_recording.id, bad_recording.id],
            model=ClassicalDetector(),
        )

        # Mixed outcome -> overall status is complete (not every recording
        # failed), and each individual result reflects its own outcome.
        assert result.status == JobStatus.COMPLETE
        by_id = {r.recording_id: r for r in result.results}
        assert by_id[good_recording.id].succeeded
        assert by_id[good_recording.id].callset_id is not None
        assert not by_id[bad_recording.id].succeeded
        assert by_id[bad_recording.id].callset_id is None
    finally:
        database.close()
