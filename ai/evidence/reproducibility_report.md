# Phase 0 — Reproducibility Report (`ai/`)

- **Git Commit Audited:** `a0bed4d`
- **Python Environments Observed:**
  1. **Runtime / Test Environment:** `..\ai\.venv\Scripts\python.exe` (Python `3.12.10` with `pytest`, `jsonschema`, `boto3` — zero `torch`/`numpy`, validates AWS Lambda pure-Python constraint).
  2. **Training Environment:** `C:\Users\adity\AppData\Local\Programs\Python\Python313\python.exe` (Python `3.13` with `torch`, `numpy`, `pandas`).

---

## 1. What Reproduces Out-of-the-Box from the Repository

All checks below were executed on `a0bed4d` without modifying code or data:

| Check | Command (`cwd`) | Result |
|---|---|---|
| Dataset schema/oracle validator | `.venv python tools\validate_dataset.py` (`khidki\ai`) | **PASS** (`806` utterances validated, `0` errors) |
| Root integration smoke test | `.venv python -m pytest tests\test_ai_smoke.py -v` (`khidki`) | **1 passed** (`2.11s`) |
| AI unit, safety, RAG, STaR & red-team suite | `.venv python -m pytest -v` (`khidki\ai`) | **45 passed, 1 skipped** (`test_live_polly_synthesize_q1` skipped unless `RUN_AWS_TESTS=1`; `79.54s`) |
| Locked `split='test'` benchmark reproduction | `.venv python` calling `evaluate_pipeline("F_trained_hybrid_rag_star", split="test")` | **Exact match** with `ai/evaluation/results.json` (`427/457`, `2144/2285`, `false_safe=0/363`, `52/52` probes) |

---

## 2. Reproducibility Gaps Found

1. **Minimal Distribution ZIP (`Desktop/nami.zip`) Cannot Retrain `khidki-dl-v10-tuned`:**
   - Minimal ZIP (`17.31 MB`) retains inference weights (`khidki_trained_model.json`, `nami_intent_model.json`) and core data (`utterances.json`, `block_probes.json`) so inference & all 46 AI tests run cleanly, but omits `ai/dataset/external_tune_aug.json` (`98.11 MB`) and `ai/dataset/external_raw/` (`15` files, `~259 MB`) present only in the full local workspace.
2. **Missing Dataset Manifests & Provenance Metadata:**
   - `ai/tools/download_external_data.py` fetches live HuggingFace endpoints without pinning dataset revision hashes, recording licenses/attribution, or writing a manifest file (`raw/processed/splits` hashes). If an upstream HF dataset changes or goes offline, `build_external_aug.py` will not reproduce identical bytes.
3. **Training Dependencies Undeclared in `pyproject.toml` / `requirements.txt`:**
   - `ai/pyproject.toml` (`dependencies = ["jsonschema>=4.20", "boto3>=1.34"]`, `[dev] = ["pytest>=8.0"]`) does not list `[train]` extras (`torch`, `numpy`, `pandas`). Setting up a fresh virtualenv from `requirements.txt` alone fails on `tools/tune_dl_hit_trial.py` or `khidki_ai/seq_trainer.py`.
4. **AWS Lambda Handler Parity Gap:**
   - `ai/deploy/parser_handler.py` fails to enable `use_trained_model=True` in `PipelineConfig`, causing Lambda inference behavior to diverge from `backend/src/responses.py` and `eval.py`.
5. **Group-Split Provenance Absent in `utterances.json`:**
   - While exact lowercase utterance deduplication gives `0` `tune`/`test` text overlap, `utterances.json` lacks `template_family_id` or `speaker_group_id` metadata to audit structural template leakage across the `674` templated rows.
6. **Clean-Text Only Benchmark vs Real Audio:**
   - `eval.py` evaluates `F_trained_hybrid_rag_star` strictly on clean text transcripts; real-microphone / noisy / accented speech accuracy and WER/CER attribution remain unreproduced end-to-end.
