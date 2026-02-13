"""
Import/export utilities for USV detection results.

Supports DeepSqueak-compatible CSV format for interoperability.
"""

import pandas as pd
from typing import List
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))
from usv_detector.core.detection import USVDetection


def export_to_csv(
    detections: List[USVDetection],
    output_path: str,
    deepsqueak_compatible: bool = True,
) -> None:
    """
    Export detections to CSV file.

    Args:
        detections: List of USVDetection objects
        output_path: Path to output CSV file
        deepsqueak_compatible: If True, use DeepSqueak column names
    """
    if not detections:
        print("No detections to export!")
        return
    
    # Convert detections to list of dicts
    data = [d.to_dict() for d in detections]
    df = pd.DataFrame(data)
    
    if deepsqueak_compatible:
        # Rename columns to match DeepSqueak format
        df = df.rename(columns={
            "start_time": "Begin Time (s)",
            "end_time": "End Time (s)",
            "min_freq_khz": "Low Freq (kHz)",
            "max_freq_khz": "High Freq (kHz)",
            "duration_ms": "Duration (ms)",
            "bandwidth_khz": "Bandwidth (kHz)",
            "peak_freq_khz": "Peak Freq (kHz)",
        })
        
        # Add Call Number column (1-indexed)
        df.insert(0, "Call Number", range(1, len(df) + 1))
        
        # Reorder columns to match DeepSqueak
        cols = [
            "Call Number",
            "Begin Time (s)",
            "End Time (s)",
            "Low Freq (kHz)",
            "High Freq (kHz)",
            "Duration (ms)",
            "Bandwidth (kHz)",
        ]
        
        # Add optional columns if they exist
        if "Peak Freq (kHz)" in df.columns:
            cols.append("Peak Freq (kHz)")
        if "confidence" in df.columns:
            cols.append("confidence")
        
        df = df[cols]
    
    # Save to CSV
    df.to_csv(output_path, index=False)
    print(f"✅ Exported {len(detections)} detections to {output_path}")


def import_from_csv(
    csv_path: str,
    deepsqueak_format: bool = True,
) -> List[USVDetection]:
    """
    Import detections from CSV file.
    """
    df = pd.read_csv(csv_path)
    
    if deepsqueak_format:
        # Map DeepSqueak column names to our format
        column_map = {
            "Begin Time (s)": "start_time",
            "End Time (s)": "end_time",
            "Low Freq (kHz)": "min_freq_khz",
            "High Freq (kHz)": "max_freq_khz",
            "Duration (ms)": "duration_ms",
            "Bandwidth (kHz)": "bandwidth_khz",
            "Peak Freq (kHz)": "peak_freq_khz",
        }
        df = df.rename(columns=column_map)
    
    detections = []
    for _, row in df.iterrows():
        det = USVDetection(
            start_time=row["start_time"],
            end_time=row["end_time"],
            min_freq=row["min_freq_khz"] * 1000,
            max_freq=row["max_freq_khz"] * 1000,
            duration_ms=row["duration_ms"],
            bandwidth_hz=row["bandwidth_khz"] * 1000,
            peak_freq=row.get("peak_freq_khz", None) * 1000 if "peak_freq_khz" in row else None,
            confidence=row.get("confidence", None),
        )
        detections.append(det)
    
    print(f"✅ Imported {len(detections)} detections from {csv_path}")
    return detections


def export_summary_report(
    detections: List[USVDetection],
    output_path: str,
    audio_duration_s: float,
    filename: str,
) -> None:
    """
    Export a human-readable summary report.
    """
    from usv_detector.core.detection import compute_detection_statistics
    
    stats = compute_detection_statistics(detections)
    
    with open(output_path, 'w') as f:
        f.write("=" * 60 + "\n")
        f.write("USV Detection Summary Report\n")
        f.write("=" * 60 + "\n\n")
        
        f.write(f"File: {filename}\n")
        f.write(f"Duration: {audio_duration_s:.2f} seconds\n\n")
        
        f.write("Detection Statistics:\n")
        f.write("-" * 40 + "\n")
        f.write(f"Total USVs detected: {stats['count']}\n")
        f.write(f"Call rate: {stats['call_rate_per_min']:.2f} calls/minute\n")
        f.write(f"Mean duration: {stats['mean_duration_ms']:.2f} ± {stats['std_duration_ms']:.2f} ms\n")
        f.write(f"Mean frequency: {stats['mean_freq_khz']:.2f} kHz\n")
        f.write(f"Mean bandwidth: {stats['mean_bandwidth_khz']:.2f} kHz\n\n")
        
        f.write("Individual Calls:\n")
        f.write("-" * 40 + "\n")
        for i, det in enumerate(detections, 1):
            f.write(f"\nCall {i}:\n")
            f.write(f"  Time: {det.start_time:.3f}s - {det.end_time:.3f}s\n")
            f.write(f"  Duration: {det.duration_ms:.2f} ms\n")
            f.write(f"  Frequency range: {det.min_freq/1000:.2f} - {det.max_freq/1000:.2f} kHz\n")
            if det.peak_freq:
                f.write(f"  Peak frequency: {det.peak_freq/1000:.2f} kHz\n")
    
    print(f"✅ Exported summary report to {output_path}")