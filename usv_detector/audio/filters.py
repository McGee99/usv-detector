"""Bandpass filtering and resampling (ARCHITECTURE-5.md Section 6, steps 1-2).

Both functions operate on ``(n_frames, n_channels)`` arrays and process
every channel independently ("Stereo and multi-channel supported (stored,
processed per-channel)", Section 3).
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import numpy.typing as npt
from scipy.signal import butter, resample_poly, sosfiltfilt

DEFAULT_LOW_HZ = 20_000.0
DEFAULT_HIGH_HZ = 125_000.0
DEFAULT_FILTER_ORDER = 5
DEFAULT_TARGET_SAMPLE_RATE = 250_000


def bandpass_filter(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    low_hz: float = DEFAULT_LOW_HZ,
    high_hz: float = DEFAULT_HIGH_HZ,
    order: int = DEFAULT_FILTER_ORDER,
) -> npt.NDArray[np.float64]:
    """Zero-phase Butterworth bandpass filter, applied per channel.

    Uses ``sosfiltfilt`` (zero-phase, second-order-sections) rather than a
    single forward pass so call onset/offset timing is not shifted by
    filter group delay — timing precision matters downstream for
    ``Call.time_start_s`` / ``time_end_s``.

    ``samples`` may be 1D (mono, shape ``(n_frames,)``) or 2D (shape
    ``(n_frames, n_channels)``); the return shape matches the input.

    Raises ``ValueError`` if ``high_hz`` is not strictly below the
    Nyquist frequency for ``sample_rate``.
    """
    nyquist = sample_rate / 2.0
    if high_hz >= nyquist:
        high_hz = nyquist - 1.0
    if not (0 < low_hz < high_hz < nyquist):
        raise ValueError(
            f"Require 0 < low_hz < high_hz < nyquist ({nyquist} Hz); "
            f"got low_hz={low_hz}, high_hz={high_hz}, sample_rate={sample_rate}"
        )

    sos = butter(order, [low_hz, high_hz], btype="bandpass", fs=sample_rate, output="sos")

    is_1d = samples.ndim == 1
    data = samples[:, np.newaxis] if is_1d else samples

    filtered = np.empty_like(data)
    for channel in range(data.shape[1]):
        filtered[:, channel] = sosfiltfilt(sos, data[:, channel])

    result: npt.NDArray[np.float64] = filtered[:, 0] if is_1d else filtered
    return result


def resample_if_needed(
    samples: npt.NDArray[np.float64],
    sample_rate: int,
    target_sample_rate: int = DEFAULT_TARGET_SAMPLE_RATE,
) -> tuple[npt.NDArray[np.float64], int]:
    """Resample to ``target_sample_rate`` if ``sample_rate`` differs.

    Uses ``scipy.signal.resample_poly`` (polyphase FIR resampling) with an
    exact rational up/down ratio derived via ``Fraction``, which is both
    faster and less prone to ringing artifacts than FFT-based resampling
    for the large up/down ratios typical of rodent USV recordings (e.g.
    192 kHz -> 250 kHz).

    Returns ``(samples, sample_rate)`` unchanged if no resampling is
    needed, so callers can always use the returned sample rate without
    branching.
    """
    if sample_rate == target_sample_rate:
        return samples, sample_rate

    ratio = Fraction(target_sample_rate, sample_rate).limit_denominator(1000)
    up, down = ratio.numerator, ratio.denominator

    is_1d = samples.ndim == 1
    data = samples[:, np.newaxis] if is_1d else samples

    resampled = resample_poly(data, up, down, axis=0)

    result: npt.NDArray[np.float64] = resampled[:, 0] if is_1d else resampled
    return result, target_sample_rate
