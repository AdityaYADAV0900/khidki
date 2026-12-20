# Phase 11 — Stage 7 Model & AI Subsystem Handover Readiness Guide

- **Date:** 2026-12-19
- **Handover Status:** **`VERIFIED WITH LIMITATIONS`** *(Reproducible artifacts, automated tests, separated confidence provenance, and locked Stage 6 independent benchmark evidence are ready for engineering review; **not** clinically validated or field-tested with consented rural audio.)*

---

## 1. Delivered Model & Dataset Artifacts

| Artifact | Path | Status & Role | SHA-256 / Size |
|---|---|---|---|
| **Baseline Model (`khidki-dl-v11-contextual`)** | `ai/models/khidki_trained_model.json` | **Frozen Baseline Default** (Phase 9/10 RC parity) | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (`64,254,215` B) |
| **Experimental Candidate (`khidki-dl-v12-experimental`)** | `ai/models/khidki_dl_v12_experimental.json` | **Staged Phase 11 Candidate** (M2 `32_48_40` on Stage 2 de-confounded data, `core_dev`-calibrated `T=1.30` on `combustion_source`; `+17.0%` isolated accuracy & `-51%` ECE on locked `independent_heldout_v2`) | `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` (`74,432,729` B) |
| **Intent Classifier (`khidki-nami-intent-dl-v1`)** | `ai/models/nami_intent_model.json` | **Active Conversational Router** (paired with Stage 5 OOD language/gibberish gating) | `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` (`2,623,038` B) |
| **Phase 10 RC Package** | `ai/dist/khidki_ai_layer_phase10_step6.zip` | **Preserved Historical RC** (unchanged during Phase 11) | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` |
| **Clean Stage 2 Datasets & Locked Bench** | `ai/dataset/v2_clean/` | `core_group_split.json`, `train_hinglish_balanced.json`, `dev_unfamiliar_v2.json`, locked `independent_heldout_v2.json`, `stage2_dataset_manifest.json` | Recorded in `stage2_dataset_manifest.json` |

### Selecting Baseline vs. Experimental Candidate
- `AiInferenceAdapter()` defaults to `ai/models/khidki_trained_model.json` (`khidki-dl-v11-contextual`) so existing Lambda and contract guarantees stay identical.
- To opt into the Phase 11 experimental model explicitly without touching defaults:
  ```python
  adapter = AiInferenceAdapter(model_path="ai/models/khidki_dl_v12_experimental.json")
  ```
- **Recommendation:** Keep `khidki-dl-v11-contextual` as the production default while backend & safety reviewers adjudicate: (a) fixing `H032`/`H038` (`gas heater` lexical entry / `under_triage=0` on `in_domain_test`), and (b) promoting neural-lexicon arbitration for unfamiliar English/Hinglish descriptions before cutting a Phase 11 Lambda layer ZIP.

---

## 2. Updated Inference Contract Additions (`Contract v2.0`, Backward-Compatible)

`AiInferenceAdapter.infer(...)` preserves `contract_version="2.0"`, strict `ParsedResponse v1.0` (`structured_extraction`), and `confidence: float`, and now exposes `confidence_provenance` (at top-level and inside `dashboard_modules.analytics_telemetry`):

```json
{
  "model_confidence": 0.8421,
  "model_mean_prob": 0.8914,
  "rule_match_strength": 0.9,
  "rag_support_score": 0.512,
  "extraction_confidence": 0.9,
  "calibrated_risk_confidence": 0.8682,
  "uncertainty_status": "complete_verified",
  "confidence_origin": "hybrid_rules_and_calibrated_nn",
  "ml_applied_fields": []
}
```

Backend consumers **must**:
1. Continue passing `structured_extraction` directly to `khidki_rules.evaluate` (`backend/src/responses.py`). Never bypass or override deterministic triage using `confidence`, `calibrated_risk_confidence`, or `conversational_response`.
2. Migrate `backend/src/responses.py:warm_ai_pipeline()` from direct `KhidkiPipeline` calls to `AiInferenceAdapter` v2.0 per `ai/docs/PHASE10_BACKEND_INTEGRATION_REQUIREMENTS.md`.
3. Log `calibrated_risk_confidence`, `uncertainty_status`, and `confidence_origin` for analytics dashboards instead of treating heuristic `rule_match_strength` (`0.72` / `0.90`) as a calibrated probability.

---

## 3. Full Reproducibility Commands

Run from `khidki/ai/`:
1. **Rebuild & verify clean Stage 2 datasets + zero leakage:**
   `..\.venv\Scripts\python.exe tools/build_phase11_stage2_datasets.py`
2. **Retrain Stage 3/4 experimental candidate & fit dev temperatures (requires Python 3.13 + PyTorch/NumPy):**
   `C:\Users\adity\AppData\Local\Programs\Python\Python313\python.exe tools/calibrate_phase11_stage4.py`
3. **Run Stage 6 independent benchmark & adapter validation:**
   `..\.venv\Scripts\python.exe tools/evaluate_phase11_final.py`
4. **Run complete pure-Python test suite (zero torch/numpy dependency):**
   `..\.venv\Scripts\python.exe -m pytest -q`
   And from `khidki/`:
   `..\ai\.venv\Scripts\python.exe -m pytest tests/test_ai_smoke.py backend/tests -q`

---

## 4. Verification Summary & Explicit Known Limitations

### 4.1 Post-Edit Test Outcomes (`task-3616`)
- **`ai/tests/` (`pytest -q`):** **`88 passed, 1 failed, 1 skipped`** (`283.21s`):
  - **Passed (`88`):** All core AI, Stage 2 zero-leakage/dataset (`test_stage2_datasets.py`), Stage 4 calibration provenance & Stage 5 robustness (`test_stage4_stage5_robustness.py`), Phase 8/10 adapter contract, Lambda handler, safety regression, RAG/STaR, red-team (`52/52`), postprocess, tenant isolation, voice mock/robustness, and isolated package extraction (`test_isolated_extracted_package_imports_and_e2e_scenarios`) tests passed.
  - **Skipped (`1`):** `test_live_polly_synthesize_q1` (`RUN_AWS_TESTS` unset).
  - **Failed (`1`):** `tests/test_release_package.py::test_step6_package_hashes_and_historical_preservation` (`Hash mismatch for python/khidki_ai/lexicon_backend.py`) — expected because `ai/dist/khidki_ai_layer_phase10_step6.zip` (`d3d72efe...`) was intentionally kept **immutable** per Phase 11 baseline constraints while Phase 11 updated `lexicon_backend.py`, `star.py`, `inference_adapter.py`, `conversation_manager.py`, `trainer.py`, `seq_trainer.py`, and `hi_lexicon.json`. A new Lambda ZIP build is required whenever Phase 11 changes are promoted.
- **`tests/test_ai_smoke.py` + `backend/tests/` (`pytest -q`):** **`24 passed`** (`9.32s`).

### 4.2 Known Limitations & Non-Claims

1. **Not Clinically Validated:** `8/8` entries in `ai/knowledge/emergency_first_aid_registry.json` remain `PENDING_CLINICAL_REVIEW`.
2. **Dialect & Real Household Audio Pending:** Regional dialect labels remain `PENDING_NATIVE_REVIEW`; `ai/dataset/audio/` contains zero real household WAV/MP3 recordings (Phase 7 synthetic TTS+DSP baseline only).
3. **Offline Foundation Comparisons Unavailable:** `E3`/`E4` (`IndicBERT`, `MuRIL`, `XLM-R`) remain unexecuted offline (`transformers`/`sentencepiece` not installed).
4. **Dual Backend Path Unchanged Per Scope:** `backend/src/responses.py` still instantiates `KhidkiPipeline` directly (`backend/` was not modified during Phase 11).
5. **Phase 10 RC ZIP Not Rebuilt:** `ai/dist/khidki_ai_layer_phase10_step6.zip` stays byte-identical to Phase 10 Step 6 (`d3d72efe...`) and does not bundle Phase 11 updates.
6. **Remaining Under-Triage Edge Cases:** `2/235` `hazard_to_unknown` on `in_domain_test` (`H032`, `H038`) and `7/45` (`15.6%`) `hazard_to_unknown` on `independent_heldout_v2` show further work is needed on English hazard phrasing (`"gas heater"`, `"lit charcoal indoors"`) and neural-lexicon arbitration.
