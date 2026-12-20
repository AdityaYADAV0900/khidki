# Final Project Baseline Audit (`FINAL_PROJECT_BASELINE_AUDIT.md`)

**Stage 0 Status:** PASS (All 5 frozen hashes + 3 additional baseline hashes verified; repository state, backend expectations, and current test suites confirmed)
**Repository / Branch / HEAD:** `khidki` / `demo` @ `a0bed4d`
**Working-Tree Scope:** Strictly inside `ai/` (`0` modified or untracked files in `frontend/`, `backend/`, `shared/`, `khidki_rules/`, or AWS infrastructure).

---

## 1. Model, Adapter, Rule-Engine, and Pipeline State

- **Default Model:** `khidki-dl-v11-contextual` (`ai/models/khidki_trained_model.json`, `64,254,215` B, SHA-256 `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`), resolved via `DEFAULT_MODEL_PATH` (`ai/khidki_ai/trainer.py`).
- **Experimental Model (Opt-In Only):** `khidki-dl-v12-experimental` (`ai/models/khidki_dl_v12_experimental.json`, `74,432,729` B, SHA-256 `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0`), loaded only when explicitly passed to `AiInferenceAdapter(model_path=...)` or `TrainedExtractorModel.load(...)`.
- **Intent Model:** `khidki-nami-intent-dl-v1` (`ai/models/nami_intent_model.json`, `2,623,038` B, SHA-256 `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd`).
- **Active Inference Pipeline (`AiInferenceAdapter` Contract `2.0`):**
  - `parser._normalise_input` + `PersistentTenantMemory` -> `HybridTuneRAG` (`split="tune"` only) -> `star.generate_rationale` -> `lexicon_backend.extract_raw` (with constrained RAG consensus `sim >= 0.58`/`0.78` and calibrated NN fallback on unresolved slots under asymmetric thresholds) -> fail-safe `postprocess.apply` (`R1`–`R9`, stripping `FORBIDDEN_KEYS`) -> deterministic `khidki_rules.evaluate` (`RULE_SET_VERSION = "1.0.0"`, `TP-001`..`TP-008`) + `assert_safe_output` -> verbatim `extract_evidence_spans` + separated `confidence_provenance`.
  - **Lambda Entry Point (`ai/deploy/parser_handler.py`):** Routes through `@lru_cache(maxsize=1)` `AiInferenceAdapter(model_path=None)` -> V11 default, converting outputs cleanly to `ParsedResponse v1.0` (`to_legacy_parsed_v1`) or Contract `2.0` when `event["contract_version"] == "2.0"`.
- **Authoritative Rule-Engine Interface (`ai/khidki_rules/engine.py` & `shared/contracts/parsed_response.schema.json`):**
  - Accepts schema-valid `ParsedResponse v1.0` (`household_id`, `combustion_source` in 7-enum, tri-state `indoor_use`/`occupants_at_risk`/`symptoms_reported`, `ventilation_reported` in `{"open","closed","unknown"}`, `confidence`, `uncertain_fields`, `extraction_status`, `flags` in 6-enum, optional `transcript`).
  - Enforces precedence `TP-001 > TP-003 > TP-002 > TP-005 > TP-004/TP-006 > TP-007/TP-008`; never allows AI layers to set `status`, `risk`, `advice`, or downgrade `URGENT_FOLLOWUP`/`RISK_REPORTED`.

---

## 2. Verified Artifact & Benchmark Hash Inventory

| Artifact | Path | Verified SHA-256 | Baseline Match |
|---|---|---|---|
| V11 model | `ai/models/khidki_trained_model.json` | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **MATCH** |
| Core dataset | `ai/dataset/utterances.json` | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | **MATCH** |
| Phase 10 Step 6 RC ZIP | `ai/dist/khidki_ai_layer_phase10_step6.zip` | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` | **MATCH** |
| V12 experimental model | `ai/models/khidki_dl_v12_experimental.json` | `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` | **MATCH** |
| Independent heldout v2 | `ai/dataset/v2_clean/independent_heldout_v2.json` | `383dda1896e71abc872499ed7ff88f5c3fcd39a81fc6ac6dc33243c6dbd2293a` | **MATCH** *(64-hex trailing `a` matches Stage 0)* |
| Intent model | `ai/models/nami_intent_model.json` | `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` | **MATCH** |
| Phase 9 AI ZIP | `ai/dist/khidki_ai_layer.zip` | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` | **MATCH** |
| Rules layer ZIP | `ai/dist/khidki_rules_layer.zip` | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` | **MATCH** |

---

## 3. Baseline Test Status, Known Failures & Release Package Status

- **`ai/` Test Suite (`pytest -q`):** **`91 passed, 1 failed, 1 skipped in 290.80s (0:04:50)`**
  - **Failed (1):** `tests/test_release_package.py::test_step6_package_hashes_and_historical_preservation` — asserts exact parity between working-tree Phase 11/12 source (`lexicon_backend.py`: `0754f107...`) and the frozen Phase 10 Step 6 archive (`a61bb9e2...`).
  - **Skipped (1):** Live AWS Polly test (`test_voice_aws.py::test_live_polly_synthesize_q1`, `RUN_AWS_TESTS` unset).
- **Root + Backend Suite (`pytest tests/test_ai_smoke.py backend/tests/ -q`):** **`24 passed in 8.33s`** (`0` failed, `0` skipped).
- **Release Package Status:** `khidki_ai_layer_phase10_step6.zip` is **intentionally frozen historical evidence** from Phase 10 Step 6 and does not include Phase 11/12 source changes; a new versioned release candidate will be built in Stage 6 (Part 8).

---

## 4. Backend Compatibility Findings (`backend/src/responses.py` & `models.py`)

- **Schema Validation & Persistence (`backend/src/responses.py:142-214`, `models.py:103-143`):**
  - `evaluate_and_persist()` strips `FORBIDDEN_PARSER_KEYS`, injects canonical `household_id`, validates strictly via `validate_parsed_response()` (missing/invalid fields fail-safe to `_failed_parsed` -> `UNKNOWN`), invokes `khidki_rules.evaluate()` + `assert_safe_output()`, persists `HOUSEHOLD#.../ASSESS#...` and `WARD#.../TONIGHT#...`, logs audit, and triggers `maybe_escalate()`.
- **Identified Integration Gap (Read-Only Finding — Cross-Repo Action Needed by Backend Owner):**
  - `backend/src/responses.py:41-55,104-122` (`warm_ai_pipeline()` / `default_mock_parser()`) **still imports `KhidkiPipeline` directly** rather than routing through `AiInferenceAdapter` v2.0 (`AiInferenceAdapter.infer()`), meaning the local Python server / direct backend warm path lacks Adapter v2.0's timeout isolation, corrupted-artifact telemetry, `evidence_spans`, and `confidence_provenance`. We cannot edit `backend/`, so migration steps and compatibility helpers will be documented cleanly in Part 9 (`ai/docs/backend_handover/`).

---

## 5. Outstanding Safety Limitations & Scope Boundaries

1. **Pending Clinical Review (`ai/knowledge/emergency_first_aid_registry.json`, `ai/registry/SOURCE_VERIFICATION.md`):** All emergency first-aid entries (`FA-001`..`FA-008`) remain `PENDING_CLINICAL_REVIEW`; `SafetyKnowledgeRAG` returns only `APPROVED` items (none currently approved).
2. **Adjudicated Label/Schema Gaps (Do Not Force in Phase 12):**
   - `H038`: `"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"` — cannot emit `RISK_REPORTED` with `combustion_source="unknown"` under frozen `khidki_rules/engine.py` (`COMB`-coupled); documented as a future Class 3 cross-repo schema/rule requirement.
   - `IND_027` & `IND_040`: Flagged for human label adjudication (`IND_027` lacks explicit burning verb; `IND_040` `"Can ...?"` mixes interrogative syntax with live premise under overloaded `unsupported_request`).
3. **Permitted vs. Frozen Scope:**
   - **Permitted (`ai/` only):** `ai/khidki_ai/`, `ai/lexicon/`, `ai/deploy/build_layer.py`, `ai/tests/`, `ai/tools/`, `ai/reports/`, `ai/docs/`, and new versioned archives in `ai/dist/`.
   - **Strictly Frozen / Out-of-Scope:** `ai/models/khidki_trained_model.json`, `ai/models/khidki_dl_v12_experimental.json`, `ai/models/nami_intent_model.json`, `ai/dataset/utterances.json`, `ai/dataset/v2_clean/independent_heldout_v2.json`, `ai/dist/khidki_ai_layer_phase10_step6.zip`, `ai/dist/khidki_ai_layer.zip`, `ai/dist/khidki_rules_layer.zip`, `ai/khidki_rules/`, `backend/`, `frontend/`, `shared/`, AWS infra, and Git history.
