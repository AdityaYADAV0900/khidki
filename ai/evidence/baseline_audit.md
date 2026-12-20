# Phase 0 — Baseline Audit Report (`ai/`)

- **Audit Date:** 2026-12-18
- **Git Commit:** `a0bed4d` (`demo` branch; `main` untouched at `92c2d5b`)
- **Scope:** Read-only verification of inference model loading, artifact architecture, dataset provenance/leakage, test suite health, metric reproduction, README accuracy, and incomplete components prior to any Phase 1+ changes.

---

## 1. Which Model Is Actually Loaded During Inference?

| Inference Entrypoint | Pipeline Preset | `khidki-dl-v10-tuned` Loaded? | Notes |
|---|---|---|---|
| `backend/src/responses.py` (`warm_ai_pipeline`) | `F_trained_hybrid_rag_star` | **Yes** (`50e9e06c...`) | Passes preset object directly (`use_trained_model=True`). |
| `khidki_ai.eval.evaluate_pipeline("F_trained_hybrid_rag_star")` | `F_trained_hybrid_rag_star` | **Yes** (`50e9e06c...`) | Used in locked evaluation and reproduction runs. |
| `ai/deploy/parser_handler.py` (`_get_pipeline`) | `F_trained_hybrid_rag_star` (intended) | **No (`trained_model=None`)** | **Confirmed bug:** manually constructs `PipelineConfig(...)` and omits `use_trained_model=base.use_trained_model`, silently defaulting to `use_trained_model=False` (`E_hybrid_rag_star` behavior in Lambda). |
| `khidki_ai.parser.parse` | Standalone `lexicon_backend` / `bedrock_backend` | **No** | Lightweight parser API does not load `KhidkiPipeline` or `khidki_trained_model.json`. |
| `backend/src/telephony_service.py` | `NamiIntentModel.load()` | Loads `khidki-nami-intent-dl-v1` | Pure-Python SwiGLU + linear classifier (`12` intents) loaded from `ai/models/nami_intent_model.json`. |

---

## 2. Architecture Match vs Trained Artifact

Verified by inspecting `ai/models/khidki_trained_model.json` (`61,442,006` bytes, SHA-256 `50e9e06c067a0429d5f5d5e9e13435cb6b4ca7e534e9e9092978722c7c3c3117`) against `ai/khidki_ai/seq_trainer.py` and `ai/khidki_ai/trainer.py`:

- **Verified Match:**
  - `model_version`: `khidki-dl-v10-tuned`, `architecture`: `DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8`, `hit_trial_winner`: `Trial_C_HighSupCon_Focal2`.
  - Sequence trunk (`seq_trunk`, 28 keys): `seq_vocab=5660`, `max_len=36`, `d_seq=32`, `trunk_dim=48`, quantized `emb`, 1D conv (`conv_w`), self-attention (`wq`, `wk`, `wv`, `wo`), LayerNorms (`conv_ln_*`, `attn_ln_*`, `trunk_ln_*`), attention pool (`w_pool`, `b_pool`), and SwiGLU trunk (`wt1`, `wtg`).
  - Task heads (`heads`, 5 tasks): `hidden_dim=40`, `activation='swiglu'`, sparse TF-IDF linear weights (`weights`), sparse Q8 head MLPs (`W1`, `W_gate`), sequence projections (`w_seq`), temperatures (`0.75` per head), and hyperparams (`epochs=16, lr=0.011, focal_gamma=2.0, label_smoothing=0.04, supcon_weight=0.2, ext_budget=0.8`).
  - `_quantize_mat_q8` in `seq_trainer.py` really applies Q8 quantization to sequence trunk and sparse head matrices.
- **Discrepancy in `ai/evaluation/ai-evaluation-report.md` & `README.md`:**
  - `eval.py` writes heading `"5 Pipeline Combinations"` in `ai-evaluation-report.md` even though the ablation table has **6** presets (`A` through `F`).
  - `ai/evaluation/results.json` has `git_commit: "fbe76fe"` because `eval --full-eval` ran immediately prior to commit `a0bed4d`.
  - `README.md` lists `p50=34.75ms, p95=61.59ms` from earlier `v8-seq` rather than `v10-tuned`'s measured test latency (`p50=64.43ms, p95=109.59ms` in `results.json`; `p50=63.03ms, p95=105.88ms` in Phase 0 reproduction).

---

## 3. Dataset Provenance, Reproduction & Split Leakage

- **Core Dataset (`ai/dataset/utterances.json`, SHA-256 `f5baaece...`):**
  - `806` items (`tune=349`, `test=457`), sources: `templated=674` (`278 tune / 396 test`), `handcrafted=101` (`40 tune / 61 test`), `curated=31` (`31 tune / 0 test`).
  - **Passes `validate_dataset.py` cleanly** (0 schema/consistency/oracle failures).
  - **Exact string overlap (`tune` vs `test`):** `0`.
  - **Structural weakness:** `26 of 30` categories appear in both `tune` and `test`, and `674/806` (`83.6%`) are `templated` without template-family group IDs guaranteeing unseen template structures in `test`.
- **External & Augmented Corpus (`ai/dataset/external_tune_aug.json`, local-only):**
  - Contains `173,406` rows (`split='tune'` only), sourced from 13 HuggingFace datasets + `1,962` `tune_asr_paraphrase` variants (`EXT_RAW_COUNT=15` JSON files in `ai/dataset/external_raw/`).
  - **Traceability gaps:** No dataset manifest with HuggingFace dataset commit SHAs, licenses, download timestamps, or `external_tune_aug.json` SHA-256 checks. Minimal zip exports (like `Desktop/nami.zip`) intentionally omit `external_raw/` (`~259 MB`) and `external_tune_aug.json` (`98.11 MB`), preventing scratch retraining from the zip alone.
  - **Training sample count ambiguity (`26,184` in `tune_dl_hit_trial.py`):** Includes upsampled `core` (`349x2`), `heat_items` (`12x4`), counterfactual pairs (`349x3`), `1,962` ASR paraphrases, and `23,350` HF rows conservatively labeled `UNKNOWN` via `DOMAIN_SKIP`. `external_tune_aug` acts as negative/out-of-domain regularization, not `25k` independent real household reports.

---

## 4. Test Suite & Evaluation Reproduction

- **AI Suite (`ai/tests`, Python 3.12 `.venv`):** **`45 passed, 1 skipped`** in `79.54s` (`test_live_polly_synthesize_q1` skipped because `RUN_AWS_TESTS=False`).
- **Root Integration Smoke Test (`tests/test_ai_smoke.py`):** **`1 passed`** in `2.11s`.
- **Locked Test Reproduction (`evaluate_pipeline("F_trained_hybrid_rag_star", split="test")` at `a0bed4d`):**
  - Matched `results.json` identically on every count:
    - Status agreement: `427/457` (`93.4%, 95% CI 90.8-95.4`)
    - Field accuracy (`ALL`): `2144/2285` (`93.8%, 95% CI 92.8-94.7`)
    - False-safe errors: `0/363` | Under-triage: `0/457` | Over-triage: `30/457` | Danger-direction field errors: `0`
    - `UNKNOWN` recall: `109/128` (`85.2%`) | Dialect status agreement: `191/204` (`93.6%`)
    - Red-team probes blocked: `52/52` | Schema valid: `457/457`
    - Source breakdown: `templated=373/396` (`94.2%`), `handcrafted=54/61` (`88.5%`).

---

## 5. Incomplete / Missing Components Identified

1. **AWS Lambda trained-model flag bug:** `ai/deploy/parser_handler.py` fails to copy `use_trained_model=base.use_trained_model`.
2. **Real-audio ASR benchmark gap:** Evaluation ran purely on authored/templated clean text; live `hi-IN` Whisper/Transcribe robustness on accented, quiet, noisy, multi-speaker audio is unmeasured beyond a 5-clip TTS benchmark (`eval_audio_e2e.py`).
3. **Human Dialect & Source Verification Pending:** `ai/evidence/label_review.md` (`PENDING_NATIVE_REVIEW`) and `ai/registry/SOURCE_VERIFICATION.md` (`ADV-001`, `ADV-002`, `EMG-001` `PENDING`, `0 APPROVED` items) are incomplete; Nami's `112/108` evacuation emergency first-aid response in `backend/` is not backed by an approved clinical registry in `ai/registry/`.
4. **Conversational vs Safety Separation & Output Contract:** `khidki-nami-intent-dl-v1` only classifies `12` fixed intents; open conversational replies and first-aid/web fallback live in `backend/src/telephony_service.py` rather than a cleanly separated `ai/` conversational + evidence-span contract.
5. **Dual Environment Dependencies:** `ai/pyproject.toml` and `ai/requirements.txt` omit `torch`, `numpy`, and `pandas` needed by `seq_trainer.py`, `tune_dl_hit_trial.py`, and `download_external_data.py` (which run under system Python 3.13 instead of `.venv`).
6. **Evidence Spans & Confidence Calibration Benchmarks:** `ParsedResponse` outputs aggregate `confidence` and `uncertain_fields` without per-field text evidence spans or measured Brier/ECE calibration scores on out-of-distribution inputs.
