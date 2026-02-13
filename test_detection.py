"""Test USV detection on synthetic call"""
import torch
from usv_detector.core import spectrogram, detection

print("Creating synthetic USV...")
synthetic = spectrogram.create_synthetic_usv(
    duration_s=0.1,
    sample_rate=250000,
    freq_start=50000,
    freq_end=80000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)

print("Computing spectrogram...")
spec_transform = spectrogram.USVSpectrogram(
    n_fft=1024,
    hop_length=128,
    sample_rate=250000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)
spec = spec_transform(synthetic)

print("Detecting USVs...")
detections = detection.detect_usvs_classical(
    spec,
    sample_rate=250000,
    hop_length=128,
    freq_min=20000,
    freq_max=120000,
    threshold_db=1.5
)

print(f"\n✅ Found {len(detections)} USV(s)!")

for i, det in enumerate(detections):
    print(f"\nUSV {i+1}:")
    print(f"  Time: {det.start_time:.3f}s - {det.end_time:.3f}s")
    print(f"  Duration: {det.duration_ms:.1f} ms")
    print(f"  Frequency: {det.min_freq/1000:.1f} - {det.max_freq/1000:.1f} kHz")
    print(f"  Peak: {det.peak_freq/1000:.1f} kHz")

print("\nComputing statistics...")
stats = detection.compute_detection_statistics(detections)
for key, value in stats.items():
    print(f"  {key}: {value:.2f}")

print("\nVisualizing detections...")
detection.visualize_detections(
    spec,
    detections,
    sample_rate=250000,
    hop_length=128,
    freq_min=20000,
    freq_max=120000,
    title="Synthetic USV Detection Test"
)