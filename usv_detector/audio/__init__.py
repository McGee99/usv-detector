"""Audio layer: file reading, validation, hashing, chunked spectrogram, PCEN.

Depends on ``usv_detector.domain`` (for the shared error hierarchy) plus
numpy, scipy, librosa, and soundfile. Never imports ``core``, ``models``,
``pipeline``, or ``ui`` (ARCHITECTURE-5.md Section 4's dependency rule).
"""

from usv_detector.audio.errors import AudioCorruptError, AudioError, AudioNotFoundError
from usv_detector.audio.filters import bandpass_filter, resample_if_needed
from usv_detector.audio.pcen import apply_pcen
from usv_detector.audio.preprocessing import PreprocessedChunk, preprocess_recording
from usv_detector.audio.reader import (
    AudioChunk,
    AudioMetadata,
    iter_chunks,
    read_metadata,
)
from usv_detector.audio.spectrogram import (
    SpectrogramResult,
    compute_channel_spectrograms,
    compute_stft,
    crop_to_frequency_range,
)
from usv_detector.audio.validator import (
    compute_sha256,
    validate_audio_file,
    verify_checksum,
)

__all__ = [
    "AudioChunk",
    "AudioCorruptError",
    "AudioError",
    "AudioMetadata",
    "AudioNotFoundError",
    "PreprocessedChunk",
    "SpectrogramResult",
    "apply_pcen",
    "bandpass_filter",
    "compute_channel_spectrograms",
    "compute_sha256",
    "compute_stft",
    "crop_to_frequency_range",
    "iter_chunks",
    "preprocess_recording",
    "read_metadata",
    "resample_if_needed",
    "validate_audio_file",
    "verify_checksum",
]
