"""SQLite-backed :class:`usv_detector.domain.protocols.CallRepository`."""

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
from usv_detector.domain.entities import Call
from usv_detector.domain.enums import AcceptState

_COLUMNS = (
    "id, callset_id, time_start_s, time_end_s, freq_min_hz, freq_max_hz, "
    "score, accept_state, label, slope, sinuosity, power_db, tonality, "
    "created_at, modified_at"
)


def _row_to_call(row: sqlite3.Row) -> Call:
    return Call(
        id=text_to_uuid(row["id"]),
        callset_id=text_to_uuid(row["callset_id"]),
        time_start_s=row["time_start_s"],
        time_end_s=row["time_end_s"],
        freq_min_hz=row["freq_min_hz"],
        freq_max_hz=row["freq_max_hz"],
        score=row["score"],
        accept_state=text_to_enum(AcceptState, row["accept_state"]),
        label=row["label"],
        slope=row["slope"],
        sinuosity=row["sinuosity"],
        power_db=row["power_db"],
        tonality=row["tonality"],
        created_at=text_to_datetime(row["created_at"]),
        modified_at=text_to_datetime(row["modified_at"]),
    )


def _call_to_params(call: Call) -> tuple[object, ...]:
    return (
        uuid_to_text(call.id),
        uuid_to_text(call.callset_id),
        call.time_start_s,
        call.time_end_s,
        call.freq_min_hz,
        call.freq_max_hz,
        call.score,
        call.accept_state.value,
        call.label,
        call.slope,
        call.sinuosity,
        call.power_db,
        call.tonality,
        datetime_to_text(call.created_at),
        datetime_to_text(call.modified_at),
    )


class SqliteCallRepository:
    """Conforms to :class:`usv_detector.domain.protocols.CallRepository`."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, call_id: UUID) -> Call | None:
        with self._db.cursor() as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM calls WHERE id = ?;", (uuid_to_text(call_id),))
            row = cur.fetchone()
        return _row_to_call(row) if row is not None else None

    def add(self, call: Call) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO calls ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                _call_to_params(call),
            )

    def add_many(self, calls: Iterable[Call]) -> None:
        params = [_call_to_params(call) for call in calls]
        if not params:
            return
        with self._db.transaction() as cur:
            cur.executemany(
                f"INSERT INTO calls ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                params,
            )

    def update(self, call: Call) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE calls SET time_start_s = ?, time_end_s = ?, freq_min_hz = ?, "
                "freq_max_hz = ?, score = ?, accept_state = ?, label = ?, slope = ?, "
                "sinuosity = ?, power_db = ?, tonality = ?, modified_at = ? WHERE id = ?;",
                (
                    call.time_start_s,
                    call.time_end_s,
                    call.freq_min_hz,
                    call.freq_max_hz,
                    call.score,
                    call.accept_state.value,
                    call.label,
                    call.slope,
                    call.sinuosity,
                    call.power_db,
                    call.tonality,
                    datetime_to_text(call.modified_at),
                    uuid_to_text(call.id),
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"Call {call.id} not found")

    def delete(self, call_id: UUID) -> None:
        with self._db.transaction() as cur:
            cur.execute("DELETE FROM calls WHERE id = ?;", (uuid_to_text(call_id),))
            if cur.rowcount == 0:
                raise NotFoundError(f"Call {call_id} not found")

    def list_for_callset(self, callset_id: UUID) -> Iterable[Call]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM calls WHERE callset_id = ? ORDER BY time_start_s;",
                (uuid_to_text(callset_id),),
            )
            rows = cur.fetchall()
        return [_row_to_call(row) for row in rows]
