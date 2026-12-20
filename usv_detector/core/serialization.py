"""Serialization helpers: domain types <-> SQLite-storable primitives.

SQLite has no native UUID, enum, datetime, or JSON-object type. Every
repository funnels its field conversions through this module so the
mapping rules live in exactly one place:

- ``UUID``            <-> ``TEXT`` (``str(uuid)`` / ``UUID(text)``)
- ``datetime``         <-> ``TEXT`` (ISO 8601, via ``isoformat``/``fromisoformat``)
- ``Enum`` subclasses  <-> ``TEXT`` (``.value`` / ``EnumType(text)``)
- ``Mapping[str, Any]``<-> ``TEXT`` (``json.dumps``/``json.loads``)
- ``JobRunRefs``       <-> ``TEXT`` (JSON object per the locked reference schema)
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any, TypeVar
from uuid import UUID

from usv_detector.domain.entities import JobRunRefs

_EnumT = TypeVar("_EnumT")


def uuid_to_text(value: UUID) -> str:
    return str(value)


def text_to_uuid(value: str) -> UUID:
    return UUID(value)


def optional_uuid_to_text(value: UUID | None) -> str | None:
    return str(value) if value is not None else None


def optional_text_to_uuid(value: str | None) -> UUID | None:
    return UUID(value) if value is not None else None


def datetime_to_text(value: datetime) -> str:
    return value.isoformat()


def text_to_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def optional_datetime_to_text(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def optional_text_to_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value is not None else None


def enum_to_text(value: Any) -> str:
    """Serialize any ``str``-backed domain Enum to its stored value."""
    result = value.value
    assert isinstance(result, str)
    return result


def text_to_enum(enum_type: type[_EnumT], value: str) -> _EnumT:
    """Parse ``value`` into the given Enum type."""
    return enum_type(value)  # type: ignore[call-arg]


def json_to_text(value: Mapping[str, Any]) -> str:
    return json.dumps(dict(value), sort_keys=True)


def text_to_json(value: str) -> Mapping[str, Any]:
    result: Mapping[str, Any] = json.loads(value)
    return result


def uuid_tuple_to_json_list(values: tuple[UUID, ...]) -> list[str]:
    return [str(v) for v in values]


def json_list_to_uuid_tuple(values: Any) -> tuple[UUID, ...]:
    return tuple(UUID(v) for v in values)


def job_run_refs_to_text(refs: JobRunRefs) -> str:
    payload = {
        "recording_ids": uuid_tuple_to_json_list(refs.recording_ids),
        "callset_ids": uuid_tuple_to_json_list(refs.callset_ids),
        "model_ids": uuid_tuple_to_json_list(refs.model_ids),
    }
    return json.dumps(payload, sort_keys=True)


def text_to_job_run_refs(value: str) -> JobRunRefs:
    payload = json.loads(value)
    return JobRunRefs(
        recording_ids=json_list_to_uuid_tuple(payload.get("recording_ids", [])),
        callset_ids=json_list_to_uuid_tuple(payload.get("callset_ids", [])),
        model_ids=json_list_to_uuid_tuple(payload.get("model_ids", [])),
    )
