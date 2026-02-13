"""
Spectrogram generation module optimized for USV detection.

This module provides GPU-accelerated spectrogram computation using
linear frequency scaling (NOT mel scale) for ultrasonic frequencies.
"""

import torch
import torchaudio
import matplotlib.pyplot as plt
import numpy as np
from typing import Optional, Tuple


class USVSpectrogram:
    """
    GPU-accelerated spectrogram transform for ultrasonic vocalization detection.

    Uses linear frequency scaling (20-120 kHz) rather than mel scale to preserve
    frequency resolution in the ultrasonic range.
    """

    def __init__(
        self,
        n_fft: int = 1024,
        hop_length: int = 128,
        sample_rate: int = 250000,
        freq_min: float = 20000,
        freq_max: float = 120000,
        device: str = "cuda" if torch.cuda.is_available() else "cpu",
    ):
        """Initialize USV spectrogram transform."""
        self.n_fft = n_fft
        self.hop_length = hop_length
        self.sample_rate = sample_rate
        self.freq_min = freq_min
        self.freq_max = freq_max
        self.device = device

        # Initialize spectrogram transform
        self.spectrogram = torchaudio.transforms.Spectrogram(
            n_fft=n_fft,
            hop_length=hop_length,
            power=None,  # Return complex spectrogram
        ).to(device)

        # Compute frequency bin indices for cropping
        freq_bins = torch.fft.rfftfreq(n_fft, 1/sample_rate)
        self.freq_bin_min = (freq_bins >= freq_min).nonzero()[0].item()
        self.freq_bin_max = (freq_bins <= freq_max).nonzero()[-1].item() + 1

    def __call__(self, audio: torch.Tensor) -> torch.Tensor:
        """
        Generate normalized power spectrogram in dB scale.

        Args:
            audio: Audio tensor of shape (1, n_samples) or (n_samples,)

        Returns:
            Spectrogram tensor of shape (freq_bins, time_frames)
        """
        # Ensure audio is on correct device
        audio = audio.to(self.device)
        
        # Ensure audio is 2D (batch, samples)
        if audio.dim() == 1:
            audio = audio.unsqueeze(0)
        
        # Compute complex spectrogram
        spec_complex = self.spectrogram(audio)
        
        # Convert to power: magnitude^2
        spec_power = torch.abs(spec_complex) ** 2
        
        # Remove batch dimension if present
        if spec_power.dim() == 4:  # (batch, channel, freq, time)
            spec_power = spec_power.squeeze(0).squeeze(0)
        elif spec_power.dim() == 3:  # (batch, freq, time)
            spec_power = spec_power.squeeze(0)
        
        # Crop to frequency range of interest
        spec_power = spec_power[self.freq_bin_min:self.freq_bin_max, :]
        
        # Convert to dB scale with epsilon for numerical stability
        epsilon = 1e-10
        spec_db = 10 * torch.log10(spec_power + epsilon)
        
        # Normalize to zero mean, unit variance
        mean = spec_db.mean()
        std = spec_db.std()
        spec_normalized = (spec_db - mean) / (std + epsilon)
        
        return spec_normalized

    def visualize(
        self,
        spec: torch.Tensor,
        title: str = "USV Spectrogram",
        save_path: Optional[str] = None,
        figsize: Tuple[int, int] = (12, 6),
        cmap: str = "viridis",
    ) -> None:
        """Visualize spectrogram using matplotlib."""
        # Convert to numpy
        spec_np = spec.cpu().numpy()
        
        # Create time and frequency axes
        n_frames = spec_np.shape[1]
        time_axis = self.get_time_axis(n_frames)
        freq_axis = self.get_frequency_axis()
        
        # Create figure
        plt.figure(figsize=figsize)
        
        # Plot spectrogram
        plt.imshow(
            spec_np,
            aspect='auto',
            origin='lower',
            cmap=cmap,
            extent=[time_axis[0], time_axis[-1], freq_axis[0], freq_axis[-1]]
        )
        
        plt.colorbar(label='Normalized Amplitude (dB)')
        plt.xlabel('Time (s)')
        plt.ylabel('Frequency (kHz)')
        plt.title(title)
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Saved spectrogram to {save_path}")
        else:
            plt.show()
        
        plt.close()

    def get_time_axis(self, n_frames: int) -> np.ndarray:
        """Get time axis in seconds for n_frames."""
        time = np.arange(n_frames) * self.hop_length / self.sample_rate
        return time

    def get_frequency_axis(self) -> np.ndarray:
        """Get frequency axis in kHz for the cropped frequency range."""
        freq_bins = torch.fft.rfftfreq(self.n_fft, 1/self.sample_rate)
        freq_cropped = freq_bins[self.freq_bin_min:self.freq_bin_max]
        return freq_cropped.numpy() / 1000  # Convert to kHz


def create_synthetic_usv(
    duration_s: float = 0.1,
    sample_rate: int = 250000,
    freq_start: float = 50000,
    freq_end: float = 80000,
    device: str = "cuda" if torch.cuda.is_available() else "cpu",
) -> torch.Tensor:
    """
    Create a synthetic USV call for testing (frequency sweep).

    Args:
        duration_s: Duration in seconds
        sample_rate: Sample rate (Hz)
        freq_start: Starting frequency (Hz)
        freq_end: Ending frequency (Hz)
        device: Device for tensor

    Returns:
        Synthetic audio tensor of shape (1, n_samples)
    """
    # Create time array
    n_samples = int(sample_rate * duration_s)
    t = torch.linspace(0, duration_s, n_samples, device=device)
    
    # Create frequency sweep (chirp)
    # Instantaneous frequency: f(t) = freq_start + (freq_end - freq_start) * t / duration_s
    freq = torch.linspace(freq_start, freq_end, n_samples, device=device)
    
    # Compute phase by integrating frequency: phase = 2*pi * integral(f(t) dt)
    phase = 2 * np.pi * torch.cumsum(freq, dim=0) / sample_rate
    
    # Generate sinusoid
    synthetic = torch.sin(phase).unsqueeze(0)
    
    return synthetic