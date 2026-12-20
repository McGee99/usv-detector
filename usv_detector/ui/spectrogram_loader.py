"""Loads a full recording's spectrogram for review display.

``audio.preprocessing.preprocess_recording`` deliberately yields
overlapping chunks (200ms overlap, for correct windowing at chunk
boundaries during detection) — but the Review screen wants one flat,
contiguous image. This module stitches chunks together, de-duplicating
the overlapped region of each chunk after the first.

This is a UI-layer concern, not an audio/pipeline one: production
detection never needs a de-duplicated view, only the human-facing display
does.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import numpy.typing as npt

from usv_detector.audio.preprocessing import preprocess_recording


def load_channel_spectrogram(
    audio_path: Path, channel_index: int = 0
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Return ``(freqs, times, magnitude)`` for one channel, covering the
    entire recording, with chunk-overlap regions de-duplicated.

    ``magnitude`` has shape ``(len(freqs), len(times))``. Returns empty
    arrays if the recording has no chunks (e.g. zero-length audio).
    """
    freqs: npt.NDArray[np.float64] | None = None
    times_parts: list[npt.NDArray[np.float64]] = []
    magnitude_parts: list[npt.NDArray[np.float64]] = []
    last_time_seen = float("-inf")

    for chunk in preprocess_recording(audio_path):
        spectrogram = chunk.channel_spectrograms[channel_index]
        absolute_times = spectrogram.times + chunk.start_time_s
        if freqs is None:
            freqs = spectrogram.freqs

        keep_mask = absolute_times > last_time_seen
        if not np.any(keep_mask):
            continue

        times_parts.append(absolute_times[keep_mask])
        magnitude_parts.append(spectrogram.magnitude[:, keep_mask])
        last_time_seen = float(absolute_times[keep_mask].max())

    if freqs is None:
        return np.array([]), np.array([]), np.zeros((0, 0))

    times = np.concatenate(times_parts)
    magnitude = np.concatenate(magnitude_parts, axis=1)
    return freqs, times, magnitude
