"""Core layer: SQLite persistence, project lifecycle, and repositories.

Depends only on ``usv_detector.domain`` and the standard library (per
ARCHITECTURE-5.md Section 4's dependency rule: no upward dependencies).
"""

from usv_detector.core.database import Database
from usv_detector.core.errors import (
    CoreError,
    IntegrityConstraintError,
    MigrationError,
    NotFoundError,
    ProjectAlreadyExistsError,
    ProjectCorruptError,
)
from usv_detector.core.migrations import apply_migrations, current_version
from usv_detector.core.project import (
    APP_VERSION,
    ProjectPaths,
    create_project,
    open_project,
)
from usv_detector.core.repositories import (
    SqliteCallRepository,
    SqliteCallSetRepository,
    SqliteExportRepository,
    SqliteJobRunRepository,
    SqliteModelRepository,
    SqliteProjectRepository,
    SqliteRecordingRepository,
    SqliteReviewActionRepository,
    SqliteSnapshotRepository,
)
from usv_detector.core.schema import CURRENT_SCHEMA_VERSION

__all__ = [
    "APP_VERSION",
    "CURRENT_SCHEMA_VERSION",
    "CoreError",
    "Database",
    "IntegrityConstraintError",
    "MigrationError",
    "NotFoundError",
    "ProjectAlreadyExistsError",
    "ProjectCorruptError",
    "ProjectPaths",
    "SqliteCallRepository",
    "SqliteCallSetRepository",
    "SqliteExportRepository",
    "SqliteJobRunRepository",
    "SqliteModelRepository",
    "SqliteProjectRepository",
    "SqliteRecordingRepository",
    "SqliteReviewActionRepository",
    "SqliteSnapshotRepository",
    "apply_migrations",
    "create_project",
    "current_version",
    "open_project",
]
