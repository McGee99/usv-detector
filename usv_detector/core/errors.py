"""Exceptions raised by the core (persistence) layer.

All core exceptions subclass ``usv_detector.domain.errors.DomainError`` so
that callers in ``pipeline``/``review``/``ui`` can catch a single family of
errors regardless of whether a failure originated from a domain invariant
or from the database. Raw ``sqlite3`` exceptions never escape this layer —
:func:`usv_detector.core.database.Database.transaction` translates them.
"""

from __future__ import annotations

from usv_detector.domain.errors import DomainError


class CoreError(DomainError):
    """Base class for all core-layer errors."""


class ProjectAlreadyExistsError(CoreError):
    """Raised when creating a project whose folder/manifest already exists."""


class ProjectCorruptError(CoreError):
    """Raised when a project's manifest or database cannot be read/opened.

    Covers a missing ``project.db``, an unreadable ``project.json``, or a
    manifest whose ``project_id`` does not match the row stored in the
    database — any situation where the on-disk project cannot be trusted.
    """


class MigrationError(CoreError):
    """Raised when a schema migration fails to apply cleanly."""


class NotFoundError(CoreError):
    """Raised when an operation expects an existing row and finds none.

    Used for ``update``/``delete`` operations on a primary key that does
    not exist — never for ``get`` lookups, which return ``None`` instead
    per the repository Protocols.
    """


class IntegrityConstraintError(CoreError):
    """Raised when a write violates a foreign key or uniqueness constraint.

    Wraps the underlying ``sqlite3.IntegrityError`` so callers never need
    to import ``sqlite3`` to handle persistence failures.
    """
