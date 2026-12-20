# Deployment & Reproducibility Guide (`ai/`)

## 1. Environments & Dependencies

- **Production / Lambda Runtime Environment (`ai/.venv`, Python `3.12.10`):**
  - Core dependencies (`ai/pyproject.toml` / `ai/requirements.txt`): `jsonschema>=4.20`, `boto3>=1.34`, dev `pytest>=8.0`.
  - Zero `torch` or `numpy` dependencies required at inference time (`TrainedExtractorModel` & `NamiIntentModel` execute in pure Python).
- **Offline Retraining Environment (System Python `3.13`):**
  - `[train]` optional dependencies in `ai/pyproject.toml`: `torch>=2.2` (observed `2.7.1+cu118`), `numpy>=1.26` (observed `2.4.3`), `pandas>=2.2` (observed `3.0.2`).
- **Offline Speech Robustness Environment (System Python `3.12`):**
  - Observed packages: `edge_tts==7.3.1`, `faster_whisper==1.2.1`, `av==13.1.0`, `numpy==2.5.5`, using cached weights under `ai/models/whisper/`.

## 2. Environment Variables (No Secrets)

Configure via `.env` / Lambda environment (see `ai/.env.example`):
- `PARSER_BACKEND` (`mock` | `bedrock`, default `mock` / local hybrid)
- `BEDROCK_MODEL_ID`, `BEDROCK_REGION` (optional LLM extraction / conversation adapter)
- `CONF_THRESHOLD` (default `0.7`)
- `POLLY_VOICE_ID`, `POLLY_REGION`, `TRANSCRIBE_REGION`, `AUDIO_BUCKET` (optional AWS voice)
- `EMERGENCY_TEXT_ENABLED` (default `false` — never speak unapproved emergency prose)
- `RUN_AWS_TESTS` (`0` by default — skips live AWS `test_voice_aws.py` offline)

## 3. Model Loading & Inference Adapter Initialization

```python
from khidki_ai.inference_adapter import AiInferenceAdapter

adapter = AiInferenceAdapter()  # Loads ai/models/khidki_trained_model.json (khidki-dl-v11-contextual)
envelope = adapter.infer(
    tenant_id="HH-001",
    transcript="Kamre mein electric blower chal raha hai, sab theek hain.",
    include_conversation=True,
)
```
If `khidki_trained_model.json` is missing or corrupt, `AiInferenceAdapter` records `model_load_status="corrupted_model_fallback"` and runs deterministic `E_hybrid_rag_star` safely.

## 4. Packaging & Verification Commands

### Rebuild AWS Lambda Layers (`ai/deploy/build_layer.py`)
```powershell
Set-Location "c:\Users\adity\Downloads\files (6)\khidki\ai"
& "..\..\ai\.venv\Scripts\python.exe" "deploy\build_layer.py" --rc
```
Outputs non-destructive Step 6 release candidate `ai/dist/khidki_ai_layer_phase10_step6.zip` + manifest (`< 50 MB` per layer; excludes `whisper/` and `.venv`, preserves historical Phase 9 `khidki_ai_layer.zip`).
`deploy/parser_handler.py` routes Lambda inference through `AiInferenceAdapter` v2.0 (preserving default `ParsedResponse v1.0` conversion via `to_legacy_parsed_v1()`).

### Run Full Verification & Evaluation
```powershell
# Dataset validation
Set-Location "c:\Users\adity\Downloads\files (6)\khidki\ai"
& "..\..\ai\.venv\Scripts\python.exe" "tools\validate_dataset.py"

# Unit, integration, contract, isolation & failure-injection tests
& "..\..\ai\.venv\Scripts\python.exe" -m pytest -v

# Backend suite & root smoke test
Set-Location "c:\Users\adity\Downloads\files (6)\khidki\backend"
& "..\..\ai\.venv\Scripts\python.exe" -m pytest -v
Set-Location "c:\Users\adity\Downloads\files (6)\khidki"
& "..\ai\.venv\Scripts\python.exe" -m pytest tests/test_ai_smoke.py -v

# Evaluation
Set-Location "c:\Users\adity\Downloads\files (6)\khidki\ai"
& "..\..\ai\.venv\Scripts\python.exe" -m khidki_ai.eval --full-eval --out-dir evaluation
& "..\..\ai\.venv\Scripts\python.exe" -m khidki_ai.eval --multi-suite --out-dir evaluation
```

## 5. Known Deployment Limitations

- **Local Packaging != Live AWS Deployment:** No live AWS account credentials or SAM stack deployment ran in this workspace; `test_live_polly_synthesize_q1` remains `SKIPPED`.
- **Retraining Corpus Dependency:** Minimal distribution ZIP exports exclude `ai/dataset/external_tune_aug.json` (`98.11 MB`) and `ai/dataset/external_raw/` (`~259 MB`); inference & Lambda ZIP building run without them, while retraining from scratch requires the full workspace data.
- **Pending Human Reviews:** `ai/knowledge/emergency_first_aid_registry.json` (`PENDING_CLINICAL_REVIEW`) and `ai/evidence/label_review.md` (`PENDING_NATIVE_REVIEW`) require human sign-off prior to clinical or dialect accuracy claims.
