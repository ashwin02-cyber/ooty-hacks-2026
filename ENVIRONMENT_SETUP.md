# Environment Setup Guide — Ooty Hacks 2026

## 1. Canonical Workspace & Python Version

- **Project Root:** `E:\OotyHacks2026`
- **Python Version:** `Python 3.12.10`
- **Virtual Environment:** `E:\OotyHacks2026\.venv`
- **Interpreter Path:** `E:\OotyHacks2026\.venv\Scripts\python.exe`

Always activate the virtual environment before running project commands:

```powershell
Set-Location E:\OotyHacks2026
.\.venv\Scripts\Activate.ps1
```

## 2. Environment Variables & Cache Paths (Keep `C:` Safe)

Copy `.env.example` to `.env` if not already present. The user-level `HF_HOME` environment variable is configured to:

```text
HF_HOME=E:\OotyHacks2026\models\hf_cache
```

Verify effective cache configuration:

```powershell
E:\OotyHacks2026\.venv\Scripts\python.exe -c "import huggingface_hub.constants as c; print(c.HF_HUB_CACHE)"
```

## 3. Reproducible Package Installation

### Option A: Minimal AI-Service Install (`ai-service/requirements.txt`)

Use this when setting up only the FastAPI AI service (`ai-service/`) on another developer's machine without installing the full root ML/notebook environment.

**CPU-only (standard PyPI, no CUDA support):**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r ai-service\requirements.txt
# Optional: include test dependencies (pytest, pytest-cov, httpx)
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r ai-service\requirements-dev.txt
```

**NVIDIA CUDA 12.6 GPU (install CUDA wheels first so they are not overwritten):**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r ai-service\requirements.txt
# Optional: include test dependencies
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r ai-service\requirements-dev.txt
```

> **Note on Test Suites:** Minimal AI-service installs support running the AI-service unit and API tests (`tests/test_api.py`, `tests/test_audio.py`, `tests/test_vision.py`, `tests/test_fire_preprocessing.py`, `tests/test_fire_simulation.py`, `tests/test_fire_exposure.py`, `tests/test_fire_impact.py`). The full-environment check in `tests/test_environment.py` requires the complete root `requirements.txt` environment inside `E:\OotyHacks2026\.venv`.

### Option B: Full Root Environment (`requirements.txt`)

Verified packages for the full workspace (including `tests/test_environment.py`) are pinned in `requirements.txt`. When installing on a fresh Python 3.12 venv:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## 4. GPU & Model Verification

```powershell
nvidia-smi
.\.venv\Scripts\python.exe scripts\environment_report.py
.\.venv\Scripts\python.exe scripts\model_preflight.py --task all
```

## 5. Running the AI Service (Port 8001)

From `E:\OotyHacks2026\ai-service`:

```powershell
Set-Location E:\OotyHacks2026\ai-service
..\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8001
```

Or from `E:\OotyHacks2026`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir ai-service --host 0.0.0.0 --port 8001
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

## 6. Running Automated Tests

```powershell
Set-Location E:\OotyHacks2026
.\.venv\Scripts\python.exe -m pytest -v tests/
```
