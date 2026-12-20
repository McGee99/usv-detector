"""Database-facing review orchestration (ARCHITECTURE-5.md Section 5, Step 4).

``ui -> review -> core``

``ReviewController`` is the only part of the review layer that touches
the database; ``ReviewSession`` itself is pure in-memory logic. This
mirrors the pure/impure split used in ``pipeline`` (``postprocess.py`` is
pure, ``detection.py`` does the I/O).

The UI should call ``ReviewController``'s action methods (``accept``,
``reject``, ``draw``, etc.) rather than calling ``ReviewSession``
directly, since each one keeps the ``calls`` table immediately in sync
with the in-memory session state ("Each action ... updates the Call in
place, and appends a ReviewAction", Section 5, Step 4). Only the
``ReviewAction`` audit rows are batched for periodic auto-save.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from usv_detector.core.database import Database
from usv_detector.core.repositories.call_repository import SqliteCallRepository
from usv_detector.core.repositories.callset_repository import SqliteCallSetRepository
from usv_detector.core.repositories.review_action_repository import (
    SqliteReviewActionRepository,
)
from usv_detector.core.repositories.snapshot_repository import SqliteSnapshotRepository
from usv_detector.domain.entities import ReviewAction, Snapshot
from usv_detector.review.call_state import CallState, call_to_snapshot_entry
from usv_detector.review.errors import CallSetNotFoundError
from usv_detector.review.session import ReviewSession


class ReviewController:
    """Opens, edits, auto-saves, and commits :class:`ReviewSession` instances."""

    def __init__(self, database: Database) -> None:
        self._db = database
        self._callset_repo = SqliteCallSetRepository(database)
        self._call_repo = SqliteCallRepository(database)
        self._snapshot_repo = SqliteSnapshotRepository(database)
        self._review_action_repo = SqliteReviewActionRepository(database)

    def open_session(self, callset_id: UUID, actor: str) -> ReviewSession:
        """Load a CallSet, its current Calls, and replay any uncommitted
        tail left over from a prior (possibly crashed) session.

        Raises :class:`CallSetNotFoundError` if ``callset_id`` doesn't exist.
        """
        callset = self._callset_repo.get(callset_id)
        if callset is None:
            raise CallSetNotFoundError(f"CallSet {callset_id} not found")

        calls = list(self._call_repo.list_for_callset(callset_id))
        session = ReviewSession(callset=callset, calls=calls, actor=actor)

        uncommitted = list(self._review_action_repo.list_uncommitted_for_callset(callset_id))
        if uncommitted:
            session.resume(uncommitted)

        return session

    def has_unsaved_edits(self, callset_id: UUID) -> bool:
        """Whether ``callset_id`` has an uncommitted tail waiting — used by
        the UI to show "You have unsaved edits from [date]. Resume or
        discard?" on open (Section 5, Step 4)."""
        uncommitted = list(self._review_action_repo.list_uncommitted_for_callset(callset_id))
        return bool(uncommitted)

    def discard_unsaved_edits(self, callset_id: UUID) -> None:
        """Discard the entire uncommitted tail for a CallSet: revert every
        touched Call back to its state as of the last commit, and remove
        the uncommitted ``review_actions`` rows entirely. This is the
        "discard" half of "You have unsaved edits ... Resume or discard?"
        (Section 5) — call this *before* ``open_session`` so the session
        starts clean.
        """
        uncommitted = list(self._review_action_repo.list_uncommitted_for_callset(callset_id))
        if not uncommitted:
            return

        by_call: dict[UUID, list[ReviewAction]] = {}
        for action in uncommitted:
            by_call.setdefault(action.call_id, []).append(action)

        for call_id, actions in by_call.items():
            actions.sort(key=lambda a: a.timestamp)
            earliest = actions[0]  # reverting to *before* this action undoes the whole tail for this call
            if not earliest.previous_state:
                # The call didn't exist before this uncommitted window (it
                # was drawn during it) -- discarding means it never existed.
                if self._call_repo.get(call_id) is not None:
                    self._call_repo.delete(call_id)
                continue

            state = CallState.from_dict(earliest.previous_state)
            existing = self._call_repo.get(call_id)
            if existing is not None:
                self._call_repo.update(state.apply_to(existing))
            else:
                # Rare: an uncommitted delete of a pre-existing call, with
                # no later re-creation -- restore it.
                self._call_repo.add(state.to_new_call(call_id, callset_id, earliest.timestamp))

        self._review_action_repo.discard_uncommitted([action.id for action in uncommitted])

    # --- per-action edits: mutate the session, then sync `calls` immediately ---

    def accept(self, session: ReviewSession, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``A``."""
        action = session.accept(call_id)
        self._sync_call(session, call_id)
        return action

    def reject(self, session: ReviewSession, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``R``."""
        action = session.reject(call_id)
        self._sync_call(session, call_id)
        return action

    def relabel(self, session: ReviewSession, call_id: UUID, label: str | None) -> ReviewAction:
        action = session.relabel(call_id, label)
        self._sync_call(session, call_id)
        return action

    def move(
        self, session: ReviewSession, call_id: UUID, delta_time_s: float = 0.0, delta_freq_hz: float = 0.0
    ) -> ReviewAction:
        action = session.move(call_id, delta_time_s=delta_time_s, delta_freq_hz=delta_freq_hz)
        self._sync_call(session, call_id)
        return action

    def resize(
        self,
        session: ReviewSession,
        call_id: UUID,
        *,
        time_start_s: float | None = None,
        time_end_s: float | None = None,
        freq_min_hz: float | None = None,
        freq_max_hz: float | None = None,
    ) -> ReviewAction:
        action = session.resize(
            call_id,
            time_start_s=time_start_s,
            time_end_s=time_end_s,
            freq_min_hz=freq_min_hz,
            freq_max_hz=freq_max_hz,
        )
        self._sync_call(session, call_id)
        return action

    def draw(
        self,
        session: ReviewSession,
        time_start_s: float,
        time_end_s: float,
        freq_min_hz: float,
        freq_max_hz: float,
        label: str | None = None,
    ) -> ReviewAction:
        """Keyboard shortcut ``D`` (drag to create a new box)."""
        action = session.draw(time_start_s, time_end_s, freq_min_hz, freq_max_hz, label=label)
        self._sync_call(session, action.call_id)
        return action

    def delete(self, session: ReviewSession, call_id: UUID) -> ReviewAction:
        """Keyboard shortcut ``Delete``."""
        action = session.delete(call_id)
        self._sync_call(session, call_id)
        return action

    # --- undo / redo (``Ctrl+Z`` / ``Ctrl+Y``) ------------------------------

    def undo(self, session: ReviewSession) -> ReviewAction:
        action, was_flushed = session.undo()
        self._sync_call(session, action.call_id)
        if was_flushed:
            self._review_action_repo.discard_uncommitted([action.id])
        return action

    def redo(self, session: ReviewSession) -> ReviewAction:
        action = session.redo()
        self._sync_call(session, action.call_id)
        return action

    # --- batched audit-trail persistence -------------------------------

    def auto_save(self, session: ReviewSession) -> int:
        """Persist any actions recorded since the last auto-save as new
        ``review_actions`` rows (``snapshot_id`` left ``NULL``). Called on a
        timer by the UI ("Working state auto-saved every N seconds",
        Section 5). Safe to call frequently: the ``calls`` row each action
        references is always already written (see ``_sync_call``), so this
        never hits a foreign-key ordering issue no matter how it's batched.
        Returns the number of actions persisted.
        """
        pending = session.drain_unpersisted()
        for action in pending:
            self._review_action_repo.add(action)
        return len(pending)

    # --- commit (``Ctrl+S``) --------------------------------------------

    def commit(self, session: ReviewSession) -> Snapshot:
        """Write a new Snapshot, close out the uncommitted tail by linking
        every pending ``review_actions`` row to it, and update the
        CallSet's ``modified_at``/``call_count``.

        The ``calls`` table needs no reconciliation here — every action
        already wrote it immediately (see ``_sync_call``) — so commit is
        purely about the version-control record (Snapshot) and closing the
        audit trail's uncommitted tail. Safe to call with zero pending
        edits: an explicit re-save with no changes still writes a Snapshot
        ("Snapshots are written on every explicit save", Section 2).
        """
        self.auto_save(session)  # make sure everything is flushed first

        pending = list(self._review_action_repo.list_uncommitted_for_callset(session.callset.id))

        snapshot = Snapshot(
            id=uuid4(),
            callset_id=session.callset.id,
            created_at=datetime.now(timezone.utc),
            call_states=tuple(call_to_snapshot_entry(call) for call in session.list_calls()),
        )
        self._snapshot_repo.add(snapshot)

        action_ids: list[UUID] = [action.id for action in pending]
        if action_ids:
            self._review_action_repo.mark_committed(action_ids, snapshot.id)

        callset = session.callset
        callset.call_count = len(session.list_calls())
        callset.modified_at = datetime.now(timezone.utc)
        self._callset_repo.update(callset)

        session.mark_committed()
        return snapshot

    # --- internal helpers -------------------------------------------------

    def _sync_call(self, session: ReviewSession, call_id: UUID) -> None:
        """Reconcile the ``calls`` table row for ``call_id`` to match the
        session's current in-memory state — insert, update, or delete,
        whichever the current state (vs. the database's current state)
        calls for. Used after every edit and every undo/redo, so the
        ``calls`` table is never allowed to fall behind the in-memory
        session, regardless of action type."""
        if session.has_call(call_id):
            call = session.get_call(call_id)
            if self._call_repo.get(call_id) is None:
                self._call_repo.add(call)
            else:
                self._call_repo.update(call)
        else:
            if self._call_repo.get(call_id) is not None:
                self._call_repo.delete(call_id)
