# Final Release Candidate Audit (`FINAL_RELEASE_CANDIDATE_AUDIT.md`)

- **Audit Date:** 2026-12-19
- **Release Version:** `v2.1.0-rc1` (`khidki_ai_layer_v2_1_rc.zip`)
- **Stage 6 Packaging Gate:** **`PASS`** *(Historical Phase 9 & Phase 10 Step 6 ZIPs preserved byte-for-byte; `v2.1.0-rc1` ZIP matches working-tree SHA-256s, strips locked evaluation splits, passes isolated `python -I` E2E verification, and passes Lambda size limits.)*
- **Operational Scope Classification:** Release-candidate AI/ML subsystem packaged for backend handover; **not** live AWS-deployed or clinically certified.

---

## 1. Release Package Summary & Preserved Historical Archives

| Artifact | Path | Compressed Size | Uncompressed Size | SHA-256 | Role & Status |
|---|---|---:|---:|---|---|
| **New Versioned RC (`v2.1.0-rc1`)** | `ai/dist/khidki_ai_layer_v2_1_rc.zip` | `19,457,294` B (`18.56 MB`) | `67,736,221` B (`64.60 MB`) | `2a6811b60540fb5f15444e427047a4307e6c7cceb629b25adec6bf283b8c84c9` | **Active Release Candidate** (`59` entries; under `50 MB` zipped / `250 MB` unzipped Lambda limits) |
| **RC Manifest** | `ai/dist/khidki_ai_layer_v2_1_rc.manifest.json` | — | — | Recorded in file | Per-file SHA-256 inventory (`package_version="v2.1.0-rc1"`, `adapter_contract_version="2.0"`) |
| **Rules Layer** | `ai/dist/khidki_rules_layer.zip` | `5,520` B | — | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` | **Frozen Baseline Preserved** |
| **Phase 10 Step 6 RC** | `ai/dist/khidki_ai_layer_phase10_step6.zip` | `19,432,610` B | `67,922,096` B | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` | **Frozen Historical Evidence Preserved** |
| **Phase 9 AI Layer** | `ai/dist/khidki_ai_layer.zip` | `19,425,127` B | — | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` | **Frozen Historical Evidence Preserved** |

---

## 2. Exclusion & Source-Parity Verification (`v2.1.0-rc1`)

Verified automatically by `ai/tests/test_release_package.py`:

1. **Zero Locked Evaluation Data Bundled:**
   - `python/dataset/utterances.json` inside `khidki_ai_layer_v2_1_rc.zip` is dynamically filtered to **`split == "tune"` only (`349` rows)** (`excludes_locked_eval_splits=True`; `0` locked `test` rows).
   - `dataset/v2_clean/`, `dataset/benchmarks/`, `dataset/block_probes.json`, `dataset/external_raw/`, and `dataset/external_tune_aug.json` are excluded.
2. **Zero Dev Caches, Virtual Envs, Secrets, or Unpromoted Bloat:**
   - `.venv`, `.env`, `__pycache__`, `whisper/`, and unpromoted `khidki_dl_v12_experimental.json` (`74.43 MB`) are absent (`0` hits in ZIP entries and `0` secrets across workspace `SECRET_HITS: []`).
3. **100% Runtime Code & Model Hash Parity:**
   - Working-tree SHA-256 matches for `khidki_ai/{lexicon_backend,evidence_spans,conversation_manager,inference_adapter,star,eval,trainer}.py`, `deploy/{parser_handler,voice_handler}.py`, `lexicon/hi_lexicon.json`, `models/khidki_trained_model.json` (`8b6a1075...`), and `models/nami_intent_model.json` (`821f0219...`).

---

## 3. Isolated `python -I` Extracted-Package Test Results

Executed via `pytest tests/test_release_package.py -v` -> **`2 passed in 21.80s`**:

- **Extracted Imports (`python -I`, workspace paths stripped):** `parser_handler`, `khidki_ai.inference_adapter.AiInferenceAdapter`, `CONTRACT_VERSION="2.0"`, and `khidki_rules` resolve strictly from temporary extracted `python/` directory with exact `khidki_trained_model.json` SHA-256 verified.
- **Stage 3B + Safety Scenarios inside Extracted Layer:**
  - Devanagari ASR splits + absent children -> `RISK_REPORTED` with verbatim substring spans.
  - Gas heater in bedroom -> `other_combustion`, `indoor_use=True` -> `RISK_REPORTED`.
  - Unlit placed charcoal (`"rakh diye"`) + closed airflow vent -> `ventilation_reported="closed"`, `indoor_use=None` -> `UNKNOWN`.
  - Contradiction + indirect smoldering -> `flags=["contradiction"]`, `UNKNOWN`.
  - Outdoor rooftop charcoal -> `NO_HAZARD_REPORTED`.
  - Multi-tenant isolation (`TEN-ISO-1` / `TEN-ISO-2`) + `PermissionError` on cross-tenant read.
  - Failure injections (corrupt model JSON -> `URGENT_FOLLOWUP` rules fallback; timeout -> `timeout_fallback` `UNKNOWN`; malformed forbidden key -> `malformed_response_fallback`; malformed Lambda events -> valid `failed` `ParsedResponse v1.0`).

---

## 4. Operational Notes for Deployment Team

- Local Lambda layer verification used extracted `.zip` archives under `python -I` (`Python 3.12.10`). Live AWS SAM / Lambda ARN publication (`ai/deploy/snippet.yaml` currently references `khidki_ai_layer.zip`) must be pointed to `khidki_ai_layer_v2_1_rc.zip` when Dev1/Infra promotes this release candidate.
