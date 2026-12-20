"""Model layer: detector/denoiser definitions and inference.

Depends on ``domain`` and ``audio`` only (ARCHITECTURE-5.md Section 4's
dependency rule). Slice 1 ships only the classical detector; the neural
(EfficientNet+U-Net) detector and denoiser models arrive in Slice 3/4.
"""

from usv_detector.models.base import DetectionMetadata, Detector
from usv_detector.models.classical import ClassicalDetector

__all__ = ["ClassicalDetector", "DetectionMetadata", "Detector"]
