"""SQLite connection management.

``Database`` is the single point where a connection is opened, PRAGMAs are
applied, and raw ``sqlite3`` exceptions are translated into core-layer
errors. Repositories never touch ``sqlite3`` directly except through the
``transaction()`` / ``cursor()`` context managers exposed here.

Concurrency note: per ARCHITECTURE-5.md Section 4, all long-running
pipeline operations run off the Qt main thread. ``sqlite3`` connections are
not safe to share across threads by default, so this wrapper opens with
``check_same_thread=False`` and guards every statement with an internal
lock — safe for the "several worker threads, one shared Database per
project" pattern this app uses. It is not a general-purpose connection
pool; high-throughput concurrent writers should open a dedicated
``Database`` per thread instead.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from typing_extensions import Self

from usv_detector.core.errors import IntegrityConstraintError


class Database:
    """A single project's SQLite connection, with WAL mode and FK enforcement."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._lock = threading.RLock()

    @classmethod
    def connect(cls, path: Path) -> Database:
        """Open (or create) the SQLite file at ``path`` with standard PRAGMAs."""
        connection = sqlite3.connect(str(path), check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON;")
        connection.execute("PRAGMA journal_mode = WAL;")
        return cls(connection)

    @property
    def connection(self) -> sqlite3.Connection:
        return self._connection

    @contextmanager
    def cursor(self) -> Iterator[sqlite3.Cursor]:
        """A read-only cursor. No commit/rollback — use for SELECTs only."""
        with self._lock:
            cur = self._connection.cursor()
            try:
                yield cur
            finally:
                cur.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Cursor]:
        """A single atomic write transaction: commits on success, rolls back on error.

        ``sqlite3.IntegrityError`` (foreign key / CHECK / uniqueness
        violations) is translated to :class:`IntegrityConstraintError` so
        callers never need to import ``sqlite3``. Any other exception
        propagates unchanged after the rollback.
        """
        with self._lock:
            cur = self._connection.cursor()
            try:
                yield cur
                self._connection.commit()
            except sqlite3.IntegrityError as exc:
                self._connection.rollback()
                raise IntegrityConstraintError(str(exc)) from exc
            except Exception:
                self._connection.rollback()
                raise
            finally:
                cur.close()

    def executescript(self, sql: str) -> None:
        """Run a multi-statement DDL script as a single transaction.

        Used only by ``core/migrations.py`` for schema application — never
        for user-facing data, since ``executescript`` implicitly commits
        any open transaction before running and is not parameterizable.
        """
        with self._lock:
            try:
                self._connection.executescript(sql)
                self._connection.commit()
            except sqlite3.IntegrityError as exc:
                self._connection.rollback()
                raise IntegrityConstraintError(str(exc)) from exc
            except Exception:
                self._connection.rollback()
                raise

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
