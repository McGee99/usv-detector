"""Basic tests to verify package setup."""

import pytest


def test_package_import():
    """Test that the main package can be imported."""
    import usv_detector
    assert usv_detector.__version__ == "0.1.0"


def test_core_import():
    """Test that the core subpackage can be imported."""
    from usv_detector import core
    assert core is not None


def test_dependencies():
    """Test that all required dependencies are available."""
    import torch
    import torchaudio
    import numpy
    import scipy
    import librosa
    import soundfile
    import pandas
    import matplotlib
    
    # Verify PyTorch setup
    assert torch.__version__ >= "2.0.0"
    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"CUDA device: {torch.cuda.get_device_name(0)}")


if __name__ == "__main__":
    # Run tests when executed directly
    test_package_import()
    test_core_import()
    test_dependencies()
    print("\n✅ All basic tests passed!")
