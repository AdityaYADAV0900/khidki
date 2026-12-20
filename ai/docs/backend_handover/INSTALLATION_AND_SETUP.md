# Installation & Setup Guide (`INSTALLATION_AND_SETUP.md`)

---

## 1. Python Environments

### Runtime / Inference & Lambda Target (`ai/.venv`)
- **Python Version:** `3.12.10` (`requires-python = ">=3.12"` in `ai/pyproject.toml`).
- **Required Runtime Packages (`ai/requirements.txt`):**
  - `jsonschema>=4.20` (observed `4.26.0`)
  - `boto3>=1.34` (observed `1.45.2`)
  - `pytest>=8.0` (observed `9.2.0`, test runner only)
- **No `torch`, `numpy`, or `pandas` required** for backend serving, Lambda execution, or unit/integration testing.

### Optional Offline Training / Audio Workloads (`[train]` extras)
- Offline retraining (`calibrate_phase11_stage4.py`, `seq_trainer.py`) uses `torch>=2.2`, `numpy>=1.26`, `pandas>=2.2`.
- Synthetic voice evaluation (`tools/voice_robustness_eval.py`) uses `edge-tts`, `faster-whisper`, `av`, `numpy` with cached Whisper weights under `ai/models/whisper/`. **None** of these belong in production runtime deployments.

---

## 2. Installing from Handover Archive or Repository

### Option A — Lambda / Isolated Runtime Layers (Zero Git Repo Checkout Needed)
Extract both layers into one shared `/opt/python` (or `python/` site directory on `PYTHONPATH`):
1. `khidki_rules_layer.zip` (`python/khidki_rules`, `python/registry`)
2. `khidki_ai_layer_v2_1_rc.zip` (`python/khidki_ai`, `python/parser_handler.py`, `python/voice_handler.py`, `python/lexicon`, `python/prompts`, `python/knowledge`, `python/models`, `python/dataset/utterances.json` [`split="tune"` only], `python/tools`, `shared/contracts`)

Verify in isolated Python:
```powershell
$env:PYTHONPATH = "C:\path\to\extracted\python"
python -I -c "from khidki_ai.inference_adapter import AiInferenceAdapter; print(AiInferenceAdapter().model_version)"
```

### Option B — Local Backend Development Using Existing `.venv`
```powershell
Set-Location "c:\path\to\khidki"
$env:PYTHONPATH = "c:\path\to\khidki;c:\path\to\khidki\ai"
.\ai\.venv\Scripts\python.exe -m pytest tests/test_ai_smoke.py backend/tests -q
```

---

## 3. Environment Variables (`ai/.env.example`)

Never commit `.env` files or AWS credentials. Safe defaults for local / offline runs:

| Variable | Default | Notes |
|---|---|---|
| `PARSER_BACKEND` | `mock` | `mock` (local hybrid AI+lexicon+STaR) or `bedrock` |
| `BEDROCK_MODEL_ID` | `""` | Set verified Bedrock model ID only when `PARSER_BACKEND=bedrock` |
| `BEDROCK_REGION` | `ap-south-1` | AWS region for Bedrock Runtime |
| `CONF_THRESHOLD` | `0.7` | Asymmetric postprocess confidence threshold (`SAFE` fields only) |
| `AI_TIMEOUT_MS` | `2500` | Optional backend timeout budget passed to `AiInferenceAdapter(timeout_ms=...)` |
| `POLLY_VOICE_ID` | `Kajal` | Fixed-prompt Hindi voice (`neural` engine) |
| `POLLY_REGION` / `TRANSCRIBE_REGION` | `ap-south-1` | AWS Voice regions |
| `AUDIO_BUCKET` | `""` | S3 bucket for pre-synthesized fixed prompts & Transcribe output |
| `EMERGENCY_TEXT_ENABLED` | `false` | Keep `false` until clinical review approves `EMG-001` |
| `RUN_AWS_TESTS` | unset | Set `1` only to run live AWS Polly check in `test_voice_aws.py` |
