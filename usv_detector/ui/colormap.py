"""A small, dependency-free colormap for rendering spectrogram magnitude
arrays to RGB.

Appendix A's technology stack lists PySide6 as the only GUI dependency —
no matplotlib — so this hand-rolls a perceptually-ordered dark-to-bright
colormap (similar in spirit to "inferno") instead of importing one.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

#: Hand-picked anchor colors approximating a perceptually-ordered
#: dark-purple -> orange -> pale-yellow ramp.
_ANCHORS = np.array(
    [
        [0, 0, 4],
        [40, 11, 84],
        [101, 21, 110],
        [159, 42, 99],
        [212, 72, 66],
        [245, 125, 21],
        [250, 193, 39],
        [252, 255, 164],
    ],
    dtype=np.float64,
)


def magnitude_to_rgb(magnitude: npt.NDArray[np.float64]) -> npt.NDArray[np.uint8]:
    """Map a 2D magnitude array to an ``(H, W, 3)`` uint8 RGB array.

    Normalizes per-call (min-max over the given array) so both quiet and
    loud chunks render with usable contrast — appropriate for a review
    tool where relative structure within the current view matters more
    than a calibrated absolute level shared across the whole recording.
    """
    finite = magnitude[np.isfinite(magnitude)]
    if finite.size == 0:
        return np.zeros((*magnitude.shape, 3), dtype=np.uint8)

    lo, hi = float(finite.min()), float(finite.max())
    if hi <= lo:
        normalized = np.zeros_like(magnitude)
    else:
        normalized = np.clip((magnitude - lo) / (hi - lo), 0.0, 1.0)
    normalized = np.nan_to_num(normalized, nan=0.0)

    n_anchors = _ANCHORS.shape[0]
    scaled = normalized * (n_anchors - 1)
    lower_idx = np.clip(np.floor(scaled).astype(np.int64), 0, n_anchors - 2)
    frac = (scaled - lower_idx)[..., np.newaxis]

    lower_colors = _ANCHORS[lower_idx]
    upper_colors = _ANCHORS[lower_idx + 1]
    rgb = lower_colors * (1 - frac) + upper_colors * frac
    return np.clip(rgb, 0, 255).astype(np.uint8)
