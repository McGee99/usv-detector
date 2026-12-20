"""Project folder lifecycle: creation and opening.

Implements ARCHITECTURE-5.md Section 5, Step 1 ("Project Creation") and
the on-disk layout from Section 1/3: each project is a folder containing
``project.json`` (manifest), ``project.db`` (SQLite), and ``audio/``,
``exports/``, ``models/``, ``logs/`` subdirectories.

The manifest is immutable after creation (chmod read-only) — everything
that can change over a project's life (name edits, audio-mode is fixed
anyway, description) lives in ``project.db`` instead, per Section 3:
"Manifest is read-only after creation. All mutable state lives in
project.db."
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from usv_detector.core.database import Database
from usv_detector.core.errors import ProjectAlreadyExistsError, ProjectCorruptError
from usv_detector.core.migrations import apply_migrations
from usv_detector.core.repositories.project_repository import SqliteProjectRepository
from usv_detector.core.schema import CURRENT_SCHEMA_VERSION
from usv_detector.core.serialization import datetime_to_text, text_to_uuid, uuid_to_text
from usv_detector.domain.entities import Project
from usv_detector.domain.enums import AudioMode

#: Application version stamped into every manifest's ``usv_detector_version``.
APP_VERSION = "1.0.0"

MANIFEST_FILENAME = "project.json"
DATABASE_FILENAME = "project.db"

_REQUIRED_MANIFEST_FIELDS = frozenset(
    {
        "usv_detector_version",
        "project_id",
        "name",
        "audio_mode",
        "created_at",
        "schema_version",
    }
)


@dataclass(frozen=True, slots=True)
class ProjectPaths:
    """All well-known paths inside a project folder."""

    root: Path
    manifest: Path
    database: Path
    audio_dir: Path
    exports_dir: Path
    models_dir: Path
    logs_dir: Path

    @classmethod
    def for_root(cls, root: Path) -> ProjectPaths:
        return cls(
            root=root,
            manifest=root / MANIFEST_FILENAME,
            database=root / DATABASE_FILENAME,
            audio_dir=root / "audio",
            exports_dir=root / "exports",
            models_dir=root / "models",
            logs_dir=root / "logs",
        )


def create_project(
    root: Path,
    name: str,
    audio_mode: AudioMode,
    description: str | None = None,
) -> tuple[Project, Database]:
    """Create a new project folder, database, and manifest at ``root``.

    Raises :class:`ProjectAlreadyExistsError` if ``root`` already contains
    a ``project.json``. The caller owns the returned :class:`Database` and
    is responsible for closing it (or using it as a context manager).
    """
    paths = ProjectPaths.for_root(root)
    if paths.manifest.exists():
        raise ProjectAlreadyExistsError(f"A project already exists at {root}")

    paths.root.mkdir(parents=True, exist_ok=True)
    for directory in (paths.audio_dir, paths.exports_dir, paths.models_dir, paths.logs_dir):
        directory.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    project = Project(
        id=uuid4(),
        name=name,
        description=description,
        audio_mode=audio_mode,
        created_at=now,
        modified_at=now,
    )

    database = Database.connect(paths.database)
    try:
        apply_migrations(database)
        SqliteProjectRepository(database).add(project)
    except Exception:
        database.close()
        raise

    _write_manifest(paths.manifest, project)
    return project, database


def open_project(root: Path) -> tuple[Project, Database]:
    """Open an existing project folder at ``root``.

    Applies any pending schema migrations before use. Raises
    :class:`ProjectCorruptError` if the manifest or database is missing,
    unreadable, or if the manifest's ``project_id`` has no corresponding
    row in ``project.db``.
    """
    paths = ProjectPaths.for_root(root)
    if not paths.manifest.exists():
        raise ProjectCorruptError(f"No {MANIFEST_FILENAME} found at {root}")
    if not paths.database.exists():
        raise ProjectCorruptError(f"No {DATABASE_FILENAME} found at {root}")

    manifest = _read_manifest(paths.manifest)
    project_id = text_to_uuid(manifest["project_id"])

    database = Database.connect(paths.database)
    try:
        apply_migrations(database)
        project = SqliteProjectRepository(database).get(project_id)
    except Exception:
        database.close()
        raise

    if project is None:
        database.close()
        raise ProjectCorruptError(
            f"Manifest project_id {project_id} has no matching row in {paths.database}"
        )
    return project, database


def _write_manifest(manifest_path: Path, project: Project) -> None:
    payload: dict[str, Any] = {
        "usv_detector_version": APP_VERSION,
        "project_id": uuid_to_text(project.id),
        "name": project.name,
        "audio_mode": project.audio_mode.value,
        "created_at": datetime_to_text(project.created_at),
        "schema_version": str(CURRENT_SCHEMA_VERSION),
    }
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    # Read-only after creation (owner-read only otherwise still writable by
    # owner on POSIX; this signals intent and blocks accidental edits).
    manifest_path.chmod(0o444)


def _read_manifest(manifest_path: Path) -> dict[str, Any]:
    try:
        raw = manifest_path.read_text(encoding="utf-8")
        payload: dict[str, Any] = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectCorruptError(f"Could not read manifest at {manifest_path}: {exc}") from exc

    missing = _REQUIRED_MANIFEST_FIELDS - payload.keys()
    if missing:
        raise ProjectCorruptError(
            f"Manifest at {manifest_path} is missing fields: {sorted(missing)}"
        )
    return payload
