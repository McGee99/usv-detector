"""Serializable snapshot of one Call's mutable fields.

Used for ``ReviewAction.previous_state``/``new_state`` (per-edit audit
diffs, where the call's identity is already carried by the surrounding
``ReviewAction.call_id``) and, via :func:`call_to_snapshot_entry`, for
``Snapshot.call_states`` (a full per-CallSet capture at commit time, where
each entry *does* need to carry its own ``id`` since there's no external
field providing it). Keeping this serialization in one small module makes
the exact shape a single source of truth for both ``review/session.py``
and any downstream tooling reading snapshots/review_actions back out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from usv_detector.domain.entities import Call
from usv_detector.domain.enums import AcceptState


@dataclass(frozen=True, slots=True)
class CallState:
    """The mutable fields of a Call, at one point in time."""

    time_start_s: float
    time_end_s: float
    freq_min_hz: float
    freq_max_hz: float
    accept_state: AcceptState
    score: float | None = None
    label: str | None = None
    slope: float | None = None
    sinuosity: float | None = None
    power_db: float | None = None
    tonality: float | None = None

    @classmethod
    def from_call(cls, call: Call) -> CallState:
        return cls(
            time_start_s=call.time_start_s,
            time_end_s=call.time_end_s,
            freq_min_hz=call.freq_min_hz,
            freq_max_hz=call.freq_max_hz,
            accept_state=call.accept_state,
            score=call.score,
            label=call.label,
            slope=call.slope,
            sinuosity=call.sinuosity,
            power_db=call.power_db,
            tonality=call.tonality,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "time_start_s": self.time_start_s,
            "time_end_s": self.time_end_s,
            "freq_min_hz": self.freq_min_hz,
            "freq_max_hz": self.freq_max_hz,
            "accept_state": self.accept_state.value,
            "score": self.score,
            "label": self.label,
            "slope": self.slope,
            "sinuosity": self.sinuosity,
            "power_db": self.power_db,
            "tonality": self.tonality,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CallState:
        return cls(
            time_start_s=float(data["time_start_s"]),
            time_end_s=float(data["time_end_s"]),
            freq_min_hz=float(data["freq_min_hz"]),
            freq_max_hz=float(data["freq_max_hz"]),
            accept_state=AcceptState(data["accept_state"]),
            score=data.get("score"),
            label=data.get("label"),
            slope=data.get("slope"),
            sinuosity=data.get("sinuosity"),
            power_db=data.get("power_db"),
            tonality=data.get("tonality"),
        )

    def apply_to(self, call: Call) -> Call:
        """Return a copy of ``call`` with this state's fields applied.

        ``id``, ``callset_id``, and ``created_at`` are preserved;
        ``modified_at`` is bumped to now.
        """
        return replace(
            call,
            time_start_s=self.time_start_s,
            time_end_s=self.time_end_s,
            freq_min_hz=self.freq_min_hz,
            freq_max_hz=self.freq_max_hz,
            accept_state=self.accept_state,
            score=self.score,
            label=self.label,
            slope=self.slope,
            sinuosity=self.sinuosity,
            power_db=self.power_db,
            tonality=self.tonality,
            modified_at=datetime.now(timezone.utc),
        )

    def to_new_call(self, call_id: UUID, callset_id: UUID, created_at: datetime) -> Call:
        """Construct a brand-new Call from this state (used for ``draw`` and
        for reversing a ``delete``)."""
        return Call(
            id=call_id,
            callset_id=callset_id,
            time_start_s=self.time_start_s,
            time_end_s=self.time_end_s,
            freq_min_hz=self.freq_min_hz,
            freq_max_hz=self.freq_max_hz,
            accept_state=self.accept_state,
            score=self.score,
            label=self.label,
            slope=self.slope,
            sinuosity=self.sinuosity,
            power_db=self.power_db,
            tonality=self.tonality,
            created_at=created_at,
            modified_at=created_at,
        )


def call_to_snapshot_entry(call: Call) -> dict[str, Any]:
    """A ``Snapshot.call_states`` entry: ``CallState`` plus the call's own id.

    Distinct from ``CallState.to_dict()`` because a Snapshot entry has no
    external field carrying the call's identity (unlike a ReviewAction,
    where ``call_id`` is already present alongside ``previous_state``/
    ``new_state``).
    """
    return {"id": str(call.id), **CallState.from_call(call).to_dict()}
