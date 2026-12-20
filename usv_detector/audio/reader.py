"""Audio metadata reading and chunked streaming.

Two entry points:

- :func:`read_metadata` — sample rate, duration, channel count, SHA256, for
  the Recording row written at import time (ARCHITECTURE-5.md Section 5,
  Step 2).
- :func:`iter_chunks` — streams a WAV file in bounded-size, overlapping
  chunks via ``soundfile.blocks()`` so RAM use stays flat regardless of
  recording length (Section 6: "Chunked streaming (soundfile.blocks(),
  1-3s chunks, 200ms overlap)").
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import soundfile as sf

from usv_detector.audio.errors import AudioCorruptError
from usv_detector.audio.validator import compute_sha256, validate_audio_file

DEFAULT_CHUNK_SECONDS = 2.0
DEFAULT_OVERLAP_SECONDS = 0.2


@dataclass(frozen=True, slots=True)
class AudioMetadata:
    """Metadata read at import time; mirrors ``domain.entities.Recording``'s
    audio-derived fields."""

    sample_rate: int
    duration_s: float
    channel_count: int
    frame_count: int
    sha256: str


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """One streamed block of audio samples.

    ``samples`` has shape ``(n_frames, n_channels)`` — always 2D, even for
    mono, so downstream per-channel processing (Section 6: "processed
    per-channel") has a uniform shape to index.
    """

    samples: npt.NDArray[np.float64]
    sample_rate: int
    start_sample: int
    start_time_s: float

    @property
    def channel_count(self) -> int:
        return self.samples.shape[1]

    @property
    def frame_count(self) -> int:
        return self.samples.shape[0]


def read_metadata(path: Path) -> AudioMetadata:
    """Read sample rate, duration, channel count, and SHA256 for ``path``.

    Raises :class:`AudioNotFoundError` / :class:`AudioCorruptError` per
    :func:`usv_detector.audio.validator.validate_audio_file`.
    """
    validate_audio_file(path)
    try:
        with sf.SoundFile(str(path)) as handle:
            sample_rate = int(handle.samplerate)
            frame_count = int(handle.frames)
            channel_count = int(handle.channels)
    except sf.LibsndfileError as exc:
        raise AudioCorruptError(f"Audio file could not be read: {path} ({exc})") from exc

    duration_s = frame_count / sample_rate
    checksum = compute_sha256(path)

    return AudioMetadata(
        sample_rate=sample_rate,
        duration_s=duration_s,
        channel_count=channel_count,
        frame_count=frame_count,
        sha256=checksum,
    )


def iter_chunks(
    path: Path,
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS,
    overlap_seconds: float = DEFAULT_OVERLAP_SECONDS,
) -> Iterator[AudioChunk]:
    """Stream ``path`` as overlapping chunks of ~``chunk_seconds`` length.

    Each yielded chunk overlaps the previous one by ``overlap_seconds`` of
    audio (default 200ms) so that windowed operations downstream (bandpass
    filtering, STFT) don't lose energy at chunk boundaries; the caller is
    responsible for discarding/blending the overlapped region once those
    operations are applied.

    Raises :class:`AudioNotFoundError` / :class:`AudioCorruptError` before
    streaming begins.
    """
    if chunk_seconds <= 0:
        raise ValueError("chunk_seconds must be positive")
    if overlap_seconds < 0:
        raise ValueError("overlap_seconds must be non-negative")
    if overlap_seconds >= chunk_seconds:
        raise ValueError("overlap_seconds must be smaller than chunk_seconds")

    validate_audio_file(path)

    with sf.SoundFile(str(path)) as probe:
        sample_rate = int(probe.samplerate)

    block_frames = max(1, round(chunk_seconds * sample_rate))
    overlap_frames = round(overlap_seconds * sample_rate)
    step_frames = block_frames - overlap_frames

    start_sample = 0
    try:
        for block in sf.blocks(
            str(path),
            blocksize=block_frames,
            overlap=overlap_frames,
            dtype="float64",
            always_2d=True,
        ):
            samples: npt.NDArray[np.float64] = np.asarray(block, dtype=np.float64)
            yield AudioChunk(
                samples=samples,
                sample_rate=sample_rate,
                start_sample=start_sample,
                start_time_s=start_sample / sample_rate,
            )
            start_sample += step_frames
    except sf.LibsndfileError as exc:
        raise AudioCorruptError(f"Audio file could not be streamed: {path} ({exc})") from exc
