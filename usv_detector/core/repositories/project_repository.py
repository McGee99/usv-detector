"""SQLite-backed :class:`usv_detector.domain.protocols.ProjectRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.errors import NotFoundError
from usv_detector.core.serialization import (
    datetime_to_text,
    text_to_datetime,
    text_to_enum,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import Project
from usv_detector.domain.enums import AudioMode


def _row_to_project(row: sqlite3.Row) -> Project:
    return Project(
        id=text_to_uuid(row["id"]),
        name=row["name"],
        description=row["description"],
        audio_mode=text_to_enum(AudioMode, row["audio_mode"]),
        created_at=text_to_datetime(row["created_at"]),
        modified_at=text_to_datetime(row["modified_at"]),
    )


class SqliteProjectRepository:
    """Conforms to :class:`usv_detector.domain.protocols.ProjectRepository`."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, project_id: UUID) -> Project | None:
        with self._db.cursor() as cur:
            cur.execute(
                "SELECT id, name, description, audio_mode, created_at, modified_at "
                "FROM projects WHERE id = ?;",
                (uuid_to_text(project_id),),
            )
            row = cur.fetchone()
        return _row_to_project(row) if row is not None else None

    def add(self, project: Project) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "INSERT INTO projects "
                "(id, name, description, audio_mode, created_at, modified_at) "
                "VALUES (?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(project.id),
                    project.name,
                    project.description,
                    project.audio_mode.value,
                    datetime_to_text(project.created_at),
                    datetime_to_text(project.modified_at),
                ),
            )

    def update(self, project: Project) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE projects SET name = ?, description = ?, audio_mode = ?, "
                "modified_at = ? WHERE id = ?;",
                (
                    project.name,
                    project.description,
                    project.audio_mode.value,
                    datetime_to_text(project.modified_at),
                    uuid_to_text(project.id),
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"Project {project.id} not found")

    def list_all(self) -> Iterable[Project]:
        with self._db.cursor() as cur:
            cur.execute(
                "SELECT id, name, description, audio_mode, created_at, modified_at "
                "FROM projects ORDER BY created_at;"
            )
            rows = cur.fetchall()
        return [_row_to_project(row) for row in rows]
