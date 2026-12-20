"""Per-Channel Energy Normalization (ARCHITECTURE-5.md Section 6, step 6).

"PCEN is a single differentiable operation that handles both gain
normalization and dynamic range compression... CLAHE requires per-frame
tuning and introduces block artifacts. Percentile subtraction is fragile
under background noise variation." (Section 6, "Why PCEN").

Parameter naming note: the architecture spec uses the PCEN-paper notation
(``T`` time constant, ``alpha`` gain exponent, ``delta`` bias, ``r`` power
exponent). ``librosa.pcen`` uses different parameter names for the same
quantities: ``time_constant``, ``gain``, ``bias``, ``power``. This module's
public parameter names match the architecture spec; internally they are
passed through to librosa's differently-named equivalents.
"""

from __future__ import annotations

import librosa
import numpy as np
import numpy.typing as npt

#: Spec defaults (ARCHITECTURE-5.md Section 6): T=60ms, alpha=0.8, delta=10, r=0.25.
DEFAULT_TIME_CONSTANT_S = 0.060
DEFAULT_ALPHA = 0.8
DEFAULT_DELTA = 10.0
DEFAULT_R = 0.25
DEFAULT_EPS = 1e-6


def apply_pcen(
    magnitude: npt.NDArray[np.float64],
    sample_rate: int,
    hop_length: int,
    time_constant_s: float = DEFAULT_TIME_CONSTANT_S,
    alpha: float = DEFAULT_ALPHA,
    delta: float = DEFAULT_DELTA,
    r: float = DEFAULT_R,
    eps: float = DEFAULT_EPS,
) -> npt.NDArray[np.float64]:
    """Apply PCEN to a non-negative magnitude (or power) spectrogram.

    ``magnitude`` has shape ``(n_freq_bins, n_time_frames)`` — the same
    shape produced by :func:`usv_detector.audio.spectrogram.compute_stft`
    (after ``np.abs()``), cropped or uncropped. Operates along the time
    axis (axis=-1), consistent with ``librosa.pcen``'s default.

    ``time_constant_s`` maps to librosa's ``time_constant`` (seconds);
    ``alpha`` -> ``gain``; ``delta`` -> ``bias``; ``r`` -> ``power``.
    """
    if magnitude.ndim != 2:
        raise ValueError(f"expected a 2D (freq, time) spectrogram, got shape {magnitude.shape}")
    if np.any(magnitude < 0):
        raise ValueError("PCEN requires a non-negative input (magnitude or power spectrogram)")

    result: npt.NDArray[np.float64] = librosa.pcen(
        S=magnitude,
        sr=sample_rate,
        hop_length=hop_length,
        time_constant=time_constant_s,
        gain=alpha,
        bias=delta,
        power=r,
        eps=eps,
        axis=-1,
    )
    return result
