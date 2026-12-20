"""Pure dataclass entities for the USV Detector domain model.

Per ARCHITECTURE-5.md Section 2 ("Data Model") and Section 4 ("Module
Layout"): this module has zero third-party or I/O dependencies. It knows
nothing about SQLite, files, Qt, or JSON serialization mechanics — those
concerns live in ``core/``. Every field mirrors the tables described in the
architecture spec exactly; ``__post_init__`` validation is limited to
invariants that are true by definition of the entity (e.g. an end time
after a start time), not workflow/business rules.

All JSON-shaped fields (``*_json`` in the spec) are typed as
``Mapping[str, Any]`` (read-only view) to signal that callers should treat
them as data, not mutate them in place; construct a new entity instead.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from usv_detector.domain.enums import (
    AcceptState,
    AudioMode,
    CallSetProducerType,
    CallSetStatus,
    JobStatus,
    JobType,
    ModelStatus,
    ModelType,
    RecordingStatus,
    ReviewActionSource,
    ReviewActionType,
    TriggeredBy,
)
from usv_detector.domain.errors import InvariantViolation

# A frozen, empty mapping usable as a safe default for ``*_json`` fields
# without the mutable-default-argument pitfall.
_EMPTY_JSON: Mapping[str, Any] = {}


@dataclass(slots=True)
class Project:
    """The top-level container. One folder on disk per Project.

    ``audio_mode`` is fixed at creation and determines whether
    ``Recording.file_path`` values are interpreted as absolute or relative
    to the project folder.
    """

    id: UUID
    name: str
    audio_mode: AudioMode
    created_at: datetime
    modified_at: datetime
    description: str | None = None


@dataclass(slots=True)
class Recording:
    """A single imported audio file.

    ``sha256`` is computed at import time and re-verified on every load;
    a mismatch (or a missing file) drives ``status`` to ``CORRUPT`` /
    ``MISSING`` respectively rather than failing silently.
    """

    id: UUID
    project_id: UUID
    filename: str
    file_path: str
    sha256: str
    sample_rate: int
    duration_s: float
    channel_count: int
    imported_at: datetime
    status: RecordingStatus

    def __post_init__(self) -> None:
        if self.sample_rate <= 0:
            raise InvariantViolation("sample_rate must be positive")
        if self.duration_s < 0:
            raise InvariantViolation("duration_s must be non-negative")
        if self.channel_count <= 0:
            raise InvariantViolation("channel_count must be positive")


@dataclass(slots=True)
class CallSet:
    """A collection of Calls produced by one operation on one Recording.

    ``parent_id`` is null only for a detection-root CallSet; every derived
    CallSet (hand-scored in place is the exception — see
    ARCHITECTURE-5.md Section 5, Step 4/5) points back to its parent,
    making the full lineage chain traceable end to end.
    """

    id: UUID
    recording_id: UUID
    producer_type: CallSetProducerType
    status: CallSetStatus
    created_at: datetime
    modified_at: datetime
    parent_id: UUID | None = None
    model_id: UUID | None = None
    job_run_id: UUID | None = None
    call_count: int = 0

    def __post_init__(self) -> None:
        if self.call_count < 0:
            raise InvariantViolation("call_count must be non-negative")


@dataclass(slots=True)
class Call:
    """A single detected (or hand-drawn) vocalization event.

    ``score`` is ``None`` for hand-drawn calls (no model confidence exists).
    Time and frequency bounds must be non-degenerate: end strictly after
    start, max strictly above min.
    """

    id: UUID
    callset_id: UUID
    time_start_s: float
    time_end_s: float
    freq_min_hz: float
    freq_max_hz: float
    accept_state: AcceptState
    created_at: datetime
    modified_at: datetime
    score: float | None = None
    label: str | None = None
    slope: float | None = None
    sinuosity: float | None = None
    power_db: float | None = None
    tonality: float | None = None

    def __post_init__(self) -> None:
        if self.time_end_s <= self.time_start_s:
            raise InvariantViolation("time_end_s must be greater than time_start_s")
        if self.freq_max_hz <= self.freq_min_hz:
            raise InvariantViolation("freq_max_hz must be greater than freq_min_hz")
        if self.score is not None and not (0.0 <= self.score <= 1.0):
            raise InvariantViolation("score must be within [0.0, 1.0]")


@dataclass(frozen=True, slots=True)
class Snapshot:
    """A committed full-state capture of a CallSet, written on every save.

    Snapshots are the anchor point for state reconstruction and the
    boundary between committed and uncommitted work (see
    ARCHITECTURE-5.md Section 2, "Snapshot"). Immutable once created —
    a new Snapshot is written on the next commit, never mutated in place.
    ``call_states`` mirrors the spec's ``state_json``: a full array of
    per-Call state at commit time, stored here as a tuple of mappings so
    the frozen dataclass's immutability isn't undermined by a mutable list.
    """

    id: UUID
    callset_id: UUID
    created_at: datetime
    call_states: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ReviewAction:
    """An immutable audit-trail entry for one manual (or denoiser) edit.

    ReviewActions are never deleted; they form the undo chain. A ``None``
    ``snapshot_id`` means the action is in the uncommitted tail — state
    reconstruction loads the nearest Snapshot's ``call_states`` and then
    replays actions where ``snapshot_id is None`` (see
    ARCHITECTURE-5.md Section 2, "ReviewAction").
    """

    id: UUID
    call_id: UUID
    callset_id: UUID
    action: ReviewActionType
    actor: str
    source: ReviewActionSource
    previous_state: Mapping[str, Any]
    new_state: Mapping[str, Any]
    timestamp: datetime
    snapshot_id: UUID | None = None


@dataclass(slots=True)
class JobRunRefs:
    """Locked, standardized reference schema for a JobRun's inputs/outputs.

    Mirrors the JSON shape fixed in ARCHITECTURE-5.md Section 2
    ("JobRun reference schema (locked, no freeform JSON)"):
    ``{"recording_ids": [...], "callset_ids": [...], "model_ids": [...]}``.
    """

    recording_ids: tuple[UUID, ...] = field(default_factory=tuple)
    callset_ids: tuple[UUID, ...] = field(default_factory=tuple)
    model_ids: tuple[UUID, ...] = field(default_factory=tuple)


@dataclass(slots=True)
class JobRun:
    """A record of a single pipeline operation (detection/denoise/etc.)."""

    id: UUID
    project_id: UUID
    job_type: JobType
    status: JobStatus
    triggered_by: TriggeredBy
    input_refs: JobRunRefs
    output_refs: JobRunRefs
    started_at: datetime
    parameters: Mapping[str, Any] = field(default_factory=lambda: _EMPTY_JSON)
    model_id: UUID | None = None
    error_summary: str | None = None
    completed_at: datetime | None = None


@dataclass(slots=True)
class Model:
    """A versioned ML model artifact (detector or denoiser)."""

    id: UUID
    name: str
    model_type: ModelType
    version: str
    status: ModelStatus
    file_path: str
    sha256: str
    created_at: datetime
    training_data: Mapping[str, Any] = field(default_factory=lambda: _EMPTY_JSON)


@dataclass(slots=True)
class Export:
    """A record of one export operation to disk."""

    id: UUID
    project_id: UUID
    job_run_id: UUID
    source_callset_ids: tuple[UUID, ...]
    file_path: str
    row_count: int
    export_schema_version: str
    created_at: datetime
    filter_criteria: Mapping[str, Any] = field(default_factory=lambda: _EMPTY_JSON)

    def __post_init__(self) -> None:
        if self.row_count < 0:
            raise InvariantViolation("row_count must be non-negative")
