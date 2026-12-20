"""SQLite-backed :class:`usv_detector.domain.protocols.JobRunRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from uuid import UUID

from usv_detector.core.database import Database
from usv_detector.core.errors import NotFoundError
from usv_detector.core.serialization import (
    datetime_to_text,
    job_run_refs_to_text,
    json_to_text,
    optional_datetime_to_text,
    optional_text_to_datetime,
    optional_text_to_uuid,
    optional_uuid_to_text,
    text_to_datetime,
    text_to_enum,
    text_to_job_run_refs,
    text_to_json,
    text_to_uuid,
    uuid_to_text,
)
from usv_detector.domain.entities import JobRun
from usv_detector.domain.enums import JobStatus, JobType, TriggeredBy

_COLUMNS = (
    "id, project_id, job_type, status, triggered_by, model_id, "
    "parameters_json, input_refs_json, output_refs_json, error_summary, "
    "started_at, completed_at"
)


def _row_to_job_run(row: sqlite3.Row) -> JobRun:
    return JobRun(
        id=text_to_uuid(row["id"]),
        project_id=text_to_uuid(row["project_id"]),
        job_type=text_to_enum(JobType, row["job_type"]),
        status=text_to_enum(JobStatus, row["status"]),
        triggered_by=text_to_enum(TriggeredBy, row["triggered_by"]),
        model_id=optional_text_to_uuid(row["model_id"]),
        parameters=text_to_json(row["parameters_json"]),
        input_refs=text_to_job_run_refs(row["input_refs_json"]),
        output_refs=text_to_job_run_refs(row["output_refs_json"]),
        error_summary=row["error_summary"],
        started_at=text_to_datetime(row["started_at"]),
        completed_at=optional_text_to_datetime(row["completed_at"]),
    )


class SqliteJobRunRepository:
    """Conforms to :class:`usv_detector.domain.protocols.JobRunRepository`."""

    def __init__(self, database: Database) -> None:
        self._db = database

    def get(self, job_run_id: UUID) -> JobRun | None:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM job_runs WHERE id = ?;",
                (uuid_to_text(job_run_id),),
            )
            row = cur.fetchone()
        return _row_to_job_run(row) if row is not None else None

    def add(self, job_run: JobRun) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                f"INSERT INTO job_runs ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    uuid_to_text(job_run.id),
                    uuid_to_text(job_run.project_id),
                    job_run.job_type.value,
                    job_run.status.value,
                    job_run.triggered_by.value,
                    optional_uuid_to_text(job_run.model_id),
                    json_to_text(job_run.parameters),
                    job_run_refs_to_text(job_run.input_refs),
                    job_run_refs_to_text(job_run.output_refs),
                    job_run.error_summary,
                    datetime_to_text(job_run.started_at),
                    optional_datetime_to_text(job_run.completed_at),
                ),
            )

    def update(self, job_run: JobRun) -> None:
        with self._db.transaction() as cur:
            cur.execute(
                "UPDATE job_runs SET status = ?, output_refs_json = ?, "
                "error_summary = ?, completed_at = ? WHERE id = ?;",
                (
                    job_run.status.value,
                    job_run_refs_to_text(job_run.output_refs),
                    job_run.error_summary,
                    optional_datetime_to_text(job_run.completed_at),
                    uuid_to_text(job_run.id),
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"JobRun {job_run.id} not found")

    def list_for_project(self, project_id: UUID) -> Iterable[JobRun]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM job_runs WHERE project_id = ? ORDER BY started_at;",
                (uuid_to_text(project_id),),
            )
            rows = cur.fetchall()
        return [_row_to_job_run(row) for row in rows]

    def list_running(self) -> Iterable[JobRun]:
        with self._db.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM job_runs WHERE status = ?;",
                (JobStatus.RUNNING.value,),
            )
            rows = cur.fetchall()
        return [_row_to_job_run(row) for row in rows]
