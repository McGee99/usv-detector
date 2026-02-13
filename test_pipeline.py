"""Quick test of audio pipeline"""
import torch
from usv_detector.core import audio, spectrogram

print("Creating synthetic USV...")
# Create a synthetic USV (frequency sweep from 50-80 kHz, 100ms long)
synthetic = spectrogram.create_synthetic_usv(
    duration_s=0.1,
    sample_rate=250000,
    freq_start=50000,
    freq_end=80000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)
print(f"Synthetic USV shape: {synthetic.shape}")

print("\nCreating spectrogram transform...")
# Create spectrogram transformer
spec_transform = spectrogram.USVSpectrogram(
    n_fft=1024,
    hop_length=128,
    sample_rate=250000,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)

print("Computing spectrogram...")
# Generate spectrogram
spec = spec_transform(synthetic)
print(f"Spectrogram shape: {spec.shape}")
print(f"Spectrogram range: [{spec.min():.2f}, {spec.max():.2f}]")

print("\n✅ Audio pipeline test successful!")
print(f"Using device: {synthetic.device}")
print("\nVisualizing spectrogram...")
spec_transform.visualize(spec, title="Synthetic USV - Frequency Sweep (50-80 kHz)")
