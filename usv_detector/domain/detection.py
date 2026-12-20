"""Raw, pre-persistence detection output.

``DetectionBox`` represents a single time/frequency rectangle plus a
confidence score, before it has been assigned an id or a CallSet. It lives
in the domain layer — a pure dataclass, zero dependencies — rather than in
``pipeline/postprocess.py`` (where it previously lived) specifically so
that both ``models/`` (which produces ``DetectionBox`` instances via
``Detector.detect()``) and ``pipeline/`` (which consumes and merges them
via ``merge_boxes()``) can depend on it without either depending on the
other. Per ARCHITECTURE-5.md Section 4's dependency rule ("No upward
dependencies... no circular imports"), ``models`` sits below ``pipeline``,
so ``models`` cannot import from ``pipeline`` — but both can freely import
from ``domain``.

Distinct from ``domain.entities.Call``: a ``DetectionBox`` is pre-identity,
pre-persistence raw model output that hasn't yet been assigned a
``callset_id`` or turned into a database row.
"""

from __future__ import annotations

from dataclasses import dataclass

from usv_detector.domain.errors import InvariantViolation


@dataclass(frozen=True, slots=True)
class DetectionBox:
    """A single raw detection: a time/frequency rectangle plus a confidence score."""

    time_start_s: float
    time_end_s: float
    freq_min_hz: float
    freq_max_hz: float
    score: float
    label: str | None = None

    def __post_init__(self) -> None:
        if self.time_end_s <= self.time_start_s:
            raise InvariantViolation("time_end_s must be greater than time_start_s")
        if self.freq_max_hz <= self.freq_min_hz:
            raise InvariantViolation("freq_max_hz must be greater than freq_min_hz")
        if not (0.0 <= self.score <= 1.0):
            raise InvariantViolation("score must be within [0.0, 1.0]")
