# Phase 12 — Stage 0: Repository and Artifact Integrity Baseline Audit

**Status:** PASS (Stage 0 Gate — awaiting user review before Stage 1)
**Scope:** Strictly read-only audit inside `ai/`; no source, model, dataset, rules, or Git history modifications performed.

---

## 1. Git Branch, HEAD, and Workspace Scope

- **Branch / HEAD:** `demo` @ `a0bed4d`
- **Working-Tree Boundary:** Zero modified or untracked files outside `ai/`.
- **Phase 11 Evidence & Handover Inspected:**
  - `ai/evidence/PHASE11_STAGE3_TO_6_REPORT.md`
  - `ai/docs/PHASE11_HANDOVER_READINESS.md`

---

## 2. Verified SHA-256 Artifact & Benchmark Inventory

All SHA-256 hashes were computed directly from disk using `c:\Users\adity\Downloads\files (6)\ai\.venv\Scripts\python.exe` (Python 3.12.10):

| Artifact | Size (bytes) | Verified SHA-256 | Baseline Status |
|---|---:|---|---|
| `ai/models/khidki_trained_model.json` | 64,254,215 | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **MATCH** (Frozen V11) |
| `ai/models/nami_intent_model.json` | 2,623,038 | `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` | **MATCH** (Intent model) |
| `ai/models/khidki_dl_v12_experimental.json` | 74,432,729 | `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` | **MATCH** (V12 experimental) |
| `ai/dataset/utterances.json` | 567,340 | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | **MATCH** (Frozen core dataset) |
| `ai/dataset/v2_clean/independent_heldout_v2.json` | 74,464 | `383dda1896e71abc872499ed7ff88f5c3fcd39a81fc6ac6dc33243c6dbd2293` | **MATCH** (Independent held-out v2) |
| `ai/dataset/v2_clean/dev_unfamiliar_v2.json` | 43,859 | `0579f59bec9f5674c31009b8c245eac2fe2c223a2304b45358c9b8c2a1287c` | Recorded |
| `ai/dataset/v2_clean/train_hinglish_balanced.json` | 1,568,665 | `7fd5114925ad328ea405c4fc165ed1be856c26af35e9336d004872fb3ef50003` | Recorded |
| `ai/dataset/v2_clean/core_group_split.json` | 503,728 | `d506fef5954c0696d3f330e8f62a3bbb22a3a7cddf2a84c5e156af0f88e9f149` | Recorded |
| `ai/dataset/benchmarks/eval_real_lang.json` | 19,814 | `9aaf667730e7c92f222b8b506083bc5e1bb90400ea8b3b4fefc3de56d69a7e6d` | Recorded |
| `ai/dataset/benchmarks/eval_asr_noisy.json` | 11,109 | `0b50c363ab02c0fc07e2bbc1af80434b3d5c23a5dc7321fc9ebffeb2347395a` | Recorded |
| `ai/dataset/benchmarks/eval_ood.json` | 9,165 | `b2856d77034541878b9758afce83b82b977334af6e53eb8de94239b5d520902f` | Recorded |
| `ai/dist/khidki_ai_layer_phase10_step6.zip` | 19,432,610 | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` | **MATCH** (Frozen Phase 10 Step 6 RC) |
| `ai/dist/khidki_ai_layer_phase10_step6.manifest.json` | 12,195 | `6cc16915fb4efc34b1fb103e1e6766468949f59e12ce9b983be523846813ec6d` | Recorded |
| `ai/dist/khidki_ai_layer.zip` | 19,425,127 | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` | **MATCH** (Phase 9 ZIP) |
| `ai/dist/khidki_rules_layer.zip` | 5,520 | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` | **MATCH** (Rules ZIP) |
| `ai/evaluation/results.json` | 63,653 | `555f83edab34194b553ba1722fc83d9d1de4866672166b0e3b61bfa57757deaa` | Recorded |
| `ai/evaluation/multi_suite_results.json` | 30,607 | `9844b3f699c9a5caa48a80ab04c5fb2f63be0e7392319d2649c17b8f0e7d506c` | Recorded |

---

## 3. Model Loading, Pipeline Versions, and Inference Paths

### 3.1 Default vs. Experimental Models
- **Current Default Model:** `khidki-dl-v11-contextual` (`ai/models/khidki_trained_model.json`, `DEFAULT_MODEL_PATH` in `ai/khidki_ai/trainer.py`).
- **Experimental Model (Opt-In Only):** `khidki-dl-v12-experimental` (`ai/models/khidki_dl_v12_experimental.json`). V12 is **not** wired as the default; it is loaded only when explicitly passed via `AiInferenceAdapter(model_path="ai/models/khidki_dl_v12_experimental.json")` (`ai/khidki_ai/inference_adapter.py`) or `TrainedExtractorModel.load(...)`.
- **Intent Model:** `khidki-nami-intent-dl-v1` (`ai/models/nami_intent_model.json`, `DEFAULT_INTENT_MODEL_PATH` in `ai/khidki_ai/intent_model.py`).
- **Pipeline Preset & Rules Engine:** `PIPELINE_PRESETS["F_trained_hybrid_rag_star"]` (`ai/khidki_ai/pipeline.py`); deterministic rules `RULE_SET_VERSION = "1.0.0"` (`TP-001`..`TP-008` in `khidki_rules/engine.py`).
- **Lambda Entry Point:** `ai/deploy/parser_handler.py` (`_get_adapter()` via `@lru_cache(maxsize=1)`) initializes `AiInferenceAdapter` with `model_path=None` (defaulting to V11) and exposes `ParsedResponse v1.0` (`to_legacy_parsed_v1`) or Contract `2.0` when `event["contract_version"] == "2.0"`.

### 3.2 Isolated Neural Path vs. Complete `AiInferenceAdapter` v2.0 Path
- **Isolated Neural (`TrainedExtractorModel.predict` in `ai/khidki_ai/trainer.py`):**
  1. `_featurize` (surface TF-IDF word, phonetic, and character n-grams) + `_encode_seq_trunk` (ordered tokens `max_len=36`, Q8 Conv1D + 2-head self-attention + SwiGLU trunk).
  2. Outputs 5 temperature-scaled multi-task softmax heads (`combustion_source` [7], `indoor_use` [3], `ventilation_reported` [3], `occupants_at_risk` [3], `symptoms_reported` [3]).
- **Complete `AiInferenceAdapter` v2.0 (`ai/khidki_ai/inference_adapter.py` -> `ai/khidki_ai/pipeline.py`):**
  1. **Normalization & Memory:** `parser._normalise_input(transcript, turns)` (NFC + whitespace + multi-turn join) + `PersistentTenantMemory.get_user_context(hid)`.
  2. **Retrieval:** `HybridTuneRAG.retrieve()` over `split="tune"` (with injection boilerplate stripped).
  3. **Extraction & Fusion (`star.generate_rationale` -> `lexicon_backend.extract_raw`):**
     - `_normalize_devanagari_asr`
     - `extract_raw` (lexicon matching, `_resolve_indoor_outdoor_clauses`, `_resolve_occupants_scoped`, unlit/extinguished/shutoff handling, weak-reassurance exclusion, `_extract_contrastive_active_combustion`)
     - `STaR` turn, third-party, temporal, cooking-only, and `_phon`-nukta symptom gating
     - `HybridTuneRAG` vote (`sim >= 0.58` for `combustion_source`, `>= 0.78` for boolean/other fields)
     - `TrainedExtractorModel` neural fallback on remaining `None`/`unknown` slots (`>= 0.65`/`0.72`/`0.88` asymmetric thresholds; skipped on garble/third-party/contradiction)
  4. **Fail-Safe Postprocess (`postprocess.apply`):** Rules `R1`–`R9` (`FORBIDDEN_KEYS` strip, low-confidence `eff_conf < thr` and contradiction safe-direction nulling, monotonic safety `P3`).
  5. **Deterministic Rules Engine (`khidki_rules/engine.py`):** Authoritative classification (`TP-001`..`TP-008`) + `assert_safe_output`.
  6. **Evidence & Provenance Envelope:** `extract_evidence_spans()` verbatim slice offsets on original `transcript`, plus separated `confidence_provenance` (`model_confidence`, `rule_match_strength`, `rag_support_score`, `extraction_confidence`, `calibrated_risk_confidence`, `uncertainty_status`, `confidence_origin`).

---

## 4. Test Status & Inspection of Failing Release Package Test

- **`pytest tests/test_release_package.py -v`:** **1 failed, 1 passed** (24.52s)
  - `test_isolated_extracted_package_imports_and_e2e_scenarios`: **PASSED**
  - `test_step6_package_hashes_and_historical_preservation`: **FAILED** on line 63 (`assert pkg_sha == src_sha` for `python/khidki_ai/lexicon_backend.py`: current working-tree SHA-256 `f0ebdcf4530966505ca3b327b2c5418a2d2502b5a79637534899bc9e2913c03a` != Phase 10 Step 6 RC archive SHA-256 `a61bb9e23fdcbdce061aa61260c06e224bb561c02bdff1a68a3c173b29bebf71`).
  - **Root Cause:** `ai/tests/test_release_package.py` asserts exact working-tree SHA-256 parity across 9 files inside the intentionally frozen Phase 10 Step 6 RC ZIP (`lexicon_backend.py`, `evidence_spans.py`, `conversation_manager.py`, `inference_adapter.py`, `star.py`, `deploy/parser_handler.py`, `lexicon/hi_lexicon.json`, `models/khidki_trained_model.json`, `dataset/utterances.json`), even though Phase 11 modified AI source modules (`lexicon_backend.py`, `star.py`, `inference_adapter.py`, `conversation_manager.py`, `hi_lexicon.json`).
- **Baseline Suite Reference (`ai/tests/` + `backend/tests/` at same code state):**
  - `ai/tests/`: `88 passed, 1 failed, 1 skipped` (283.21s; skipped `test_live_polly_synthesize_q1`; failed `test_step6_package_hashes_and_historical_preservation`).
  - `tests/test_ai_smoke.py + backend/tests/`: `24 passed` (9.32s).

---

## 5. Known Limitations Documented at Stage 0 Baseline

1. **Release Package Test Failure:** `test_step6_package_hashes_and_historical_preservation` conflates frozen historical Phase 10 RC integrity with current Phase 11 source parity.
2. **Unresolved Under-Triage (`H032`, `H038`):** 2/235 reported under-triage cases on `in_domain_test` require Stage 1 root-cause tracing.
3. **Hazard-to-UNKNOWN Abstentions:** 7/45 hazard cases reported as `UNKNOWN` on `independent_heldout_v2` require Stage 2 investigation (distinguishing appropriate abstention from unsafe information loss).
4. **Holdout Exposure:** `independent_heldout_v2.json` was evaluated and error-sampled during Phase 11 and therefore cannot serve as an unexposed blind final test set without further curation in Stage 6.
5. **External / Uncompleted Validations:** Offline `E3`/`E4` `transformers` comparisons, live AWS tests (`RUN_AWS_TESTS`), real household audio (`ai/dataset/audio/`), native-speaker review, clinical review (`8/8 PENDING_CLINICAL_REVIEW`), and migration of `backend/src/responses.py` (`warm_ai_pipeline()` direct `KhidkiPipeline` caller) remain pending/outside `ai/` scope.

---

## 6. Exact Files Proposed for Modification (Stages 1–3 Plan Only — Not Modified in Stage 0)

- **Stage 1 (`H032` / `H038` Remediation, only if root-cause justified):**
  - Narrowly scoped fixes inside `ai/lexicon/hi_lexicon.json`, `ai/khidki_ai/lexicon_backend.py`, and/or `ai/khidki_ai/star.py`, plus targeted regression and counterexample tests in `ai/tests/`.
- **Stage 2 (`Hazard-to-UNKNOWN` Analysis):**
  - Read-only diagnostic script(s) in `ai/tools/` and report `ai/reports/PHASE12_STAGE2_HAZARD_UNKNOWN_ANALYSIS.md`.
- **Stage 3 (Release Package Regression Test Repair):**
  - `ai/tests/test_release_package.py` (separate frozen Phase 10 archive integrity checks from current source integrity/parity verification).
- **Stage 0–7 Diagnostic Artifacts & Reports:**
  - New markdown reports in `ai/reports/` and diagnostic scripts in `ai/tools/` strictly inside `ai/`.

---

**Stage 0 Outcome:** PASS — Baseline artifacts, hashes, inference paths, test failure cause, and Stage 1–3 modification plan verified and recorded without mutating any code, weights, or datasets. Ready for review before starting Stage 1.
