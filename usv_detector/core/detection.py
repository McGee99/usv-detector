"""
USV detection algorithms.

This module implements classical signal processing-based detection
(Phase 1) and will later include neural network-based methods (Phase 2).
"""

import torch
import numpy as np
from scipy import ndimage
from typing import List, Dict, Tuple
from dataclasses import dataclass


@dataclass
class USVDetection:
    """
    Represents a single detected USV call.
    """
    start_time: float
    end_time: float
    min_freq: float
    max_freq: float
    duration_ms: float
    bandwidth_hz: float
    peak_freq: float = None
    confidence: float = None

    def to_dict(self) -> Dict:
        """Convert to dictionary for CSV export."""
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "min_freq_khz": self.min_freq / 1000,
            "max_freq_khz": self.max_freq / 1000,
            "duration_ms": self.duration_ms,
            "bandwidth_khz": self.bandwidth_hz / 1000,
            "peak_freq_khz": self.peak_freq / 1000 if self.peak_freq else None,
            "confidence": self.confidence,
        }


def detect_usvs_classical(
    spectrogram: torch.Tensor,
    sample_rate: int = 250000,
    hop_length: int = 128,
    freq_min: float = 20000,
    freq_max: float = 120000,
    threshold_db: float = 1.5,
    min_duration_ms: float = 5,
    max_duration_ms: float = 300,
    min_bandwidth_hz: float = 3000,
) -> List[USVDetection]:
    """
    Detect USVs using classical signal processing (ContourUSV-inspired).
    
    Algorithm:
        1. Median noise floor subtraction (per frequency bin)
        2. Adaptive thresholding
        3. Connected component labeling
        4. Duration and frequency filtering
        5. Bounding box extraction
    """
    # Convert to numpy for scipy operations
    spec_np = spectrogram.cpu().numpy()
    
    # Step 1: Median noise floor subtraction (per frequency bin)
    noise_floor = np.median(spec_np, axis=1, keepdims=True)
    signal = spec_np - noise_floor
    
    # Step 2: Binary mask with threshold
    binary_mask = signal > threshold_db
    
    # Step 3: Connected component labeling
    labeled, num_features = ndimage.label(binary_mask)
    
    # Step 4: Extract region properties
    regions = ndimage.find_objects(labeled)
    
    # Calculate time and frequency resolutions
    time_per_frame = hop_length / sample_rate  # seconds per frame
    freq_bins = spec_np.shape[0]
    freq_per_bin = (freq_max - freq_min) / freq_bins  # Hz per bin
    
    detections = []
    
    # Step 5: Filter and create USVDetection objects
    for i, region in enumerate(regions):
        if region is None:
            continue
        
        freq_slice, time_slice = region
        
        # Calculate time bounds
        start_frame = time_slice.start
        end_frame = time_slice.stop
        start_time = start_frame * time_per_frame
        end_time = end_frame * time_per_frame
        duration_ms = (end_time - start_time) * 1000
        
        # Calculate frequency bounds
        min_freq_bin = freq_slice.start
        max_freq_bin = freq_slice.stop
        min_freq_hz = freq_min + min_freq_bin * freq_per_bin
        max_freq_hz = freq_min + max_freq_bin * freq_per_bin
        bandwidth_hz = max_freq_hz - min_freq_hz
        
        # Filter by duration
        if duration_ms < min_duration_ms or duration_ms > max_duration_ms:
            continue
        
        # Filter by bandwidth
        if bandwidth_hz < min_bandwidth_hz:
            continue
        
        # Calculate peak frequency (frequency with maximum energy)
        region_spec = spec_np[freq_slice, time_slice]
        peak_freq_bin = min_freq_bin + np.unravel_index(
            np.argmax(region_spec), region_spec.shape
        )[0]
        peak_freq_hz = freq_min + peak_freq_bin * freq_per_bin
        
        # Create detection
        detection = USVDetection(
            start_time=start_time,
            end_time=end_time,
            min_freq=min_freq_hz,
            max_freq=max_freq_hz,
            duration_ms=duration_ms,
            bandwidth_hz=bandwidth_hz,
            peak_freq=peak_freq_hz,
            confidence=1.0,  # Classical detection has binary confidence
        )
        
        detections.append(detection)
    
    return detections


def visualize_detections(
    spectrogram: torch.Tensor,
    detections: List[USVDetection],
    sample_rate: int = 250000,
    hop_length: int = 128,
    freq_min: float = 20000,
    freq_max: float = 120000,
    save_path: str = None,
    title: str = "USV Detections",
):
    """
    Visualize detections overlaid on spectrogram.
    """
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    
    # Convert spectrogram to numpy
    spec_np = spectrogram.cpu().numpy()
    
    # Calculate axes
    n_frames = spec_np.shape[1]
    time_axis = np.arange(n_frames) * hop_length / sample_rate
    freq_bins = spec_np.shape[0]
    freq_axis = np.linspace(freq_min / 1000, freq_max / 1000, freq_bins)
    
    # Create figure
    fig, ax = plt.subplots(figsize=(14, 6))
    
    # Plot spectrogram
    im = ax.imshow(
        spec_np,
        aspect='auto',
        origin='lower',
        cmap='viridis',
        extent=[time_axis[0], time_axis[-1], freq_axis[0], freq_axis[-1]]
    )
    
    # Overlay detection boxes
    for det in detections:
        rect = patches.Rectangle(
            (det.start_time, det.min_freq / 1000),
            det.end_time - det.start_time,
            (det.max_freq - det.min_freq) / 1000,
            linewidth=2,
            edgecolor='red',
            facecolor='none',
            alpha=0.8
        )
        ax.add_patch(rect)
    
    plt.colorbar(im, ax=ax, label='Normalized Amplitude (dB)')
    ax.set_xlabel('Time (s)')
    ax.set_ylabel('Frequency (kHz)')
    ax.set_title(f'{title} ({len(detections)} USVs detected)')
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Saved detection visualization to {save_path}")
    else:
        plt.show()
    
    plt.close()


def compute_detection_statistics(detections: List[USVDetection]) -> Dict:
    """
    Compute summary statistics for a list of detections.
    """
    if not detections:
        return {
            "count": 0,
            "mean_duration_ms": 0,
            "std_duration_ms": 0,
            "mean_freq_khz": 0,
            "mean_bandwidth_khz": 0,
        }
    
    durations = [d.duration_ms for d in detections]
    freqs = [d.peak_freq / 1000 for d in detections if d.peak_freq]
    bandwidths = [d.bandwidth_hz / 1000 for d in detections]
    
    # Calculate call rate (calls per minute)
    if detections:
        total_time = max(d.end_time for d in detections)
        call_rate = len(detections) / (total_time / 60) if total_time > 0 else 0
    else:
        call_rate = 0
    
    return {
        "count": len(detections),
        "mean_duration_ms": np.mean(durations),
        "std_duration_ms": np.std(durations),
        "mean_freq_khz": np.mean(freqs) if freqs else 0,
        "mean_bandwidth_khz": np.mean(bandwidths),
        "call_rate_per_min": call_rate,
    }