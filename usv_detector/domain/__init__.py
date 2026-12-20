"""Domain layer: pure dataclasses, enums, and protocols.

Zero third-party dependencies, zero I/O. Everything else (core, audio,
models, pipeline, review, ui, cli) depends on this layer; this layer
depends on nothing else in the project (ARCHITECTURE-5.md Section 4).
"""

from usv_detector.domain.detection import DetectionBox
from usv_detector.domain.entities import (
    Call,
    CallSet,
    Export,
    JobRun,
    JobRunRefs,
    Model,
    Project,
    Recording,
    ReviewAction,
    Snapshot,
)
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
from usv_detector.domain.errors import DomainError, InvariantViolation
from usv_detector.domain.protocols import (
    CallRepository,
    CallSetRepository,
    ExportRepository,
    JobRunRepository,
    ModelRepository,
    ProjectRepository,
    RecordingRepository,
    ReviewActionRepository,
    SnapshotRepository,
)

__all__ = [
    "AcceptState",
    # enums
    "AudioMode",
    "Call",
    "CallRepository",
    "CallSet",
    "CallSetProducerType",
    "CallSetRepository",
    "CallSetStatus",
    "DetectionBox",
    # errors
    "DomainError",
    "Export",
    "ExportRepository",
    "InvariantViolation",
    "JobRun",
    "JobRunRefs",
    "JobRunRepository",
    "JobStatus",
    "JobType",
    "Model",
    "ModelRepository",
    "ModelStatus",
    "ModelType",
    # entities
    "Project",
    # protocols
    "ProjectRepository",
    "Recording",
    "RecordingRepository",
    "RecordingStatus",
    "ReviewAction",
    "ReviewActionRepository",
    "ReviewActionSource",
    "ReviewActionType",
    "Snapshot",
    "SnapshotRepository",
    "TriggeredBy",
]
