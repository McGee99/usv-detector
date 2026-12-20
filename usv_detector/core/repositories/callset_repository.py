"""SQLite-backed :class:`usv_detector.domain.protocols.CallSetRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.errors import NotFoundError
from usv_detector.core.serialization import (
    datetime_to_text,
    optional_text_to_uuid,
    optional_uuid_to_text,
    text_to_datetime,
    text_to_enum,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import CallSet
from usv_detector.domain.enums import CallSetProducerType, CallSetStatus

_COLUMNS = (
    "id, recording_id, producer_type, parent_id, model_id, job_run_id, "
    "status, call_count, created_at, modified_at"
)


def _row_to_callset(row: sqlite3.Row) -> CallSet:
    return CallSet(
        id=text_to_uuid(row["id"]),
        recording_id=text_to_uuid(row["recording_id"]),
        producer_type=text_to_enum(CallSetProducerType, row["producer_type"]),
        parent_id=optional_text_to_uuid(row["parent_id"]),
        model_id=optional_text_to_uuid(row["model_id"]),
        job_run_id=optional_text_to_uuid(row["job_run_id"]),
        status=text_to_enum(CallSetStatus, row["status"]),
        call_count=row["call_count"],
        created_at=text_to_datetime(row["created_at"]),
        modified_at=text_to_datetime(row["modified_at"]),
    )


class SqliteCallSetRepository:
    """Conforms to :class:`usv_detector.domain.protocols.CallSetRepository`."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, callset_id: UUID) -> CallSet | None:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM callsets WHERE id = ?;",
                (uuid_to_text(callset_id),),
            )
            row = cur.fetchone()
        return _row_to_callset(row) if row is not None else None

    def add(self, callset: CallSet) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO callsets ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(callset.id),
                    uuid_to_text(callset.recording_id),
                    callset.producer_type.value,
                    optional_uuid_to_text(callset.parent_id),
                    optional_uuid_to_text(callset.model_id),
                    optional_uuid_to_text(callset.job_run_id),
                    callset.status.value,
                    callset.call_count,
                    datetime_to_text(callset.created_at),
                    datetime_to_text(callset.modified_at),
                ),
            )

    def update(self, callset: CallSet) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE callsets SET status = ?, call_count = ?, modified_at = ?, "
                "model_id = ?, job_run_id = ? WHERE id = ?;",
                (
                    callset.status.value,
                    callset.call_count,
                    datetime_to_text(callset.modified_at),
                    optional_uuid_to_text(callset.model_id),
                    optional_uuid_to_text(callset.job_run_id),
                    uuid_to_text(callset.id),
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"CallSet {callset.id} not found")

    def list_for_recording(self, recording_id: UUID) -> Iterable[CallSet]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM callsets WHERE recording_id = ? ORDER BY created_at;",
                (uuid_to_text(recording_id),),
            )
            rows = cur.fetchall()
        return [_row_to_callset(row) for row in rows]

    def list_children(self, parent_id: UUID) -> Iterable[CallSet]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM callsets WHERE parent_id = ? ORDER BY created_at;",
                (uuid_to_text(parent_id),),
            )
            rows = cur.fetchall()
        return [_row_to_callset(row) for row in rows]
