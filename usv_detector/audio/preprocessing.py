"""Orchestrates the full preprocessing pipeline from ARCHITECTURE-5.md Section 6:

    Raw WAV -> Bandpass filter -> Resample -> Chunked streaming
            -> STFT -> Crop to 20-120 kHz -> PCEN

Ordering note: the RAM-conservation goal behind "chunked streaming" only
holds if chunking happens *before* per-sample processing, so this module
reads bounded-size chunks first (:func:`usv_detector.audio.reader.iter_chunks`)
and applies bandpass filtering, resampling, STFT, cropping, and PCEN to
each chunk in turn — the same operations the spec's diagram lists, just
performed per-chunk rather than over the whole file at once.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from usv_detector.audio.filters import (
    DEFAULT_FILTER_ORDER,
    DEFAULT_HIGH_HZ,
    DEFAULT_LOW_HZ,
    DEFAULT_TARGET_SAMPLE_RATE,
    bandpass_filter,
    resample_if_needed,
)
from usv_detector.audio.pcen import (
    DEFAULT_ALPHA,
    DEFAULT_DELTA,
    DEFAULT_R,
    DEFAULT_TIME_CONSTANT_S,
    apply_pcen,
)
from usv_detector.audio.reader import (
    DEFAULT_CHUNK_SECONDS,
    DEFAULT_OVERLAP_SECONDS,
    iter_chunks,
)
from usv_detector.audio.spectrogram import (
    DEFAULT_CROP_HIGH_HZ,
    DEFAULT_CROP_LOW_HZ,
    DEFAULT_HOP_LENGTH,
    DEFAULT_N_FFT,
    SpectrogramResult,
    compute_channel_spectrograms,
)


@dataclass(frozen=True, slots=True)
class PreprocessedChunk:
    """The fully preprocessed (bandpass -> resample -> STFT -> crop -> PCEN)
    result for one streamed chunk, one :class:`SpectrogramResult` per channel."""

    chunk_index: int
    start_time_s: float
    sample_rate: int
    channel_spectrograms: tuple[SpectrogramResult, ...]


def preprocess_recording(
    path: Path,
    *,
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS,
    overlap_seconds: float = DEFAULT_OVERLAP_SECONDS,
    bandpass_low_hz: float = DEFAULT_LOW_HZ,
    bandpass_high_hz: float = DEFAULT_HIGH_HZ,
    filter_order: int = DEFAULT_FILTER_ORDER,
    target_sample_rate: int = DEFAULT_TARGET_SAMPLE_RATE,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
    crop_low_hz: float = DEFAULT_CROP_LOW_HZ,
    crop_high_hz: float = DEFAULT_CROP_HIGH_HZ,
    pcen_time_constant_s: float = DEFAULT_TIME_CONSTANT_S,
    pcen_alpha: float = DEFAULT_ALPHA,
    pcen_delta: float = DEFAULT_DELTA,
    pcen_r: float = DEFAULT_R,
) -> Iterator[PreprocessedChunk]:
    """Stream ``path`` and yield one :class:`PreprocessedChunk` per chunk.

    This is a generator: nothing is read into memory beyond one chunk (plus
    its overlap) at a time, regardless of total recording length.
    """
    for index, chunk in enumerate(
        iter_chunks(path, chunk_seconds=chunk_seconds, overlap_seconds=overlap_seconds)
    ):
        filtered = bandpass_filter(
            chunk.samples,
            chunk.sample_rate,
            low_hz=bandpass_low_hz,
            high_hz=bandpass_high_hz,
            order=filter_order,
        )
        resampled, sample_rate = resample_if_needed(
            filtered, chunk.sample_rate, target_sample_rate=target_sample_rate
        )
        spectrograms = compute_channel_spectrograms(
            resampled,
            sample_rate,
            n_fft=n_fft,
            hop_length=hop_length,
            crop_low_hz=crop_low_hz,
            crop_high_hz=crop_high_hz,
        )
        pcen_spectrograms = tuple(
            SpectrogramResult(
                freqs=spectrogram.freqs,
                times=spectrogram.times,
                magnitude=apply_pcen(
                    spectrogram.magnitude,
                    sample_rate,
                    hop_length,
                    time_constant_s=pcen_time_constant_s,
                    alpha=pcen_alpha,
                    delta=pcen_delta,
                    r=pcen_r,
                ),
            )
            for spectrogram in spectrograms
        )
        yield PreprocessedChunk(
            chunk_index=index,
            start_time_s=chunk.start_time_s,
            sample_rate=sample_rate,
            channel_spectrograms=pcen_spectrograms,
        )
