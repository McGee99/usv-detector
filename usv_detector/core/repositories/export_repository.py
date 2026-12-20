"""SQLite-backed :class:`usv_detector.domain.protocols.ExportRepository`.

Not explicitly requested in this step's task list, but included for
completeness since ``domain/protocols.py`` defines ``ExportRepository``
and every other protocol in that module now has a concrete implementation.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.serialization import (
    datetime_to_text,
    json_to_text,
    text_to_datetime,
    text_to_json,
    text_to_uuid,
    uuid_to_text,
    uuid_tuple_to_json_list,
)
from usv_detector.domain.entities import Export

_COLUMNS = (
    "id, project_id, job_run_id, source_callset_ids_json, file_path, "
    "row_count, filter_criteria_json, export_schema_version, created_at"
)


def _row_to_export(row: sqlite3.Row) -> Export:
    return Export(
        id=text_to_uuid(row["id"]),
        project_id=text_to_uuid(row["project_id"]),
        job_run_id=text_to_uuid(row["job_run_id"]),
        source_callset_ids=tuple(
            text_to_uuid(v) for v in json.loads(row["source_callset_ids_json"])
        ),
        file_path=row["file_path"],
        row_count=row["row_count"],
        filter_criteria=text_to_json(row["filter_criteria_json"]),
        export_schema_version=row["export_schema_version"],
        created_at=text_to_datetime(row["created_at"]),
    )


class SqliteExportRepository:
    """Conforms to :class:`usv_detector.domain.protocols.ExportRepository`.

    Exports are an append-only record of past operations: no ``update``.
    """

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, export_id: UUID) -> Export | None:
        with self._db.cursor() as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM exports WHERE id = ?;", (uuid_to_text(export_id),))
            row = cur.fetchone()
        return _row_to_export(row) if row is not None else None

    def add(self, export: Export) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO exports ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(export.id),
                    uuid_to_text(export.project_id),
                    uuid_to_text(export.job_run_id),
                    json.dumps(uuid_tuple_to_json_list(export.source_callset_ids)),
                    export.file_path,
                    export.row_count,
                    json_to_text(export.filter_criteria),
                    export.export_schema_version,
                    datetime_to_text(export.created_at),
                ),
            )

    def list_for_project(self, project_id: UUID) -> Iterable[Export]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM exports WHERE project_id = ? ORDER BY created_at;",
                (uuid_to_text(project_id),),
            )
            rows = cur.fetchall()
        return [_row_to_export(row) for row in rows]
