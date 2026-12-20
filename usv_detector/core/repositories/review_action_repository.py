"""SQLite-backed :class:`usv_detector.domain.protocols.ReviewActionRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.serialization import (
    datetime_to_text,
    json_to_text,
    optional_text_to_uuid,
    optional_uuid_to_text,
    text_to_datetime,
    text_to_enum,
    text_to_json,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import ReviewAction
from usv_detector.domain.enums import ReviewActionSource, ReviewActionType

_COLUMNS = (
    "id, call_id, callset_id, snapshot_id, action, actor, source, "
    "previous_state_json, new_state_json, timestamp"
)


def _row_to_review_action(row: sqlite3.Row) -> ReviewAction:
    return ReviewAction(
        id=text_to_uuid(row["id"]),
        call_id=text_to_uuid(row["call_id"]),
        callset_id=text_to_uuid(row["callset_id"]),
        snapshot_id=optional_text_to_uuid(row["snapshot_id"]),
        action=text_to_enum(ReviewActionType, row["action"]),
        actor=row["actor"],
        source=text_to_enum(ReviewActionSource, row["source"]),
        previous_state=text_to_json(row["previous_state_json"]),
        new_state=text_to_json(row["new_state_json"]),
        timestamp=text_to_datetime(row["timestamp"]),
    )


class SqliteReviewActionRepository:
    """Conforms to :class:`usv_detector.domain.protocols.ReviewActionRepository`.

    ReviewActions are an immutable audit trail once committed (see
    domain.entities): ``mark_committed`` and ``discard_uncommitted`` are
    the two narrow, deliberate exceptions, and both operate *only* on rows
    still in the uncommitted tail (``snapshot_id IS NULL``):

    - ``mark_committed`` sets ``snapshot_id`` on a batch of uncommitted
      rows as part of ``review.ReviewController.commit()`` (Ctrl+S) — a
      one-directional NULL -> value transition that closes out the
      uncommitted tail, never edits an action's recorded content
      (``action``/``actor``/``previous_state_json``/``new_state_json``).
    - ``discard_uncommitted`` removes an uncommitted row entirely, used
      only by ``review.ReviewSession.undo()``: an edit that's undone
      before ever being committed was scratch work that never became part
      of the permanent audit trail, so there is nothing to preserve.

    Neither method can ever touch a row that already has a non-NULL
    ``snapshot_id`` — the ``WHERE ... AND snapshot_id IS NULL`` guard is
    load-bearing, not incidental.
    """

    def __init__(self, database: Database) -> None:
        self._db = database

    def add(self, action: ReviewAction) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO review_actions ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(action.id),
                    uuid_to_text(action.call_id),
                    uuid_to_text(action.callset_id),
                    optional_uuid_to_text(action.snapshot_id),
                    action.action.value,
                    action.actor,
                    action.source.value,
                    json_to_text(action.previous_state),
                    json_to_text(action.new_state),
                    datetime_to_text(action.timestamp),
                ),
            )

    def list_uncommitted_for_callset(self, callset_id: UUID) -> Iterable[ReviewAction]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM review_actions "
                "WHERE callset_id = ? AND snapshot_id IS NULL "
                "ORDER BY timestamp ASC;",
                (uuid_to_text(callset_id),),
            )
            rows = cur.fetchall()
        return [_row_to_review_action(row) for row in rows]

    def list_for_call(self, call_id: UUID) -> Iterable[ReviewAction]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM review_actions WHERE call_id = ? "
                "ORDER BY timestamp ASC;",
                (uuid_to_text(call_id),),
            )
            rows = cur.fetchall()
        return [_row_to_review_action(row) for row in rows]

    def mark_committed(self, action_ids: Iterable[UUID], snapshot_id: UUID) -> None:
        ids = [uuid_to_text(action_id) for action_id in action_ids]
        if not ids:
            return
        placeholders = ", ".join("?" for _ in ids)
        with self._db.transaction() as cur:
            cur.execute(
                f"UPDATE review_actions SET snapshot_id = ? "
                f"WHERE id IN ({placeholders}) AND snapshot_id IS NULL;",
                (uuid_to_text(snapshot_id), *ids),
            )

    def discard_uncommitted(self, action_ids: Iterable[UUID]) -> None:
        ids = [uuid_to_text(action_id) for action_id in action_ids]
        if not ids:
            return
        placeholders = ", ".join("?" for _ in ids)
        with self._db.transaction() as cur:
            cur.execute(
                f"DELETE FROM review_actions "
                f"WHERE id IN ({placeholders}) AND snapshot_id IS NULL;",
                tuple(ids),
            )
