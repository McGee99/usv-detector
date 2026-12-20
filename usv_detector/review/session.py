"""In-memory review session: uncommitted-tail editing + undo/redo for one CallSet.

ARCHITECTURE-5.md Section 2: "snapshot_id is the structural boundary
between committed and uncommitted work -- reconstruction loads the
nearest Snapshot's state_json, then replays actions where snapshot_id IS
NULL... Undo reverses actions sequentially within the uncommitted tail."

Design: every interactive edit (accept/reject/relabel/draw/delete/move/
resize) immediately updates the in-memory ``Call`` state here *and* is
written straight through to the ``calls`` database table by
``review.controller.ReviewController`` (matching Section 5, Step 4:
"Each action ... updates the Call in place, and appends a ReviewAction").
Only the ``ReviewAction`` audit rows themselves are batched: they
accumulate here and get flushed to ``review_actions`` (``snapshot_id``
left ``NULL``) periodically via ``ReviewController.auto_save`` ("Working
state auto-saved every N seconds", Section 5) rather than one at a time,
since the ``calls`` row a given action refers to is guaranteed to already
exist in the database by the time its ``ReviewAction`` is flushed —
avoiding any foreign-key ordering issue regardless of *when* the audit
row lands.

``ReviewController.commit()`` (Ctrl+S) is therefore only responsible for:
writing a new ``Snapshot``, linking the pending ``review_actions`` rows to
it (closing out the uncommitted tail), and updating the CallSet's
``modified_at``/``call_count`` — the ``calls`` table needs no
reconciliation at commit time, since it was never allowed to fall out of
sync in the first place.

``ReviewSession`` itself has **zero** database dependency — it is pure,
in-memory state manipulation, fully unit-testable without SQLite. All
persistence is ``review.controller.ReviewController``'s job.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from usv_detector.domain.entities import Call, CallSet, ReviewAction
from usv_detector.domain.enums import AcceptState, ReviewActionSource, ReviewActionType
from usv_detector.review.call_state import CallState
from usv_detector.review.errors import (
    CallNotFoundError,
    NothingToRedoError,
    NothingToUndoError,
)


class ReviewSession:
    """Holds one CallSet's current (possibly-uncommitted) Call state in memory."""

    def __init__(self, callset: CallSet, calls: Iterable[Call], actor: str) -> None:
        self.callset = callset
        self.actor = actor
        self._calls: dict[UUID, Call] = {call.id: call for call in calls}
        #: The full uncommitted tail, in order — mirrors what
        #: ``list_uncommitted_for_callset`` would return from the database
        #: once everything here has been auto-saved.
        self._pending_actions: list[ReviewAction] = []
        #: Actions recorded since the last ``drain_unpersisted()`` call —
        #: i.e. not yet handed to the controller to INSERT into
        #: ``review_actions``.
        self._unpersisted_actions: list[ReviewAction] = []
        self._redo_stack: list[ReviewAction] = []

    # --- read access ---------------------------------------------------

    def get_call(self, call_id: UUID) -> Call:
        call = self._calls.get(call_id)
        if call is None:
            raise CallNotFoundError(f"Call {call_id} not found in this review session")
        return call

    def list_calls(self) -> list[Call]:
        """All currently-existing calls, sorted by start time."""
        return sorted(self._calls.values(), key=lambda c: c.time_start_s)

    @property
    def pending_action_count(self) -> int:
        return len(self._pending_actions)

    @property
    def can_undo(self) -> bool:
        return bool(self._pending_actions)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def has_call(self, call_id: UUID) -> bool:
        return call_id in self._calls

    # --- editing actions -------------------------------------------------

    def accept(self, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``A``."""
        return self._mutate(
            call_id, ReviewActionType.ACCEPT, lambda c: replace(c, accept_state=AcceptState.ACCEPTED)
        )

    def reject(self, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``R``."""
        return self._mutate(
            call_id, ReviewActionType.REJECT, lambda c: replace(c, accept_state=AcceptState.REJECTED)
        )

    def relabel(self, call_id: UUID, label: str | None) -> ReviewAction:
        return self._mutate(call_id, ReviewActionType.RELABEL, lambda c: replace(c, label=label))

    def move(self, call_id: UUID, delta_time_s: float = 0.0, delta_freq_hz: float = 0.0) -> ReviewAction:
        """Drag a box to a new position without changing its size."""

        def _move(call: Call) -> Call:
            return replace(
                call,
                time_start_s=call.time_start_s + delta_time_s,
                time_end_s=call.time_end_s + delta_time_s,
                freq_min_hz=call.freq_min_hz + delta_freq_hz,
                freq_max_hz=call.freq_max_hz + delta_freq_hz,
            )

        return self._mutate(call_id, ReviewActionType.MOVE, _move)

    def resize(
        self,
        call_id: UUID,
        *,
        time_start_s: float | None = None,
        time_end_s: float | None = None,
        freq_min_hz: float | None = None,
        freq_max_hz: float | None = None,
    ) -> ReviewAction:
        """Drag a box edge/corner to change its extent. Any bound left as
        ``None`` is unchanged. Invalid results (e.g. ``time_end_s <=
        time_start_s``) raise ``InvariantViolation`` via ``Call``'s own
        validation."""

        def _resize(call: Call) -> Call:
            return replace(
                call,
                time_start_s=call.time_start_s if time_start_s is None else time_start_s,
                time_end_s=call.time_end_s if time_end_s is None else time_end_s,
                freq_min_hz=call.freq_min_hz if freq_min_hz is None else freq_min_hz,
                freq_max_hz=call.freq_max_hz if freq_max_hz is None else freq_max_hz,
            )

        return self._mutate(call_id, ReviewActionType.RESIZE, _resize)

    def draw(
        self,
        time_start_s: float,
        time_end_s: float,
        freq_min_hz: float,
        freq_max_hz: float,
        label: str | None = None,
    ) -> ReviewAction:
        """Keyboard shortcut ``D`` (drag to create a new box).

        A hand-drawn box is accepted by definition — the student drew it
        because they observed a real call.
        """
        now = datetime.now(timezone.utc)
        call = Call(
            id=uuid4(),
            callset_id=self.callset.id,
            time_start_s=time_start_s,
            time_end_s=time_end_s,
            freq_min_hz=freq_min_hz,
            freq_max_hz=freq_max_hz,
            accept_state=AcceptState.ACCEPTED,
            created_at=now,
            modified_at=now,
            label=label,
        )
        self._calls[call.id] = call
        return self._record(
            call.id,
            ReviewActionType.DRAW,
            previous_state={},
            new_state=CallState.from_call(call).to_dict(),
        )

    def delete(self, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``Delete``."""
        call = self.get_call(call_id)
        previous_state = CallState.from_call(call).to_dict()
        del self._calls[call_id]
        return self._record(call_id, ReviewActionType.DELETE, previous_state=previous_state, new_state={})

    # --- undo / redo -------------------------------------------------

    def undo(self) -> tuple[ReviewAction, bool]:
        """Reverse the most recent uncommitted action.

        Returns ``(action, was_flushed)``. ``was_flushed`` tells the
        caller (``ReviewController``) whether this action had already been
        persisted to ``review_actions`` — if so, the controller must
        delete that row via ``discard_uncommitted`` (see
        ``core.repositories.review_action_repository`` docstring for why
        this is safe: only uncommitted rows are ever touched).
        """
        if not self._pending_actions:
            raise NothingToUndoError("No uncommitted actions to undo")
        action = self._pending_actions.pop()
        was_flushed = action not in self._unpersisted_actions
        if not was_flushed:
            self._unpersisted_actions.remove(action)
        self._apply_state(action.call_id, action.action, action.previous_state, action.timestamp)
        self._redo_stack.append(action)
        return action, was_flushed

    def redo(self) -> ReviewAction:
        """Re-apply the most recently undone action as a fresh pending action.

        Mints a new id and timestamp rather than reusing the undone
        action's — it is a new fact happening now, not a resurrection of
        the old row (which may already have been discarded from the
        database by the corresponding ``undo()``).
        """
        if not self._redo_stack:
            raise NothingToRedoError("No undone actions to redo")
        undone = self._redo_stack.pop()
        self._apply_state(undone.call_id, undone.action, undone.new_state, undone.timestamp)
        fresh = replace(undone, id=uuid4(), timestamp=datetime.now(timezone.utc))
        self._pending_actions.append(fresh)
        self._unpersisted_actions.append(fresh)
        return fresh

    # --- persistence support (used by ReviewController) ------------------

    def drain_unpersisted(self) -> list[ReviewAction]:
        """Pop and return actions not yet handed to the controller for saving."""
        drained = self._unpersisted_actions[:]
        self._unpersisted_actions.clear()
        return drained

    def resume(self, actions: Sequence[ReviewAction]) -> None:
        """Replay previously-persisted, still-uncommitted actions (e.g. from
        a prior process that closed before committing) to reconstruct
        current state. These are *not* added to ``_unpersisted_actions``
        since they already exist as rows in the database."""
        for action in sorted(actions, key=lambda a: a.timestamp):
            self._apply_state(action.call_id, action.action, action.new_state, action.timestamp)
            self._pending_actions.append(action)

    def mark_committed(self) -> None:
        """Reset bookkeeping after a successful commit: the uncommitted
        tail is now empty. (The ``calls`` table is already in sync — every
        action writes it immediately via ``ReviewController`` — so commit
        has nothing left to reconcile there.)"""
        self._pending_actions.clear()
        self._unpersisted_actions.clear()
        self._redo_stack.clear()

    # --- internal helpers -------------------------------------------------

    def _mutate(
        self, call_id: UUID, action_type: ReviewActionType, transform: Callable[[Call], Call]
    ) -> ReviewAction:
        call = self.get_call(call_id)
        previous_state = CallState.from_call(call).to_dict()
        updated = replace(transform(call), modified_at=datetime.now(timezone.utc))
        self._calls[call_id] = updated
        new_state = CallState.from_call(updated).to_dict()
        return self._record(call_id, action_type, previous_state, new_state)

    def _record(
        self, call_id: UUID, action_type: ReviewActionType, previous_state: Mapping[str, Any], new_state: dict
    ) -> ReviewAction:
        action = ReviewAction(
            id=uuid4(),
            call_id=call_id,
            callset_id=self.callset.id,
            action=action_type,
            actor=self.actor,
            source=ReviewActionSource.HUMAN,
            previous_state=previous_state,
            new_state=new_state,
            timestamp=datetime.now(timezone.utc),
            snapshot_id=None,
        )
        self._pending_actions.append(action)
        self._unpersisted_actions.append(action)
        self._redo_stack.clear()  # a fresh edit invalidates any pending redo
        return action

    def _apply_state(
        self, call_id: UUID, action_type: ReviewActionType, state: Mapping[str, Any], reference_timestamp: datetime
    ) -> None:
        """Apply a raw state dict (either a ``previous_state`` during undo,
        or a ``new_state`` during redo/resume) to reconstruct ``_calls``."""
        if action_type == ReviewActionType.DELETE and not state:
            self._calls.pop(call_id, None)
            return
        if action_type == ReviewActionType.DRAW and not state:
            self._calls.pop(call_id, None)
            return

        call_state = CallState.from_dict(state)
        existing = self._calls.get(call_id)
        if existing is not None:
            self._calls[call_id] = call_state.apply_to(existing)
        else:
            self._calls[call_id] = call_state.to_new_call(
                call_id, self.callset.id, created_at=reference_timestamp
            )
