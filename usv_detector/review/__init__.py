"""Review layer: accept/reject/relabel logic, audit trail, undo chain, snapshots.

``ReviewSession`` is pure in-memory logic (zero database dependency);
``ReviewController`` is the only part of this layer that touches
``core``. Depends on ``domain`` and ``core`` only (ARCHITECTURE-5.md
Section 4's dependency rule).
"""

from usv_detector.review.call_state import CallState, call_to_snapshot_entry
from usv_detector.review.controller import ReviewController
from usv_detector.review.errors import (
    CallNotFoundError,
    CallSetNotFoundError,
    NothingToRedoError,
    NothingToUndoError,
    ReviewError,
)
from usv_detector.review.session import ReviewSession

__all__ = [
    "CallNotFoundError",
    "CallSetNotFoundError",
    "CallState",
    "NothingToRedoError",
    "NothingToUndoError",
    "ReviewController",
    "ReviewError",
    "ReviewSession",
    "call_to_snapshot_entry",
]
