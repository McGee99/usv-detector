# USV Detector

Python desktop application for detecting and reviewing ultrasonic vocalizations (USVs) in rodent audio recordings — a modern alternative to DeepSqueak.

## Features

- **Audio pipeline:** SHA256 file validation, chunked streaming, bandpass filtering, resampling, STFT spectrograms, and PCEN normalization
- **Detection:** ContourUSV-inspired classical detector with adaptive MAD-based thresholding and 8-connected component labeling, plus a non-maximum-suppression post-processor
- **Persistence:** SQLite (WAL mode) with schema migrations and a repository layer
- **Review:** audited review workflow for accepting and correcting detections
- **Interfaces:** command-line interface and a PySide6 GUI

## Installation

Requires Python 3.10+.

```bash
git clone https://github.com/McGee99/usv-detector.git
cd usv-detector
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[gui,dev]"
```

Omit `gui` for a headless install.

## Project Structure

```
usv_detector/
├── domain/     # Entities, enums, protocols
├── core/       # SQLite database, migrations, repositories
├── audio/      # Validation, streaming, filtering, spectrograms
├── models/     # Detection models
├── pipeline/   # Detection orchestration and post-processing
├── review/     # Review session and audit engine
├── ui/         # PySide6 GUI
└── cli/        # Command-line interface
tests/          # Integration tests
```

Design decisions and the delivery plan are documented in `ARCHITECTURE-5.md`.

## Testing

```bash
pytest
```

## Status

In active development, delivered in incremental slices defined in the architecture spec. Slices 1 and 2 (audio pipeline, classical detection, persistence, review, and a minimal GUI/CLI) are implemented.

## License

MIT — see `LICENSE`.
