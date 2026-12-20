"""Exceptions raised by the review layer."""

from __future__ import annotations

from usv_detector.domain.errors import DomainError


class ReviewError(DomainError):
    """Base class for all review-layer errors."""


class CallSetNotFoundError(ReviewError):
    """Raised when opening a review session for a CallSet that doesn't exist."""


class CallNotFoundError(ReviewError):
    """Raised when an editing action references a call_id not present in the session."""


class NothingToUndoError(ReviewError):
    """Raised when ``undo()`` is called with an empty uncommitted-action stack."""


class NothingToRedoError(ReviewError):
    """Raised when ``redo()`` is called with an empty redo stack."""
