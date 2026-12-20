"""Exceptions raised by the audio layer.

Subclasses :class:`usv_detector.domain.errors.DomainError` so callers can
catch a single exception family regardless of which layer (core, audio,
pipeline) raised it, per the pattern established in
``usv_detector.core.errors``.
"""

from __future__ import annotations

from usv_detector.domain.errors import DomainError


class AudioError(DomainError):
    """Base class for all audio-layer errors."""


class AudioNotFoundError(AudioError):
    """Raised when an audio file's path does not exist on disk.

    Maps to ``Recording.status = MISSING`` (ARCHITECTURE-5.md Section 9,
    "Missing audio file" -> non-fatal, relink action offered).
    """


class AudioCorruptError(AudioError):
    """Raised when an audio file exists but cannot be read or validated.

    Covers: unreadable/unsupported container, channel/sample-rate that
    cannot be determined, or a SHA256 mismatch against a previously
    recorded checksum. Maps to ``Recording.status = CORRUPT``
    (ARCHITECTURE-5.md Section 9, "Corrupt audio file" -> non-fatal
    per-recording, batch continues).
    """
