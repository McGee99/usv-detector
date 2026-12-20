"""Pipeline orchestration: detection, denoising, export, box post-processing.

``postprocess`` and ``detection`` are implemented in this slice;
``denoising.py`` and ``export.py`` come later per the Slice roadmap
(Slice 4).
"""

from usv_detector.domain.detection import DetectionBox
from usv_detector.pipeline.detection import (
    DetectionJobResult,
    RecordingDetectionResult,
    run_detection,
)
from usv_detector.pipeline.postprocess import merge_boxes

__all__ = [
    "DetectionBox",
    "DetectionJobResult",
    "RecordingDetectionResult",
    "merge_boxes",
    "run_detection",
]
