"""STFT and linear-frequency cropping (ARCHITECTURE-5.md Section 6, steps 4-5).

Deliberately linear frequency, never mel: "Mel scale compresses the
20-120 kHz range where USVs occur. Linear frequency is required for
correct USV detection and is the standard in ContourUSV, SqueakOut, and
VocalMat." (Section 6).
"""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
import numpy.typing as npt

DEFAULT_N_FFT = 512
DEFAULT_HOP_LENGTH = 128
DEFAULT_CROP_LOW_HZ = 20_000.0
DEFAULT_CROP_HIGH_HZ = 120_000.0


@dataclass(frozen=True, slots=True)
class SpectrogramResult:
    """A linear-frequency magnitude spectrogram for one channel.

    ``magnitude`` has shape ``(n_freq_bins, n_time_frames)``. ``freqs`` and
    ``times`` are the bin-center coordinates in Hz and seconds
    respectively, already restricted to the cropped range.
    """

    freqs: npt.NDArray[np.float64]
    times: npt.NDArray[np.float64]
    magnitude: npt.NDArray[np.float64]


def compute_stft(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64], npt.NDArray[np.complex128]]:
    """Compute a linear-frequency STFT of a single-channel signal.

    Returns ``(freqs, times, stft)`` where ``stft`` is complex-valued with
    shape ``(n_fft // 2 + 1, n_frames)``. Uses a Hamming window per
    Section 6's preprocessing pipeline.
    """
    if samples.ndim != 1:
        raise ValueError(f"compute_stft expects a 1D (mono) signal, got shape {samples.shape}")

    stft = librosa.stft(
        y=np.asarray(samples, dtype=np.float64),
        n_fft=n_fft,
        hop_length=hop_length,
        win_length=n_fft,
        window="hamming",
        center=True,
    )
    freqs = librosa.fft_frequencies(sr=sample_rate, n_fft=n_fft)
    times = librosa.frames_to_time(
        np.arange(stft.shape[1]), sr=sample_rate, hop_length=hop_length, n_fft=n_fft
    )
    return freqs, times, stft


def crop_to_frequency_range(
    freqs: npt.NDArray[np.float64],
    spectrogram: npt.NDArray[np.float64],
    low_hz: float = DEFAULT_CROP_LOW_HZ,
    high_hz: float = DEFAULT_CROP_HIGH_HZ,
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Restrict ``spectrogram`` (and its ``freqs`` axis) to ``[low_hz, high_hz]``.

    ``spectrogram`` may be a magnitude, power, or PCEN-normalized array —
    cropping happens along axis 0 (frequency), so this works identically
    before or after PCEN.
    """
    if low_hz >= high_hz:
        raise ValueError(f"low_hz ({low_hz}) must be less than high_hz ({high_hz})")

    mask = (freqs >= low_hz) & (freqs <= high_hz)
    return freqs[mask], spectrogram[mask, :]


def compute_channel_spectrograms(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
    crop_low_hz: float = DEFAULT_CROP_LOW_HZ,
    crop_high_hz: float = DEFAULT_CROP_HIGH_HZ,
) -> list[SpectrogramResult]:
    """Compute a cropped linear-frequency magnitude spectrogram per channel.

    ``samples`` has shape ``(n_frames, n_channels)`` (as produced by
    :func:`usv_detector.audio.reader.iter_chunks`). Each channel is
    processed independently (Section 3: "processed per-channel").
    """
    if samples.ndim != 2:
        raise ValueError(f"expected shape (n_frames, n_channels), got {samples.shape}")

    results: list[SpectrogramResult] = []
    for channel in range(samples.shape[1]):
        freqs, times, stft = compute_stft(
            samples[:, channel], sample_rate, n_fft=n_fft, hop_length=hop_length
        )
        magnitude = np.abs(stft)
        cropped_freqs, cropped_magnitude = crop_to_frequency_range(
            freqs, magnitude, low_hz=crop_low_hz, high_hz=crop_high_hz
        )
        results.append(
            SpectrogramResult(freqs=cropped_freqs, times=times, magnitude=cropped_magnitude)
        )
    return results
