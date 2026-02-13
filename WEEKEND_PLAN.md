# Weekend Implementation Plan - February 15-16, 2026

## Saturday Morning (3 hours) - ✅ COMPLETE

- [x] Create repo directory structure
- [x] Set up pyproject.toml with dependencies
- [x] Create conda/pixi environment setup
- [x] Configure development tools (ruff, pytest)
- [x] Write minimal __init__.py files
- [x] Create basic tests

## Saturday Afternoon (4 hours) - Core Audio Pipeline

### Goal
Load audio files, apply bandpass filter, output numpy arrays/PyTorch tensors

### Tasks
1. **Implement `usv_detector/core/audio.py`:**
   - Function: `load_audio(filepath, sample_rate=250000)` 
   - Function: `bandpass_filter(audio, low_freq=20000, high_freq=125000, order=5)`
   - Use `torchaudio.load()` for loading
   - Use `scipy.signal.butter()` with `output='sos'` for filter
   - Return both numpy arrays and PyTorch tensors

2. **Implement `usv_detector/core/spectrogram.py`:**
   - Class: `USVSpectrogram(n_fft=1024, hop_length=128, sample_rate=250000)`
   - GPU-accelerated using `torchaudio.transforms.Spectrogram`
   - Convert to power → dB scale → normalize (zero-mean, unit-variance)
   - Function: `visualize_spectrogram(spec, save_path=None)` using matplotlib

3. **Create notebook: `notebooks/01_audio_pipeline_test.ipynb`**
   - Load a synthetic USV recording (or real if available)
   - Visualize raw waveform
   - Apply bandpass filter
   - Generate and visualize spectrogram
   - Confirm USVs are visible (should see distinct calls at 40-80 kHz)

### Test Data Options
- **Option 1**: Generate synthetic USV (pure tone sweeps)
- **Option 2**: Download VocalMat dataset from OSF: https://osf.io/bk2uj/
- **Option 3**: Use USVSEG test dataset (if available)

### Success Criteria
- Load .wav file without errors
- Spectrogram shows frequency range 20-120 kHz clearly
- Can see distinct USV calls in the spectrogram
- Processing runs on GPU (verify with `torch.cuda.is_available()`)

## Sunday (5 hours) - Classical Detection + Results

### Goal
Detect USV candidates from spectrogram, extract bounding boxes, export to CSV

### Tasks
1. **Implement `usv_detector/core/detection.py`:**
   - Function: `detect_usvs_classical(spectrogram, threshold_db=10, min_duration_ms=5, max_duration_ms=300)`
   - Algorithm:
     ```python
     spec_db = 10 * log10(spectrogram)
     noise_floor = median(spec_db, axis=time)
     signal = spec_db - noise_floor
     binary_mask = signal > threshold_db
     labeled_regions = label(binary_mask)  # connected components
     bounding_boxes = extract_boxes(labeled_regions)
     filtered_boxes = filter_by_duration_and_frequency(bounding_boxes)
     ```
   - Return: List of USV detections with (start_time, end_time, min_freq, max_freq)

2. **Implement `usv_detector/io/export.py`:**
   - Function: `export_to_csv(detections, output_path, deepsqueak_compatible=True)`
   - CSV format: `Call Number, Begin Time (s), End Time (s), Low Freq (kHz), High Freq (kHz), Duration (ms), Bandwidth (kHz)`

3. **Visualize detections:**
   - Function: `visualize_detections(spectrogram, detections, save_path=None)`
   - Overlay bounding boxes on spectrogram using matplotlib

4. **Run on test files:**
   - Process 2-3 test files
   - Eyeball accuracy (do the boxes capture real calls?)
   - Export to CSV
   - Compare with DeepSqueak output if available

5. **Commit and push to GitHub**

### Success Criteria
- Detects USV calls (not just noise)
- Bounding boxes align with visible calls in spectrogram
- CSV export works and is DeepSqueak-compatible
- Processing is fast (should be near real-time or faster)

## Code Templates

### audio.py skeleton
```python
import torch
import torchaudio
import numpy as np
from scipy import signal
from typing import Tuple, Optional

def load_audio(
    filepath: str, 
    sample_rate: int = 250000,
    mono: bool = True,
    device: str = "cuda" if torch.cuda.is_available() else "cpu"
) -> Tuple[torch.Tensor, int]:
    """Load audio file and resample if necessary."""
    # TODO: Implement
    pass

def bandpass_filter(
    audio: torch.Tensor,
    sample_rate: int = 250000,
    low_freq: float = 20000,
    high_freq: float = 125000,
    order: int = 5
) -> torch.Tensor:
    """Apply Butterworth bandpass filter."""
    # TODO: Implement using scipy.signal.butter with output='sos'
    pass
```

### spectrogram.py skeleton
```python
import torch
import torchaudio
import matplotlib.pyplot as plt
from typing import Optional

class USVSpectrogram:
    """GPU-accelerated spectrogram for USV detection."""
    
    def __init__(
        self,
        n_fft: int = 1024,
        hop_length: int = 128,
        sample_rate: int = 250000,
        device: str = "cuda" if torch.cuda.is_available() else "cpu"
    ):
        # TODO: Initialize torchaudio.transforms.Spectrogram
        pass
    
    def __call__(self, audio: torch.Tensor) -> torch.Tensor:
        """Generate power spectrogram in dB scale, normalized."""
        # TODO: Implement
        # 1. Apply spectrogram transform
        # 2. Convert to power (square magnitude)
        # 3. Crop frequency bins to 20-120 kHz range
        # 4. Convert to dB: 10 * log10(power)
        # 5. Normalize: (spec - mean) / std
        pass
    
    def visualize(self, spec: torch.Tensor, save_path: Optional[str] = None):
        """Visualize spectrogram using matplotlib."""
        # TODO: Implement
        pass
```

### detection.py skeleton
```python
import numpy as np
import torch
from scipy import ndimage
from typing import List, Dict

def detect_usvs_classical(
    spectrogram: torch.Tensor,
    threshold_db: float = 10,
    min_duration_ms: float = 5,
    max_duration_ms: float = 300,
    min_freq_khz: float = 30,
    max_freq_khz: float = 120
) -> List[Dict]:
    """Detect USVs using classical signal processing."""
    # TODO: Implement ContourUSV-style detection
    # 1. Median noise subtraction
    # 2. Adaptive thresholding
    # 3. Connected component labeling
    # 4. Duration and frequency filtering
    # 5. Extract bounding boxes
    pass
```

## Dependencies Reference

### Core Libraries
- `torch` - GPU computation
- `torchaudio` - Audio loading, spectrogram transforms
- `scipy.signal` - Butterworth filter
- `numpy` - Array operations
- `matplotlib` - Visualization
- `scikit-image` - Connected component labeling (`from skimage.measure import label`)
- `pandas` - CSV export

### Key Functions
- `torchaudio.load()` - Load audio
- `torchaudio.transforms.Spectrogram()` - GPU-accelerated spectrogram
- `scipy.signal.butter(output='sos')` - Butterworth filter design
- `scipy.signal.sosfilt()` - Apply SOS filter
- `skimage.measure.label()` - Connected component labeling
- `skimage.measure.regionprops()` - Extract bounding box properties

## Notes

- **Don't use mel spectrograms!** Linear frequency only for USV detection
- **GPU acceleration**: Use `.to(device)` on tensors
- **Chunked processing**: Not needed yet (implement later for long files)
- **Visualization**: Always visualize results to verify pipeline

## Post-Weekend

After completing this weekend's work, you'll have:
- ✅ End-to-end pipeline: .wav → spectrogram → detections → CSV
- ✅ Classical detection matching/beating DeepSqueak baseline
- ✅ Foundation for adding neural networks (Phase 2)
- ✅ Code ready to test on your lab's actual data

Next steps:
1. Test on real Shansky Lab recordings
2. Tune detection parameters (thresholds, duration filters)
3. Compare accuracy with DeepSqueak
4. Start Phase 2: Neural segmentation model
