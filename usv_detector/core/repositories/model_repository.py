"""SQLite-backed :class:`usv_detector.domain.protocols.ModelRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.errors import NotFoundError
from usv_detector.core.serialization import (
    datetime_to_text,
    json_to_text,
    text_to_datetime,
    text_to_enum,
    text_to_json,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import Model
from usv_detector.domain.enums import ModelStatus, ModelType

_COLUMNS = (
    "id, name, model_type, version, status, file_path, sha256, "
    "training_data_json, created_at"
)


def _row_to_model(row: sqlite3.Row) -> Model:
    return Model(
        id=text_to_uuid(row["id"]),
        name=row["name"],
        model_type=text_to_enum(ModelType, row["model_type"]),
        version=row["version"],
        status=text_to_enum(ModelStatus, row["status"]),
        file_path=row["file_path"],
        sha256=row["sha256"],
        training_data=text_to_json(row["training_data_json"]),
        created_at=text_to_datetime(row["created_at"]),
    )


class SqliteModelRepository:
    """Conforms to :class:`usv_detector.domain.protocols.ModelRepository`.

    Model *versions* are immutable once promoted (ARCHITECTURE-5.md
    Section 8, "Guard rails"); ``update`` here is for lifecycle-status
    transitions (draft -> validated -> promoted -> deprecated), not for
    mutating a promoted version's weights/checksum.
    """

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, model_id: UUID) -> Model | None:
        with self._db.cursor() as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM models WHERE id = ?;", (uuid_to_text(model_id),))
            row = cur.fetchone()
        return _row_to_model(row) if row is not None else None

    def add(self, model: Model) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO models ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(model.id),
                    model.name,
                    model.model_type.value,
                    model.version,
                    model.status.value,
                    model.file_path,
                    model.sha256,
                    json_to_text(model.training_data),
                    datetime_to_text(model.created_at),
                ),
            )

    def update(self, model: Model) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE models SET status = ? WHERE id = ?;",
                (model.status.value, uuid_to_text(model.id)),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"Model {model.id} not found")

    def list_all(self) -> Iterable[Model]:
        with self._db.cursor() as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM models ORDER BY created_at;")
            rows = cur.fetchall()
        return [_row_to_model(row) for row in rows]
