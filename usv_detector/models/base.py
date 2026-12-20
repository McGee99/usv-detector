"""Detector model interface (ARCHITECTURE-5.md Section 4 & Section 6, "Detection Models").

``models/`` depends on ``domain`` and ``audio`` only — never on
``pipeline`` — so that ``pipeline/detection.py`` can depend on ``models``
without creating a circular import (see ``domain/detection.py`` for the
full rationale behind moving ``DetectionBox`` into ``domain``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from uuid import UUID

from usv_detector.audio.spectrogram import SpectrogramResult
from usv_detector.domain.detection import DetectionBox


@dataclass(frozen=True, slots=True)
class DetectionMetadata:
    """Per-chunk, per-channel context passed to a detector alongside its spectrogram.

    ``chunk_start_time_s`` is provided for logging/provenance only —
    detectors are expected to return boxes in **chunk-relative** time
    (i.e. ``spectrogram.times[0]`` corresponds to time 0), not
    recording-absolute time. ``pipeline/detection.py`` is responsible for
    shifting to recording-absolute time before merging across chunks.
    """

    recording_id: UUID
    channel_index: int
    chunk_index: int
    chunk_start_time_s: float
    sample_rate: int


@runtime_checkable
class Detector(Protocol):
    """Structural interface every detector model (classical or neural) implements.

    A detector operates on one channel's spectrogram from one chunk at a
    time; it has no knowledge of chunk boundaries, overlap, or the
    recording as a whole — that orchestration lives entirely in
    ``pipeline/detection.py``, keeping detectors simple, stateless, and
    independently testable.
    """

    @property
    def name(self) -> str:
        """A short, stable identifier for this detector (used in JobRun parameters)."""
        ...

    def detect(
        self, spectrogram: SpectrogramResult, metadata: DetectionMetadata
    ) -> list[DetectionBox]:
        """Return raw, chunk-relative-time detections for one channel's spectrogram.

        Implementations should not filter by a final score threshold or
        merge overlapping detections — that's ``pipeline.postprocess.merge_boxes``'s
        job, applied once across all chunks/channels for a recording.
        """
        ...
