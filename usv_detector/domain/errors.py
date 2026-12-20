"""Domain-level exceptions.

These are raised from ``__post_init__`` validation on entities when a
structural invariant is violated (e.g. a Call whose end time precedes its
start time). They are plain-Python exceptions with zero dependencies so
that the domain layer never needs to import anything from core/ui/pipeline.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain-layer errors."""


class InvariantViolation(DomainError):
    """Raised when an entity is constructed in a structurally invalid state.

    This is reserved for invariants that are true by definition of the
    entity (e.g. ``time_end_s > time_start_s``), not business-workflow
    rules (e.g. "a CallSet must be complete before export"), which belong
    in the pipeline/review layers instead.
    """
