"""SQLite-backed :class:`usv_detector.domain.protocols.RecordingRepository`."""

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
from usv_detector.domain.entities import Recording
from usv_detector.domain.enums import RecordingStatus

_COLUMNS = (
    "id, project_id, filename, file_path, sha256, sample_rate, "
    "duration_s, channel_count, imported_at, status"
)


def _row_to_recording(row: sqlite3.Row) -> Recording:
    return Recording(
        id=text_to_uuid(row["id"]),
        project_id=text_to_uuid(row["project_id"]),
        filename=row["filename"],
        file_path=row["file_path"],
        sha256=row["sha256"],
        sample_rate=row["sample_rate"],
        duration_s=row["duration_s"],
        channel_count=row["channel_count"],
        imported_at=text_to_datetime(row["imported_at"]),
        status=text_to_enum(RecordingStatus, row["status"]),
    )


class SqliteRecordingRepository:
    """Conforms to :class:`usv_detector.domain.protocols.RecordingRepository`."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, recording_id: UUID) -> Recording | None:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM recordings WHERE id = ?;",
                (uuid_to_text(recording_id),),
            )
            row = cur.fetchone()
        return _row_to_recording(row) if row is not None else None

    def add(self, recording: Recording) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO recordings ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(recording.id),
                    uuid_to_text(recording.project_id),
                    recording.filename,
                    recording.file_path,
                    recording.sha256,
                    recording.sample_rate,
                    recording.duration_s,
                    recording.channel_count,
                    datetime_to_text(recording.imported_at),
                    recording.status.value,
                ),
            )

    def update(self, recording: Recording) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE recordings SET filename = ?, file_path = ?, sha256 = ?, "
                "sample_rate = ?, duration_s = ?, channel_count = ?, status = ? "
                "WHERE id = ?;",
                (
                    recording.filename,
                    recording.file_path,
                    recording.sha256,
                    recording.sample_rate,
                    recording.duration_s,
                    recording.channel_count,
                    recording.status.value,
                    uuid_to_text(recording.id),
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"Recording {recording.id} not found")

    def list_for_project(self, project_id: UUID) -> Iterable[Recording]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM recordings WHERE project_id = ? ORDER BY imported_at;",
                (uuid_to_text(project_id),),
            )
            rows = cur.fetchall()
        return [_row_to_recording(row) for row in rows]
