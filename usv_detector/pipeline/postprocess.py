"""Pure-function bounding box post-processing for raw detector output.

ARCHITECTURE-5.md Section 4: "postprocess.py # Box merging (pure function,
no I/O)." Section 5: "Models return raw detections; pipeline merges
overlapping boxes (NMS), filters by score threshold, and clamps to audio
bounds before creating Calls."

This module has **zero** I/O dependencies — no database, no filesystem. It
does depend on ``domain.detection.DetectionBox`` (a pure, zero-dependency
dataclass) rather than defining its own box type, so that ``models/`` can
also depend on ``DetectionBox`` without creating a ``models <-> pipeline``
circular import (see ``domain/detection.py`` for the full rationale). It
operates on ``DetectionBox``, not ``domain.entities.Call``, because raw
detections don't yet have identity (``id``, ``callset_id``) — that gets
assigned when the calling pipeline step turns merged boxes into ``Call``
rows.

Algorithm
---------
1. Drop boxes below ``score_threshold``.
2. Clamp every remaining box to ``[0, audio_duration_s] x [freq_min_hz, freq_max_hz]``.
3. Drop boxes that became degenerate (zero or negative area) after clamping.
4. Build an overlap graph: two boxes are connected if *both* their time-axis
   IoU and frequency-axis IoU meet their respective thresholds (two
   independent axis checks, not a single combined 2D IoU — a call that's
   merely adjacent in time but at a very different frequency should not be
   merged, and vice versa).
5. Cluster connected boxes (connected components) and merge each cluster
   into one box: the bounding union in time and frequency, the max score
   in the cluster, and the label of the highest-scoring box in the cluster.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from usv_detector.domain.detection import DetectionBox

DEFAULT_SCORE_THRESHOLD = 0.5
DEFAULT_TIME_IOU_THRESHOLD = 0.1
DEFAULT_FREQ_IOU_THRESHOLD = 0.1


def _clamp_box(
    box: DetectionBox,
    time_min_s: float,
    time_max_s: float,
    freq_min_hz: float,
    freq_max_hz: float,
) -> DetectionBox | None:
    """Clamp ``box`` to the given bounds; return ``None`` if it degenerates."""
    start = max(box.time_start_s, time_min_s)
    end = min(box.time_end_s, time_max_s)
    fmin = max(box.freq_min_hz, freq_min_hz)
    fmax = min(box.freq_max_hz, freq_max_hz)

    if end <= start or fmax <= fmin:
        return None

    return DetectionBox(
        time_start_s=start,
        time_end_s=end,
        freq_min_hz=fmin,
        freq_max_hz=fmax,
        score=box.score,
        label=box.label,
    )


def _pairwise_iou_1d(
    starts: npt.NDArray[np.float64], ends: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """Vectorized pairwise intersection-over-union along one axis.

    ``starts``/``ends`` are 1D arrays of length ``n``; returns an
    ``(n, n)`` matrix of IoU values.
    """
    start_i = starts[:, np.newaxis]
    end_i = ends[:, np.newaxis]
    start_j = starts[np.newaxis, :]
    end_j = ends[np.newaxis, :]

    intersection = np.maximum(0.0, np.minimum(end_i, end_j) - np.maximum(start_i, start_j))
    union = (end_i - start_i) + (end_j - start_j) - intersection

    iou: npt.NDArray[np.float64] = np.divide(
        intersection,
        union,
        out=np.zeros_like(intersection),
        where=union > 0,
    )
    return iou


def merge_boxes(
    boxes: Sequence[DetectionBox],
    *,
    score_threshold: float = DEFAULT_SCORE_THRESHOLD,
    time_iou_threshold: float = DEFAULT_TIME_IOU_THRESHOLD,
    freq_iou_threshold: float = DEFAULT_FREQ_IOU_THRESHOLD,
    audio_duration_s: float | None = None,
    freq_min_hz: float = 0.0,
    freq_max_hz: float = float("inf"),
) -> list[DetectionBox]:
    """Filter, clamp, and merge overlapping raw detection boxes.

    Pure function: no I/O, no randomness, no global state. Same input
    always produces the same output (aside from float non-associativity,
    which does not affect the result here since no reductions depend on
    iteration order beyond ``max``/``min``).

    Parameters
    ----------
    boxes:
        Raw detections, in any order.
    score_threshold:
        Boxes with ``score < score_threshold`` are dropped before
        clamping or merging.
    time_iou_threshold, freq_iou_threshold:
        Two independent overlap thresholds. Two boxes are merged only if
        *both* their time-axis IoU and frequency-axis IoU meet or exceed
        their respective threshold.
    audio_duration_s:
        Upper time bound for clamping. ``None`` means no upper time
        clamp (only ``0.0`` is enforced as the lower bound).
    freq_min_hz, freq_max_hz:
        Frequency bounds for clamping (defaults to no-op: ``[0, inf)``).

    Returns
    -------
    A list of merged :class:`DetectionBox`, sorted by ``time_start_s``.
    """
    if not boxes:
        return []

    time_upper = audio_duration_s if audio_duration_s is not None else float("inf")

    surviving: list[DetectionBox] = []
    for box in boxes:
        if box.score < score_threshold:
            continue
        clamped = _clamp_box(box, 0.0, time_upper, freq_min_hz, freq_max_hz)
        if clamped is not None:
            surviving.append(clamped)

    if not surviving:
        return []
    if len(surviving) == 1:
        return surviving

    starts = np.array([b.time_start_s for b in surviving], dtype=np.float64)
    ends = np.array([b.time_end_s for b in surviving], dtype=np.float64)
    fmins = np.array([b.freq_min_hz for b in surviving], dtype=np.float64)
    fmaxs = np.array([b.freq_max_hz for b in surviving], dtype=np.float64)
    scores = np.array([b.score for b in surviving], dtype=np.float64)

    time_iou = _pairwise_iou_1d(starts, ends)
    freq_iou = _pairwise_iou_1d(fmins, fmaxs)

    overlap = (time_iou >= time_iou_threshold) & (freq_iou >= freq_iou_threshold)
    np.fill_diagonal(overlap, False)

    n_clusters, labels = connected_components(
        csr_matrix(overlap), directed=False, connection="weak"
    )

    merged: list[DetectionBox] = []
    for cluster_id in range(n_clusters):
        member_indices = np.nonzero(labels == cluster_id)[0]
        best_index = member_indices[np.argmax(scores[member_indices])]
        merged.append(
            DetectionBox(
                time_start_s=float(starts[member_indices].min()),
                time_end_s=float(ends[member_indices].max()),
                freq_min_hz=float(fmins[member_indices].min()),
                freq_max_hz=float(fmaxs[member_indices].max()),
                score=float(scores[member_indices].max()),
                label=surviving[best_index].label,
            )
        )

    merged.sort(key=lambda box: box.time_start_s)
    return merged
