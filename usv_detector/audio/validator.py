"""Audio file validation and checksum hashing.

Two independent concerns live here: (1) computing/verifying the SHA256
checksum used for Recording immutability (ARCHITECTURE-5.md Section 2:
"computed at import, verified on load"), and (2) confirming a path is a
readable, valid audio file before anything downstream (metadata reading,
chunked streaming) touches it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import soundfile as sf

from usv_detector.audio.errors import AudioCorruptError, AudioNotFoundError

#: Read the file in fixed-size chunks while hashing, to keep RAM flat
#: regardless of file size (recordings can be many GB).
_HASH_CHUNK_BYTES = 1 << 20  # 1 MiB


def compute_sha256(path: Path) -> str:
    """Compute the SHA256 checksum of the raw bytes at ``path``.

    Raises :class:`AudioNotFoundError` if ``path`` does not exist.
    """
    if not path.is_file():
        raise AudioNotFoundError(f"Audio file not found: {path}")

    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(_HASH_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(path: Path, expected_sha256: str) -> bool:
    """Return whether ``path``'s current SHA256 matches ``expected_sha256``.

    Does not raise on mismatch — callers decide what a mismatch means
    (e.g. flag the Recording as corrupt). Still raises
    :class:`AudioNotFoundError` if the file itself is missing, since a
    checksum can't be computed at all in that case.
    """
    return compute_sha256(path) == expected_sha256


def validate_audio_file(path: Path) -> None:
    """Confirm ``path`` exists and is a readable audio file.

    Raises :class:`AudioNotFoundError` if the path does not exist, or
    :class:`AudioCorruptError` if the file exists but cannot be opened as
    audio (unsupported/corrupt container, zero-length, unreadable header).
    Callers should treat either exception as non-fatal per-recording
    (ARCHITECTURE-5.md Section 9) and continue processing other files.
    """
    if not path.is_file():
        raise AudioNotFoundError(f"Audio file not found: {path}")

    try:
        with sf.SoundFile(str(path)) as handle:
            if handle.frames <= 0:
                raise AudioCorruptError(f"Audio file has zero frames: {path}")
            if handle.samplerate <= 0:
                raise AudioCorruptError(f"Audio file has invalid sample rate: {path}")
            if handle.channels <= 0:
                raise AudioCorruptError(f"Audio file has invalid channel count: {path}")
    except AudioCorruptError:
        raise
    except sf.LibsndfileError as exc:
        raise AudioCorruptError(f"Audio file could not be read: {path} ({exc})") from exc
    except RuntimeError as exc:
        # soundfile raises plain RuntimeError for some malformed-header cases
        raise AudioCorruptError(f"Audio file could not be read: {path} ({exc})") from exc
