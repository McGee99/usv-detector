# Getting Started Checklist

## Before You Begin
- [ ] You have Python 3.10+ installed
- [ ] You have Git installed
- [ ] You're in PowerShell or Command Prompt
- [ ] You have VS Code installed

## Setup Steps (15-20 minutes)

### 1. Extract Project
- [ ] Download and extract `usv-detector` folder
- [ ] Place it in: `C:\Users\jacob\Documents\GitHub\usv-detector`

### 2. Navigate to Project
```powershell
cd C:\Users\jacob\Documents\GitHub\usv-detector
```

### 3. Run Setup Script
```powershell
.\setup.ps1
```

**If you get an execution policy error:**
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
Then try `.\setup.ps1` again.

### 4. Verify Installation
After setup completes, you should see:
```
PyTorch: 2.x.x
CUDA available: True
CUDA device: NVIDIA GeForce RTX 4070 Laptop GPU

✅ All basic tests passed!
```

### 5. Open in VS Code
```powershell
code .
```

### 6. Select Python Interpreter
- Press `Ctrl + Shift + P`
- Type: "Python: Select Interpreter"
- Choose: `.\venv\Scripts\python.exe`

### 7. Initialize Git Repository
```powershell
git init
git add .
git commit -m "Initial project structure"
```

### 8. Create GitHub Repository
- Go to: https://github.com/new
- Repository name: `usv-detector`
- Make it public or private
- **Do NOT initialize with README** (we already have one)
- Click "Create repository"

### 9. Push to GitHub
```powershell
git remote add origin https://github.com/YOUR-USERNAME/usv-detector.git
git branch -M main
git push -u origin main
```

## Weekend Implementation (Feb 15-16)

### Saturday Morning ✅
You've already completed this! The project structure is set up.

### Saturday Afternoon (4 hours)
- [ ] Open `usv_detector/core/audio.py`
- [ ] Implement `load_audio()` function
- [ ] Implement `bandpass_filter()` function
- [ ] Test: Load a test audio file successfully
- [ ] Open `usv_detector/core/spectrogram.py`
- [ ] Implement `USVSpectrogram.__init__()`
- [ ] Implement `USVSpectrogram.__call__()`
- [ ] Implement `USVSpectrogram.visualize()`
- [ ] Test: Generate and visualize a spectrogram
- [ ] Open `notebooks/01_audio_pipeline_test.ipynb`
- [ ] Run through the notebook
- [ ] Verify USVs are visible in spectrogram
- [ ] Commit your changes: `git add . && git commit -m "Implement audio pipeline" && git push`

### Sunday (5 hours)
- [ ] Open `usv_detector/core/detection.py`
- [ ] Implement `detect_usvs_classical()` function
- [ ] Implement `visualize_detections()` function
- [ ] Open `usv_detector/io/export.py`
- [ ] Implement `export_to_csv()` function
- [ ] Test: Detect USVs in a test file
- [ ] Test: Export detections to CSV
- [ ] Create a new notebook: `notebooks/02_detection_test.ipynb`
- [ ] Run detection on 2-3 test files
- [ ] Visualize detection results
- [ ] Check CSV output format
- [ ] Commit: `git add . && git commit -m "Implement classical detection" && git push`

## Troubleshooting

### Virtual Environment Won't Activate
**Error:** "cannot be loaded because running scripts is disabled"
**Fix:**
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### PyTorch Installation is Slow
- Normal! PyTorch is ~2GB
- On slow connection: 10-20 minutes
- Be patient and don't cancel

### "CUDA not available"
1. Update NVIDIA drivers: https://www.nvidia.com/Download/index.aspx
2. Reinstall PyTorch with CUDA

### Module Import Errors
Make sure virtual environment is activated:
```powershell
.\venv\Scripts\Activate.ps1
```
You should see `(venv)` at the start of your prompt.

## Need Help?

### Common Commands

**Activate virtual environment:**
```powershell
.\venv\Scripts\Activate.ps1
```

**Run tests:**
```powershell
pytest
```

**Run specific test file:**
```powershell
python tests/test_basic.py
```

**Start Jupyter:**
```powershell
jupyter notebook
```

**Format code:**
```powershell
ruff format .
```

**Lint code:**
```powershell
ruff check .
```

### Documentation
- PyTorch: https://pytorch.org/docs
- torchaudio: https://pytorch.org/audio
- scipy.signal: https://docs.scipy.org/doc/scipy/reference/signal.html
- scikit-image: https://scikit-image.org/docs/stable/

## Success Criteria

By end of weekend, you should have:
- ✅ Project structure set up
- ✅ Audio loading working
- ✅ Spectrogram generation working
- ✅ Classical USV detection working
- ✅ CSV export working
- ✅ End-to-end pipeline: .wav → detections → .csv

## What's Next?

After this weekend:
1. Test on your lab's real recordings
2. Tune detection parameters
3. Compare accuracy with DeepSqueak
4. Start implementing neural network segmentation (Phase 2)

## Notes

- Don't worry about perfection - this is a proof of concept
- Focus on getting the pipeline working end-to-end
- You can refine and optimize later
- The skeleton code has detailed TODOs to guide you
- Refer to WEEKEND_PLAN.md for detailed implementation steps

Good luck! 🚀
