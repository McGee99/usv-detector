"""SQLite-backed :class:`usv_detector.domain.protocols.SnapshotRepository`."""

from __future__ import annotations

import json
import sqlite3
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.serialization import (
    datetime_to_text,
    text_to_datetime,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import Snapshot

_COLUMNS = "id, callset_id, created_at, state_json"


def _row_to_snapshot(row: sqlite3.Row) -> Snapshot:
    call_states = tuple(json.loads(row["state_json"]))
    return Snapshot(
        id=text_to_uuid(row["id"]),
        callset_id=text_to_uuid(row["callset_id"]),
        created_at=text_to_datetime(row["created_at"]),
        call_states=call_states,
    )


class SqliteSnapshotRepository:
    """Conforms to :class:`usv_detector.domain.protocols.SnapshotRepository`.

    Snapshots are write-once (see domain.entities.Snapshot): there is
    intentionally no ``update`` here.
    """

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, snapshot_id: UUID) -> Snapshot | None:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM snapshots WHERE id = ?;",
                (uuid_to_text(snapshot_id),),
            )
            row = cur.fetchone()
        return _row_to_snapshot(row) if row is not None else None

    def add(self, snapshot: Snapshot) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO snapshots ({_COLUMNS}) VALUES (?, ?, ?, ?);",
                (
                    uuid_to_text(snapshot.id),
                    uuid_to_text(snapshot.callset_id),
                    datetime_to_text(snapshot.created_at),
                    json.dumps(list(snapshot.call_states), sort_keys=True),
                ),
            )

    def latest_for_callset(self, callset_id: UUID) -> Snapshot | None:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM snapshots WHERE callset_id = ? "
                "ORDER BY created_at DESC LIMIT 1;",
                (uuid_to_text(callset_id),),
            )
            row = cur.fetchone()
        return _row_to_snapshot(row) if row is not None else None
