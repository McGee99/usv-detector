# Windows Setup Instructions

## Quick Start (Automated)

1. **Download and extract** the `usv-detector` folder to:
   ```
   C:\Users\jacob\Documents\GitHub\usv-detector
   ```

2. **Open PowerShell** in that directory:
   - Open File Explorer
   - Navigate to `C:\Users\jacob\Documents\GitHub\usv-detector`
   - Click the address bar, type `powershell`, press Enter

3. **Run the setup script:**
   ```powershell
   .\setup.ps1
   ```

   If you get an execution policy error, run this first:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```

4. **Wait for installation to complete** (5-10 minutes for PyTorch download)

5. **Open in VS Code:**
   ```powershell
   code .
   ```

## Manual Setup (Alternative)

If the automated script doesn't work, follow these steps:

### Step 1: Create Virtual Environment
```powershell
python -m venv venv
```

### Step 2: Activate Virtual Environment
```powershell
.\venv\Scripts\Activate.ps1
```

You should see `(venv)` appear at the start of your PowerShell prompt.

### Step 3: Upgrade pip
```powershell
python -m pip install --upgrade pip
```

### Step 4: Install PyTorch with CUDA
```powershell
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

This will download ~2GB of files. Be patient!

### Step 5: Install USV Detector in Development Mode
```powershell
pip install -e ".[dev]"
```

### Step 6: Verify Installation
```powershell
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'CUDA device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"
```

Expected output:
```
PyTorch: 2.x.x
CUDA available: True
CUDA device: NVIDIA GeForce RTX 4070 Laptop GPU
```

### Step 7: Run Tests
```powershell
python tests/test_basic.py
```

Expected output:
```
PyTorch version: 2.x.x
CUDA available: True
CUDA device: NVIDIA GeForce RTX 4070 Laptop GPU

✅ All basic tests passed!
```

## VS Code Setup

1. **Open the project:**
   ```powershell
   code .
   ```

2. **Select Python interpreter:**
   - Press `Ctrl + Shift + P`
   - Type "Python: Select Interpreter"
   - Choose the one that shows `.\venv\Scripts\python.exe`

3. **Install recommended extensions** (VS Code will prompt you):
   - Python
   - Pylance
   - Jupyter (for notebooks)

## Git Setup

Initialize the repository:
```powershell
git init
git add .
git commit -m "Initial project structure"
```

Create a GitHub repository and push:
```powershell
git remote add origin https://github.com/YOUR-USERNAME/usv-detector.git
git branch -M main
git push -u origin main
```

## Troubleshooting

### "Cannot activate virtual environment"
Run this first:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### "CUDA not available" but you have an RTX 4070
1. Update your NVIDIA drivers: https://www.nvidia.com/Download/index.aspx
2. Reinstall PyTorch with the correct CUDA version

### "Module not found" errors
Make sure you activated the virtual environment:
```powershell
.\venv\Scripts\Activate.ps1
```

### PyTorch installation is slow
The PyTorch download is ~2GB. On a slow connection, this can take 10-20 minutes. Be patient!

## Next Steps

Once setup is complete, you're ready to start the weekend implementation:

1. **Saturday Morning**: Implement `usv_detector/core/audio.py`
2. **Saturday Afternoon**: Implement `usv_detector/core/spectrogram.py`
3. **Sunday**: Implement `usv_detector/core/detection.py`

Open `notebooks/` folder and create a new Jupyter notebook to start experimenting!
