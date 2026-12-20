"""Enumerations for the USV Detector domain model.

All enums subclass ``str`` in addition to ``Enum`` so that values serialize
naturally to JSON/SQLite in the core layer without the domain layer needing
to know anything about JSON or SQLite (domain stays dependency-free; this
is just a convenience of stdlib ``enum``).
"""

from __future__ import annotations

from enum import Enum


class AudioMode(str, Enum):
    """How a Project resolves Recording file paths."""

    ABSOLUTE = "absolute"
    RELATIVE = "relative"


class RecordingStatus(str, Enum):
    """Current on-disk reachability of a Recording's audio file."""

    AVAILABLE = "available"
    MISSING = "missing"
    CORRUPT = "corrupt"


class CallSetProducerType(str, Enum):
    """What kind of operation produced a CallSet."""

    DETECTION = "detection"
    HAND_SCORED = "hand_scored"
    DENOISED = "denoised"
    LEGACY_IMPORT = "legacy_import"


class CallSetStatus(str, Enum):
    """Lifecycle status of a CallSet.

    Lifecycle: ``working -> partial (interrupted) -> complete -> failed``.
    A CallSet must reach ``complete`` before it can be used as the input to
    a downstream pipeline step (see ARCHITECTURE-5.md Section 2).
    """

    WORKING = "working"
    PARTIAL = "partial"
    COMPLETE = "complete"
    FAILED = "failed"


class AcceptState(str, Enum):
    """Human/denoiser review disposition of a single Call."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNREVIEWED = "unreviewed"


class ReviewActionType(str, Enum):
    """The kind of edit recorded in a ReviewAction."""

    ACCEPT = "accept"
    REJECT = "reject"
    RELABEL = "relabel"
    DRAW = "draw"
    DELETE = "delete"
    MOVE = "move"
    RESIZE = "resize"


class ReviewActionSource(str, Enum):
    """Who/what performed a ReviewAction."""

    HUMAN = "human"
    DENOISER = "denoiser"


class JobType(str, Enum):
    """The kind of pipeline operation a JobRun represents."""

    DETECTION = "detection"
    DENOISING = "denoising"
    EXPORT = "export"
    IMPORT = "import"
    LEGACY_IMPORT = "legacy_import"


class JobStatus(str, Enum):
    """Lifecycle status of a JobRun."""

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class TriggeredBy(str, Enum):
    """What initiated a JobRun."""

    HUMAN = "human"
    SCHEDULER = "scheduler"


class ModelType(str, Enum):
    """The role a Model plays in the pipeline."""

    DETECTOR = "detector"
    DENOISER = "denoiser"


class ModelStatus(str, Enum):
    """Lifecycle status of a Model.

    Lifecycle: ``draft -> validated -> promoted -> deprecated``. Only
    ``promoted`` models may be used in batch operations or set as project
    defaults (see ARCHITECTURE-5.md Section 8).
    """

    DRAFT = "draft"
    VALIDATED = "validated"
    PROMOTED = "promoted"
    DEPRECATED = "deprecated"
