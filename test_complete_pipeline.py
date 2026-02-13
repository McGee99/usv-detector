"""Complete end-to-end pipeline test with CSV export"""
import torch
from usv_detector.core import spectrogram, detection
from usv_detector.io import export

print("="*60)
print("COMPLETE PIPELINE TEST")
print("="*60)

# Step 1: Create synthetic USV
print("\n[1/5] Creating synthetic USV...")
synthetic = spectrogram.create_synthetic_usv(
    duration_s=0.1,
    sample_rate=250000,
    freq_start=50000,
    freq_end=80000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)
print(f"  ✓ Generated {synthetic.shape[1]} samples on {synthetic.device}")

# Step 2: Generate spectrogram
print("\n[2/5] Computing spectrogram...")
spec_transform = spectrogram.USVSpectrogram(
    n_fft=1024,
    hop_length=128,
    sample_rate=250000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)
spec = spec_transform(synthetic)
print(f"  ✓ Spectrogram shape: {spec.shape}")

# Step 3: Detect USVs
print("\n[3/5] Detecting USVs...")
detections = detection.detect_usvs_classical(
    spec,
    sample_rate=250000,
    hop_length=128,
    freq_min=20000,
    freq_max=120000,
    threshold_db=1.5
)
print(f"  ✓ Found {len(detections)} USV(s)")

# Step 4: Export to CSV
print("\n[4/5] Exporting to CSV...")
export.export_to_csv(
    detections,
    output_path="test_detections.csv",
    deepsqueak_compatible=True
)

# Step 5: Export summary report
print("\n[5/5] Generating summary report...")
export.export_summary_report(
    detections,
    output_path="test_report.txt",
    audio_duration_s=0.1,
    filename="synthetic_usv.wav"
)

print("\n" + "="*60)
print("✅ PIPELINE TEST COMPLETE!")
print("="*60)
print("\nGenerated files:")
print("  - test_detections.csv (DeepSqueak-compatible)")
print("  - test_report.txt (human-readable summary)")
print("\nYou can now process real USV recordings!")