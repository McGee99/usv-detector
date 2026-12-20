"""Schema migration runner.

Applied migrations are tracked in a ``schema_migrations`` table (one row
per applied version). ``MIGRATIONS`` is the ordered list of
``(version, sql)`` pairs; version 1 is the full initial schema from
``core/schema.py``. Later schema changes are appended here as new
``(version, sql)`` entries — never by editing a prior entry's SQL, so a
project database created under an old version can always be brought
forward deterministically.
"""

from __future__ import annotations

from datetime import datetime, timezone

from usv_detector.core.database import Database
from usv_detector.core.errors import MigrationError
from usv_detector.core.schema import CURRENT_SCHEMA_VERSION, INITIAL_SCHEMA_SQL

_TRACKING_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
"""

# Ordered (version, DDL) pairs. Append new entries here for future schema
# changes; do not mutate existing entries once released.
MIGRATIONS: list[tuple[int, str]] = [
    (1, INITIAL_SCHEMA_SQL),
]


def current_version(database: Database) -> int:
    """The highest migration version applied to ``database``, or 0 if none."""
    database.executescript(_TRACKING_TABLE_SQL)
    with database.cursor() as cur:
        cur.execute("SELECT MAX(version) AS version FROM schema_migrations;")
        row = cur.fetchone()
    if row is None or row["version"] is None:
        return 0
    version: int = row["version"]
    return version


def apply_migrations(database: Database) -> None:
    """Bring ``database`` up to :data:`CURRENT_SCHEMA_VERSION`, in order.

    Idempotent: calling this on an already-current database is a no-op.
    Raises :class:`MigrationError` if a migration in ``MIGRATIONS`` is
    missing for some version between the database's current version and
    ``CURRENT_SCHEMA_VERSION`` (a packaging/programmer error, not a normal
    runtime condition).
    """
    applied = current_version(database)
    pending = sorted(v for v, _ in MIGRATIONS if v > applied)

    by_version = dict(MIGRATIONS)
    expected_versions = range(applied + 1, CURRENT_SCHEMA_VERSION + 1)
    missing = [v for v in expected_versions if v not in by_version]
    if missing:
        raise MigrationError(
            f"No migration registered for schema version(s) {missing}"
        )

    for version in pending:
        sql = by_version[version]
        database.executescript(sql)
        with database.transaction() as cur:
            cur.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?);",
                (version, datetime.now(timezone.utc).isoformat()),
            )
