"""Classical (ContourUSV-inspired) detector — no ML, hardware-agnostic.

ARCHITECTURE-5.md Section 6, "Classical path (ContourUSV-inspired)":
"PCEN -> adaptive thresholding -> connected component labeling ->
duration/bandwidth filtering. No ML. Hardware-agnostic. ~85-90% accuracy.
Default for Slice 1."
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
from scipy import ndimage

from usv_detector.audio.spectrogram import SpectrogramResult
from usv_detector.domain.detection import DetectionBox
from usv_detector.models.base import DetectionMetadata

#: threshold = median(magnitude) + threshold_k * robust_sigma(magnitude).
#: "Adaptive" in the ContourUSV sense: recomputed per chunk from that
#: chunk's own noise floor rather than a single fixed constant, so it
#: tracks slowly varying background noise levels across a recording.
DEFAULT_THRESHOLD_K = 3.0
DEFAULT_MIN_DURATION_S = 0.001
DEFAULT_MIN_BANDWIDTH_HZ = 1_000.0
#: Divides peak signal-to-threshold ratio to map it into a roughly
#: [0, 1] confidence score; a peak exactly at ``score_scale`` times the
#: threshold saturates to score 1.0.
DEFAULT_SCORE_SCALE = 6.0

#: Scales MAD (median absolute deviation) to be a consistent estimator of
#: standard deviation under a Gaussian noise assumption.
_MAD_TO_SIGMA = 1.4826


def _robust_sigma(values: npt.NDArray[np.float64]) -> float:
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median)))
    # Epsilon floor guards against a degenerate all-zero (pure silence)
    # chunk, where mad == 0 would otherwise make every value "above
    # threshold" at the first positive noise sample.
    return max(_MAD_TO_SIGMA * mad, 1e-9)


def _frame_duration(times: npt.NDArray[np.float64]) -> float:
    """Duration spanned by one STFT frame, for closing box extents.

    Falls back to 0.0 for a single-frame spectrogram (frame spacing can't
    be inferred from one sample).
    """
    if len(times) > 1:
        return float(times[1] - times[0])
    return 0.0


class ClassicalDetector:
    """Adaptive-threshold + connected-component USV detector.

    Conforms to :class:`usv_detector.models.base.Detector`. Operates
    entirely on one channel's PCEN-normalized magnitude spectrogram for
    one chunk; has no state between calls.
    """

    def __init__(
        self,
        threshold_k: float = DEFAULT_THRESHOLD_K,
        min_duration_s: float = DEFAULT_MIN_DURATION_S,
        min_bandwidth_hz: float = DEFAULT_MIN_BANDWIDTH_HZ,
        score_scale: float = DEFAULT_SCORE_SCALE,
    ) -> None:
        self._threshold_k = threshold_k
        self._min_duration_s = min_duration_s
        self._min_bandwidth_hz = min_bandwidth_hz
        self._score_scale = score_scale

    @property
    def name(self) -> str:
        return "classical-contour-v1"

    def detect(
        self, spectrogram: SpectrogramResult, metadata: DetectionMetadata
    ) -> list[DetectionBox]:
        magnitude = spectrogram.magnitude
        if magnitude.size == 0:
            return []

        threshold = float(np.median(magnitude)) + self._threshold_k * _robust_sigma(
            magnitude.ravel()
        )

        binary_mask = magnitude > threshold
        if not np.any(binary_mask):
            return []

        # 8-connectivity (diagonal adjacency included): USV contours sweep
        # continuously in time+frequency and commonly step diagonally
        # between adjacent STFT bins frame-to-frame.
        structure = ndimage.generate_binary_structure(2, 2)
        labeled, num_components = ndimage.label(binary_mask, structure=structure)

        freqs = spectrogram.freqs
        times = spectrogram.times
        freq_bin_width = float(freqs[1] - freqs[0]) if len(freqs) > 1 else 0.0
        frame_duration = _frame_duration(times)

        boxes: list[DetectionBox] = []
        for component_id in range(1, num_components + 1):
            freq_indices, time_indices = np.nonzero(labeled == component_id)

            time_start_s = float(times[time_indices.min()])
            time_end_s = float(times[time_indices.max()]) + frame_duration
            freq_min_hz = float(freqs[freq_indices.min()])
            freq_max_hz = float(freqs[freq_indices.max()]) + freq_bin_width

            duration_s = time_end_s - time_start_s
            bandwidth_hz = freq_max_hz - freq_min_hz
            if duration_s < self._min_duration_s or bandwidth_hz < self._min_bandwidth_hz:
                continue

            component_peak = float(magnitude[freq_indices, time_indices].max())
            peak_ratio = component_peak / threshold if threshold > 0 else component_peak
            score = float(np.clip(peak_ratio / self._score_scale, 0.0, 1.0))

            boxes.append(
                DetectionBox(
                    time_start_s=time_start_s,
                    time_end_s=time_end_s,
                    freq_min_hz=freq_min_hz,
                    freq_max_hz=freq_max_hz,
                    score=score,
                    label=None,
                )
            )

        return boxes
