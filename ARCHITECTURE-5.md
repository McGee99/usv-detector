# USV Detector — System Architecture

**Version:** 1.2.0  
**Status:** Design complete. Implementation not started.  
**Last updated:** April 2026  

---

## 1. Purpose

USV Detector is a Python-native desktop application for detecting, reviewing, denoising, classifying, and exporting rodent ultrasonic vocalizations (USVs). It replaces DeepSqueak (MATLAB) as the primary tool for Shansky Lab's USV analysis workflow, and is intended for broader community release as an open-source tool.

**Design goals:**
- A student with no Python experience can install it, run detection, and export results without help
- A researcher with Python experience can script batch operations from the command line
- The full SOP (import → detect → hand-score → denoise → export) is replaced without MATLAB
- Every operation that can fail produces a clear, recoverable outcome — no silent corruption

---

## 2. Data Model

### Core Entities

**Project** — the top-level container.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| name | string | |
| description | string | optional |
| audio_mode | enum | absolute \| relative |
| created_at | datetime | |
| modified_at | datetime | |

Each project is a folder on disk containing: `project.json` (manifest), `project.db` (SQLite), `audio/` (symlinks or copies), `exports/`, `models/`, `logs/`.

**Recording** — a single audio file.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| project_id | uuid | FK → Project |
| filename | string | |
| file_path | string | absolute or relative per audio_mode |
| sha256 | string | computed at import, verified on load |
| sample_rate | int | |
| duration_s | float | |
| channel_count | int | |
| imported_at | datetime | |
| status | enum | available \| missing \| corrupt |

**CallSet** — a collection of calls produced by one operation on one recording.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| recording_id | uuid | FK → Recording |
| producer_type | enum | detection \| hand_scored \| denoised \| legacy_import |
| parent_id | uuid | FK → CallSet, nullable (null for detection root) |
| model_id | uuid | FK → Model, nullable |
| job_run_id | uuid | FK → JobRun |
| status | enum | working \| partial \| complete \| failed |
| call_count | int | updated on commit |
| created_at | datetime | |
| modified_at | datetime | |

**Status lifecycle:** working → partial (interrupted) → complete → failed. UI and export derive from this chain. A CallSet must reach `complete` before being used as input to the next step.

**Lineage:** Every derived CallSet points to its parent. The full chain is always traceable: detection → hand-scored → denoised → exported.

**Call** — a single detected vocalization event.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| callset_id | uuid | FK → CallSet |
| time_start_s | float | |
| time_end_s | float | |
| freq_min_hz | float | |
| freq_max_hz | float | |
| score | float | model confidence, null for hand-drawn |
| accept_state | enum | accepted \| rejected \| unreviewed |
| label | string | nullable (USV type) |
| slope | float | Hz/s |
| sinuosity | float | |
| power_db | float | |
| tonality | float | |
| created_at | datetime | |
| modified_at | datetime | |

**Snapshot** — a committed full-state capture of a CallSet at a point in time.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| callset_id | uuid | FK → CallSet |
| created_at | datetime | written on every Ctrl+S commit |
| state_json | JSON | full array of Call states at commit time |

Snapshots are written on every explicit save. They are the anchor point for state reconstruction and the boundary between committed and uncommitted work.

**ReviewAction** — the immutable audit trail for all manual edits.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| call_id | uuid | FK → Call |
| callset_id | uuid | FK → CallSet |
| snapshot_id | uuid | FK → Snapshot, nullable — null means action is in the uncommitted tail |
| action | enum | accept \| reject \| relabel \| draw \| delete \| move \| resize |
| actor | string | student name |
| source | enum | human \| denoiser |
| previous_state_json | JSON | full previous Call state |
| new_state_json | JSON | full new Call state |
| timestamp | datetime | |

ReviewActions are never deleted. They form the undo chain and provide a complete audit trail. `snapshot_id` is the structural boundary between committed and uncommitted work — reconstruction loads the nearest Snapshot's `state_json`, then replays actions where `snapshot_id IS NULL`. This eliminates timestamp-based inference and makes unsaved state a trivial query. Undo reverses actions sequentially within the uncommitted tail. Loading a prior Snapshot is the mechanism for jumping to an earlier committed state — not undo. The lineage model introduces additional complexity in state reconstruction and requires careful indexing to maintain performance as history grows.

**JobRun** — a record of every pipeline operation.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| project_id | uuid | FK → Project |
| job_type | enum | detection \| denoising \| export \| import \| legacy_import |
| status | enum | queued \| running \| complete \| failed \| interrupted |
| triggered_by | enum | human \| scheduler |
| model_id | uuid | FK → Model, nullable |
| parameters_json | JSON | all config used for this run |
| input_refs_json | JSON | standardized schema (see below) |
| output_refs_json | JSON | standardized schema (see below) |
| error_summary | string | brief error description if failed |
| started_at | datetime | |
| completed_at | datetime | nullable |

**JobRun reference schema** (locked, no freeform JSON):

```json
{
  "recording_ids": ["uuid", "uuid"],
  "callset_ids": ["uuid"],
  "model_ids": ["uuid"]
}
```

**Model** — a versioned ML model artifact.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| name | string | |
| model_type | enum | detector \| denoiser |
| version | string | semver |
| status | enum | draft \| validated \| promoted \| deprecated |
| file_path | string | path to ONNX file |
| sha256 | string | checksum |
| training_data_json | JSON | dataset info |
| created_at | datetime | |

Model lifecycle: draft → validated → promoted → deprecated. Only promoted models can be used in batch operations or set as project defaults. Draft models can be tested on individual files. Deprecated models remain visible for old-project reproducibility but are not suggested for new work.

**Export** — a record of every export operation.

| Field | Type | Notes |
|---|---|---|
| id | uuid | |
| project_id | uuid | FK → Project |
| job_run_id | uuid | FK → JobRun |
| source_callset_ids_json | JSON | list of CallSet UUIDs exported |
| file_path | string | output file on disk |
| row_count | int | for validation |
| filter_criteria_json | JSON | what was included/excluded |
| export_schema_version | string | for future compatibility |
| created_at | datetime | |

---

## 3. File Formats

**Project manifest** (`project.json`):

```json
{
  "usv_detector_version": "1.0.0",
  "project_id": "uuid",
  "name": "FC Cohort 3 2026",
  "audio_mode": "relative",
  "created_at": "ISO 8601",
  "schema_version": "1"
}
```

Manifest is read-only after creation. All mutable state lives in `project.db`.

**Audio files:** WAV only in v1. Stereo and multi-channel supported (stored, processed per-channel). MP3/FLAC considered for v2.

**Export XLSX:** Lab column layout: file name, call ID, label, score, time start, time end, duration, freq min, freq max, freq mean, slope, sinuosity, power, tonality. FC/ER/EL projects include a second offset sheet.

**Model files:** ONNX format. Bundled in `~/.usv-detector/models/` (global registry) and cached per-project in `project/models/` for reproducibility.

---

## 4. Module Layout

```
usv_detector/
├── domain/          # Pure dataclasses, enums, protocols. Zero dependencies.
├── core/            # SQLite schema, migrations, repositories, project creation.
├── audio/           # File reading, validation, hashing, chunked spectrogram, PCEN.
├── models/          # PyTorch model definitions, ONNX export, inference.
├── pipeline/
│   ├── detection.py     # Orchestrates audio → model → CallSet creation.
│   ├── denoising.py     # Orchestrates CallSet → denoiser → child CallSet.
│   ├── postprocess.py   # Box merging (pure function, no I/O).
│   └── export.py        # CallSet → XLSX/CSV.
├── review/          # Accept/reject/relabel logic, audit trail, undo chain, snapshots.
├── ui/              # PySide6 application. Calls domain, core, pipeline, review.
│   ├── screens/
│   ├── widgets/
│   └── jobs/        # Job Center, worker thread management.
└── cli/             # Command-line interface. Calls pipeline directly.
```

**Dependency rule:** No upward dependencies. No circular imports. The entire detection pipeline can run from a Python script without importing Qt. The GUI can open without any trained models present.

**Concurrency rule:** All long-running operations are executed off the Qt main thread via worker threads or processes to maintain UI responsiveness. Qt signals/slots communicate progress and results back to the main thread. The Job Center reflects worker state; the main thread only reads and renders. The constraint is Qt main thread isolation — violating it recreates the MATLAB freeze problem.

---

## 5. Pipeline Flow

### Step 1: Project Creation

`ui → core`

Student completes Project Wizard. Core creates the folder structure, writes `project.json`, initializes `project.db` with the current schema, runs migrations if needed.

### Step 2: Audio Import

`ui → audio → core`

Student selects a folder. Audio reads each file, validates format, computes SHA256, reads sample rate/duration/channel count. Core creates Recording rows. Audio mode (absolute/relative) is set at project creation. Missing files are flagged immediately with a relink action — never silently skipped.

### Step 3: Detection

`ui → pipeline → models + audio → core`

Student selects recordings and a detector model. Pipeline creates a JobRun (type: detection, triggered_by: human). For each recording: audio provides chunked spectrograms with PCEN → models runs detector, returns raw bounding boxes + scores → pipeline/postprocess.py merges overlapping boxes and filters by score threshold → pipeline creates a new CallSet (producer_type: detection, parent: null) → inserts Call rows → updates JobRun status. Failed recordings are logged, batch continues. Progress reported to UI via Qt signal.

### Step 4: Hand-Scoring

`ui → review → core`

Student opens a CallSet for a recording. UI renders the spectrogram (calling audio for display frames), overlays call boxes. Keyboard shortcuts: `A` accept, `R` reject, `D` draw new box, `Delete` remove, arrow keys navigate, `Ctrl+S` save/commit. Each action goes to review, which validates the state transition, updates the Call in place, and appends a ReviewAction (actor: student name, source: human). Save commits a versioned snapshot. CallSet `modified_at` and `call_count` are updated. Completion tracked by database status — never by filename.

Working state auto-saved every N seconds to a separate working table. On unexpected close, next open offers: "You have unsaved edits from [date]. Resume or discard?"

### Step 5: Denoising

`ui → pipeline → models + review → core`

Student selects scored CallSets and a denoiser model. Pipeline creates a JobRun (type: denoising). Denoiser evaluates each call, produces USV/Noise classification + confidence. Pipeline creates a **new CallSet** (producer_type: denoising, parent: the scored CallSet). Calls classified as Noise get accept_state: rejected, label: "Noise." ReviewActions are created with source: denoiser. The old scored CallSet is preserved. Student can spot-check the denoised CallSet via Step 4 flow.

### Step 6: Export

`ui → pipeline → export → core`

Student selects finalized CallSets. Pipeline creates a JobRun (type: export). Export queries CallSets through core, applies filters (accepted calls only), validates before writing (row count match, required columns populated, FC/ER/EL offset data present if applicable), formats output as XLSX. Core records the Export row.

### Step 7: Legacy Import

`ui → pipeline → core`

Student points at a folder of old `.mat` detection files. Pipeline reads each with `scipy.io.loadmat`, parses the MATLAB Calls table, maps fields to the new Call schema, creates a CallSet (producer_type: detection, noted as legacy import), creates Call rows, logs a JobRun. Original `.mat` metadata preserved in JobRun `parameters_json`.

### Post-Processing

Box merging is a pure function in `pipeline/postprocess.py`. Models return raw detections; pipeline merges overlapping boxes (NMS), filters by score threshold, and clamps to audio bounds before creating Calls.

**Typical Shansky workflow lineage:** Recording → CallSet (detection) → CallSet (hand-scored, mutated in place with audit trail) → CallSet (denoised, new set with parent reference) → Export to Excel.

---

## 6. Audio Processing

### Preprocessing Pipeline

```
Raw WAV
  ↓
Bandpass filter (20–125 kHz, Butterworth order 5)
  ↓
Resample to 250 kHz if needed
  ↓
Chunked streaming (soundfile.blocks(), 1–3 s chunks, 200 ms overlap)
  ↓
STFT (n_fft=512, hop=128, Hamming window, linear frequency)
  ↓
Crop to 20–120 kHz
  ↓
PCEN normalization (T=60ms, α=0.8, δ=10, r=0.25)
```

**Why linear frequency (not mel):** Mel scale compresses the 20–120 kHz range where USVs occur. Linear frequency is required for correct USV detection and is the standard in ContourUSV, SqueakOut, and VocalMat.

**Why PCEN (not CLAHE or percentile subtraction):** PCEN is a single differentiable operation that handles both gain normalization and dynamic range compression. It is trainable end-to-end if needed. CLAHE requires per-frame tuning and introduces block artifacts. Percentile subtraction is fragile under background noise variation.

### Detection Models

**Classical path (ContourUSV-inspired):**
- PCEN → adaptive thresholding → connected component labeling → duration/bandwidth filtering
- No ML. Hardware-agnostic. ~85–90% accuracy. Default for Slice 1.

**Neural path (SqueakOut-inspired):**
- EfficientNet-B0 encoder (5.3M params, ImageNet pretrained) + U-Net decoder + channel attention (SE blocks)
- Output: pixel-level segmentation masks (not bounding boxes)
- Loss: hybrid Dice + Focal
- ONNX export as a deployment strategy prioritizing CPU-only INT8 inference (~30 MB), FP16 GPU (~60 MB), FP32 reference (~120 MB)
- Target: >90% precision and recall

---

## 7. GUI Screen Flow

**Three-screen rule:** Daily work is Home → Dashboard → Review. Everything else is reachable but never in the way.

**Screen 1: Home / Project Manager**
Recent projects, New Project, Open Project, Import Legacy .mat. Each tile: name, recording count, completion progress, last modified.

**Screen 2: Project Wizard**
Guided: Name/description → audio mode + folder selection → default detector/denoiser → validation summary. Includes audio relink flow for missing files.

**Screen 3: Project Dashboard**
Control center. Left panel: recording list with per-recording status (not started / detection complete / scored / denoised / exported). Center: selected recording detail — spectrogram thumbnail, CallSet chain, action buttons. Right: Job Center drawer (active/queued/completed jobs, progress bars). Top: batch operation bar.

**Screen 4: Review**
Full-screen spectrogram viewer. Call boxes overlaid. Keyboard-driven scoring (A/R/D/Delete/arrows/Ctrl+S). Navigation: next unreviewed / previous / by call ID. Zoom/pan with mouse. Audio playback of selected region. Save = commit snapshot to database.

**Screen 5: Model Manager**
List of available models with lifecycle status (draft/validated/promoted/deprecated). Download new models. Set project defaults. View training metadata.

**Screen 6: Export Screen**
Select CallSets, preview row counts, apply filters, configure output path, export. Validation errors shown before writing.

---

## 8. Model Management

**Storage:** Global store at `~/.usv-detector/models/` is the canonical registry. Projects pin a reference + checksum and cache a full copy of weights in `project/models/` on first use.

**Reproducibility guarantee:** A project must remain runnable even if the global store changes, is deleted, or is corrupted. The project's cached copy is always sufficient. The project stores checksum + full metadata. A project is always self-sufficient.

**Lifecycle:** draft → validated → promoted → deprecated.

**Guard rails:**
- Model versions are immutable once promoted
- Checksum verified on every load
- Minimum training data validation before promotion
- Every JobRun records exact model_id + checksum used

---

## 9. Error Handling & Logging

**The principle:** Every operation that can fail must produce a clear, recoverable outcome. No silent corruption. No "it looks like it worked but actually didn't." No error messages requiring MATLAB expertise.

### Three Tiers

**Tier 1 — User-facing status.** Plain language in the Job Center and dashboard. "Detection completed: 247 calls found in 15 recordings." or "Detection failed on FC_rat12_day3.wav — audio file could not be read. 14 other recordings completed successfully." or "Denoiser rejected 73% of calls in FC_rat08_day1.wav — this is unusually high. Review manually before trusting this result." Students never see a stack trace, unrecognized file path, or technical error code.

**Tier 2 — Structured job log.** Per-JobRun. Stored in database, optionally written to `project/logs/job_{job_id}.log`. Contains: job ID, start/end timestamps, per-recording status, model used with checksum, parameters, call counts, warnings, errors. JSON-structured for parseability.

**Tier 3 — Debug trace.** Python `logging` at DEBUG level. Written to `~/.usv-detector/logs/app.log` with rotation. Full stack traces, module diagnostics, performance timings. Students never see this unless asked to send it for troubleshooting.

### Error Categories

| Error | Handling |
|---|---|
| Missing audio file | Non-fatal. Recording flagged with relink action. |
| Corrupt audio file | Non-fatal per-recording. JobRun continues for other files. Tier 1 message. |
| Model load failure | Fatal for that job. Clear Tier 1 message. No partial results written. |
| Disk full | Detected before writing. Job fails cleanly. No partial exports. |
| Database write failure | Rolled back. Never partially committed. |
| Unexpected crash | Startup detects interrupted JobRuns. Offers resume or discard. CallSets from interrupted jobs marked partial. |
| Denoiser high rejection rate | Warning in Tier 1 and Tier 2 (threshold: >50% rejection unusual, >70% flagged). |

### Crash Recovery

On startup, check for JobRuns with status "running" that should not be. Mark as "interrupted." Offer resume or discard. CallSets from interrupted jobs are marked as partial, never treated as complete.

---

## 10. Packaging & Distribution

### Three Tiers

**Tier 1 — Standalone installer (primary target).** PyInstaller for v1. Platform: `.exe`/`.msi` Windows, `.dmg` macOS, AppImage/`.deb` Linux. Bundles Python runtime, all dependencies, and default lab models. Student downloads, double-clicks, runs. Never sees Python, pip, or a terminal.

**Tier 2 — pip install.** `pip install usv-detector` for power users. Requires Python 3.11+. Models downloaded separately or on first run.

**Tier 3 — Dev container.** `.devcontainer/` for contributors. Full dev environment. Clone, open in VS Code, ready to develop.

### GPU Strategy

CPU-only for v1. App detects GPU at runtime but never requires it. Separate GPU-enabled build for lab machines added later.

### Model Distribution

Default detector and denoiser ship with the Tier 1 installer. Additional/updated models downloadable from GitHub releases (checksummed zips). Model Manager handles download and verification.

### Updates

Check on launch (configurable, can be disabled). "New version available" notification. Never forced. Lab leads can pin versions.

---

## 11. Testing & Validation

**Status: Planned, not locked.** Acceptance criteria and benchmark dataset details will be finalized when there is a working system to measure.

### Software Testing (Four Layers)

**Unit tests.** Per-module: core (CRUD, migrations, queries), audio (reading, chunking, PCEN shapes, hashing, validation), models (loading, inference on known inputs, ONNX round-trip), review (state transitions, ReviewAction creation, undo, snapshots), export (column layout, row counts, filters, offset sheets), pipeline/postprocess (box merging edge cases).

**Integration tests.** Full pipeline runs on small test recordings: import → detect → score → denoise → export. Verify entity creation, lineage, and output correctness.

**Regression tests.** Frozen test corpus with known-good outputs. Every release must produce results within acceptable tolerance. Drift beyond threshold fails the build.

**UI smoke tests.** App launches, wizard completes, review screen renders, keyboard shortcuts work. PySide6 `QTest`. Run on tagged releases.

**Infrastructure:** pytest. CI runs unit + integration + regression on every push. Coverage thresholds on core, review, pipeline/postprocess, and export.

### Scientific Validation

Benchmark dataset of 10–20 recordings spanning different conditions, noise levels, and call densities. Comparison against hand-scored ground truth. Target: >90% precision and recall for promoted detector model. Comparison against DeepSqueak on same corpus. Actual acceptance criteria remain dependent on benchmark dataset composition and the quality and consistency of hand-scored ground truth.

---

## 12. Collaboration Architecture

**Branching:** Trunk-based. `main` always releasable. Short-lived feature branches with PRs required. Conventions: `feature/`, `fix/`, `refactor/`, `release/`. Small branches, frequent merges, always green main.

**Code quality:** ruff (lint + format), mypy (strict on domain + core, gradual elsewhere), pytest, pre-commit hooks, CI on every PR, coverage thresholds on stable modules.

**License:** MIT.

**Dev container:** `.devcontainer/` committed to repo. Contributors get a full development environment on clone with no manual setup.

---

## Appendix A: Technology Stack

| Component | Library |
|---|---|
| GUI | PySide6 |
| Audio I/O | soundfile |
| Signal processing | numpy, scipy, librosa |
| ML training | PyTorch |
| ML inference | ONNX Runtime |
| PCEN | librosa.pcen |
| Legacy import | scipy.io |
| Data | pandas |
| Database | SQLite (stdlib) |
| Packaging | PyInstaller (v1), Nuitka (v2 eval) |
| Linting/format | ruff |
| Type checking | mypy |
| Testing | pytest |

---

## Appendix B: Implementation Roadmap

Five slices, built in order. Each slice is proven working before the next begins.

### Slice 1: Foundation (Core + Audio + CLI Pipeline)

**Modules:** `domain`, `core`, `audio`, `pipeline/postprocess.py`

**Deliverables:**
- All dataclasses, enums, and protocols in `domain`
- SQLite schema, migrations, and repositories in `core`
- Project creation (manifest + db + folder structure)
- Audio file reading, validation, hashing, chunked spectrogram generation, PCEN
- Box merging as a pure function
- CLI script: create project → import audio → run placeholder detector → produce CallSet with Calls in database
- Integration test: one command proves project creation → audio import → database writes → CallSet/Call storage → box merging all work

**Optional early pull-in:** Legacy `.mat` import, if easy to prototype.

**Exit criteria:** Green integration test. Foundation proven without any GUI.

### Slice 2: Review Logic + Minimal GUI

**Modules:** `review`, `ui` (minimal)

**Deliverables:**
- Accept/reject/relabel logic with ReviewAction audit trail
- Undo chain and snapshot commit
- Minimal PySide6 GUI: project open, recording list, spectrogram display with call boxes, keyboard scoring (A/R/D/Delete/arrows/Ctrl+S), save/commit
- Connected to CallSets from Slice 1

**Exit criteria:** A student can open a project, view detections, hand-score calls with keyboard shortcuts, and save. Review → audit trail → commit chain works end to end. Spectrogram rendering is fast enough for real use.

### Slice 3: Real Detector Model + Legacy Import

**Modules:** `models` (detector), legacy import in `pipeline`

**Deliverables:**
- PyTorch U-Net detector: training loop, inference, ONNX export
- Model loading and inference integrated with Slice 1 pipeline
- Legacy `.mat` import (if not in Slice 1)
- Detection on real lab recordings producing CallSets

**Exit criteria:** The tool can import audio, run detection with a trained model, and produce CallSets reviewable in the Slice 2 GUI. First half of SOP replaced: import → detect → hand-score.

### Slice 4: Denoising + Export

**Modules:** `models` (denoiser), `export`

**Deliverables:**
- Denoiser model (train new or port existing)
- Denoising pipeline producing child CallSets with parent references
- XLSX export with lab columns (file name, call ID, label, score, timing, frequency, slope, sinuosity, power, tonality)
- FC/ER/EL offset sheet generation
- Export validation (row count, required columns, offset data)

**Exit criteria:** Full SOP workflow functional: detect → score → denoise → export. Tool is now functionally replacing MATLAB.

### Slice 5: Product Polish

**Modules:** `ui` (full), packaging, onboarding

**Deliverables:**
- Full GUI: Dashboard, Job Center, Model Manager, Project Wizard, Export Screen, Settings, Help/First Run
- Batch operations with progress reporting and persistent Job Center drawer
- Error handling hardening (all categories from Section 9)
- Project health check
- PyInstaller packaging for all platforms
- Bundled default models
- Onboarding guide (5-minute first-run experience)

**Exit criteria:** A student with no Python experience can download, install, and go from zero to scoring calls without help. The tool is a product, not a dev tool.
