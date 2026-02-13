# USV Detector

Python-based ultrasonic vocalization (USV) detection and analysis tool for rodent behavioral research.

## Overview

This project aims to provide a modern, Python-based alternative to DeepSqueak for detecting and analyzing ultrasonic vocalizations in rodent recordings. The tool uses a two-phase approach:

1. **Phase 1**: Classical signal processing for fast, accurate detection (no training data required)
2. **Phase 2**: Neural network-based segmentation for refinement (coming soon)

## Features (Planned)

- GPU-accelerated audio processing
- Linear-frequency spectrogram generation optimized for USV detection (20-120 kHz)
- Classical detection algorithm (ContourUSV-inspired)
- Export to DeepSqueak-compatible CSV format
- Optional GUI for visualization and manual correction
- Headless operation for HPC environments

## Installation

### Prerequisites

- Python 3.10 or higher
- NVIDIA GPU with CUDA support (recommended but not required)
- Windows/Linux/Mac

### Setup Instructions (Windows)

1. **Clone the repository:**
```powershell
cd C:\Users\jacob\Documents\GitHub
git clone <your-repo-url> usv-detector
cd usv-detector
```

2. **Create a virtual environment:**
```powershell
python -m venv venv
.\venv\Scripts\activate
```

3. **Install PyTorch with CUDA support:**
```powershell
# For CUDA 12.1 (RTX 4070)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

4. **Install the package in development mode:**
```powershell
pip install -e ".[dev]"
```

5. **Verify installation:**
```powershell
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'CUDA device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"
```

You should see:
```
PyTorch: 2.x.x
CUDA available: True
CUDA device: NVIDIA GeForce RTX 4070 Laptop GPU
```

## Project Structure

```
usv-detector/
├── pyproject.toml          # Project configuration and dependencies
├── README.md               # This file
├── usv_detector/          # Main package
│   ├── __init__.py
│   ├── core/              # Core detection/analysis (no GUI dependencies)
│   │   ├── __init__.py
│   │   ├── audio.py       # Audio loading and preprocessing
│   │   ├── spectrogram.py # Spectrogram generation
│   │   ├── detection.py   # USV detection algorithms
│   │   └── features.py    # Feature extraction
│   ├── ml/                # Neural network models (Phase 2)
│   │   └── __init__.py
│   ├── gui/               # Optional GUI (PySide6)
│   │   └── __init__.py
│   └── io/                # Import/export utilities
│       └── __init__.py
├── tests/                 # Unit tests
│   └── __init__.py
├── notebooks/             # Jupyter notebooks for experiments
└── models/                # Trained model weights
```

## Development Status

**Current Phase**: Project scaffolding and setup (Week 1)

**Weekend Goals (Feb 15-16, 2026)**:
- ✅ Project structure created
- ⏳ Audio loading pipeline
- ⏳ Spectrogram generation with visualization
- ⏳ Basic classical detection algorithm
- ⏳ CSV export functionality

## Roadmap

- **Months 1-2**: Classical detection pipeline, feature extraction, CI setup
- **Months 3-5**: Neural network segmentation model (SqueakOut-style)
- **Months 6-8**: GUI development, annotation tools, classification
- **Months 9-12**: User testing, documentation, PyPI release, paper submission

## Citation

If you use this tool in your research, please cite:

```
McGee, J. (2026). USV Detector: A Python-based tool for ultrasonic vocalization detection.
GitHub repository: https://github.com/[your-username]/usv-detector
```

## License

MIT License - see LICENSE file for details

## Contact

Jacob McGee - mcgee.jac@northeastern.edu

Shansky Lab, Northeastern University
