"""
Audio loading and preprocessing module.

This module provides functions for loading audio files and applying
bandpass filters optimized for ultrasonic vocalization detection.
"""

import torch
import torchaudio
import numpy as np
from scipy import signal
from typing import Tuple, Optional


def load_audio(
    filepath: str,
    sample_rate: int = 250000,
    mono: bool = True,
    device: str = "cuda" if torch.cuda.is_available() else "cpu",
) -> Tuple[torch.Tensor, int]:
    """
    Load audio file and resample if necessary.

    Args:
        filepath: Path to the audio file (.wav, .flac, etc.)
        sample_rate: Target sample rate (Hz). Default 250000 for USVs.
        mono: If True, convert stereo to mono by averaging channels
        device: Device to load tensor to ('cuda' or 'cpu')

    Returns:
        Tuple of (audio_tensor, sample_rate)
        - audio_tensor: Shape (1, n_samples) on specified device
        - sample_rate: Actual sample rate of the loaded audio

    Example:
        >>> audio, sr = load_audio('recording.wav')
        >>> print(audio.shape, sr)
        torch.Size([1, 62500000]) 250000
    """
    # Load audio file
    audio, sr = torchaudio.load(filepath)
    
    # Convert to mono if stereo
    if mono and audio.shape[0] > 1:
        audio = audio.mean(dim=0, keepdim=True)
    
    # Resample if needed
    if sr != sample_rate:
        resampler = torchaudio.transforms.Resample(sr, sample_rate)
        audio = resampler(audio)
        sr = sample_rate
    
    # Move to device (GPU or CPU)
    audio = audio.to(device)
    
    return audio, sr


def bandpass_filter(
    audio: torch.Tensor,
    sample_rate: int = 250000,
    low_freq: float = 20000,
    high_freq: float = 125000,
    order: int = 5,
) -> torch.Tensor:
    """
    Apply Butterworth bandpass filter to isolate USV frequency range.

    Args:
        audio: Audio tensor of shape (1, n_samples) or (n_samples,)
        sample_rate: Sample rate of the audio (Hz)
        low_freq: Lower cutoff frequency (Hz). Default 20 kHz.
        high_freq: Upper cutoff frequency (Hz). Default 125 kHz.
        order: Filter order. Default 5 (10th order bandpass).

    Returns:
        Filtered audio tensor with same shape as input

    Example:
        >>> audio, sr = load_audio('recording.wav')
        >>> filtered = bandpass_filter(audio, sr)
        >>> print(filtered.shape)
        torch.Size([1, 62500000])

    Note:
        Uses scipy.signal.butter with output='sos' for numerical stability.
        This is critical for high-frequency filters like USV detection.
    """
    # Store original device
    device = audio.device
    
    # Compute Nyquist frequency
    nyquist = sample_rate / 2
    
    # Normalize frequencies
    low_norm = low_freq / nyquist
    high_norm = high_freq / nyquist
    
    # Design Butterworth bandpass filter using SOS (second-order sections)
    sos = signal.butter(order, [low_norm, high_norm], btype='band', output='sos')
    
    # Convert to numpy, apply filter, convert back to torch
    audio_np = audio.cpu().numpy()
    filtered_np = signal.sosfilt(sos, audio_np)
    filtered = torch.from_numpy(filtered_np).float().to(device)
    
    return filtered


def preprocess_audio(
    filepath: str,
    sample_rate: int = 250000,
    bandpass: bool = True,
    low_freq: float = 20000,
    high_freq: float = 125000,
    device: str = "cuda" if torch.cuda.is_available() else "cpu",
) -> Tuple[torch.Tensor, int]:
    """
    Load and preprocess audio file for USV detection (convenience function).

    Args:
        filepath: Path to audio file
        sample_rate: Target sample rate (Hz)
        bandpass: If True, apply bandpass filter
        low_freq: Lower cutoff frequency (Hz)
        high_freq: Upper cutoff frequency (Hz)
        device: Device to load tensor to

    Returns:
        Tuple of (preprocessed_audio, sample_rate)

    Example:
        >>> audio, sr = preprocess_audio('recording.wav')
        >>> # Audio is now loaded, filtered, and ready for spectrogram
    """
    # Load audio
    audio, sr = load_audio(filepath, sample_rate=sample_rate, device=device)
    
    # Apply bandpass filter if requested
    if bandpass:
        audio = bandpass_filter(audio, sample_rate=sr, low_freq=low_freq, high_freq=high_freq)
    
    return audio, sr