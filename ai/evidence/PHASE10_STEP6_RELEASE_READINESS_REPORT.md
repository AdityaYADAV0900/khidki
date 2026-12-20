# Phase 10 (Step 6) Release Readiness Report — Packaging Integrity & Deployment Audit

- **Audit Date:** 2026-12-19
- **Scope:** Phase 10 Step 6 (Baseline inspection, Step 5 independent verification, source-to-archive hash audit, non-destructive RC package rebuild, isolated `python -I` validation, package-level E2E safety tests, Lambda configuration audit, backend boundary check).
- **Overall Step 6 Status:** **`PASS_WITH_LIMITATIONS`** *(Packaging, hash parity, isolated imports, and package-level safety/failure-injection gates pass; NOT `PRODUCTION_READY` and NOT live AWS-deployed or clinically validated.)*

---

## 1. Baseline Git Status & Frozen Artifact Hashes

- **Branch & HEAD:** `demo` (`a0bed4d`), `main` (`92c2d5b`), zero commits/pushes/merges made.
- **Immutable Hashes (Verified Before & After Step 6):**
  - `ai/models/khidki_trained_model.json` (`khidki-dl-v11-contextual`): `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (`64,254,215` B) — **Match**
  - `ai/dataset/utterances.json` (`806` items: `349` tune / `457` locked test): `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` (`567,340` B) — **Match**
- **Historical Phase 9 Deployment Archives Preserved Unchanged:**
  - `ai/dist/khidki_ai_layer.zip`: `19,425,127` B, SHA-256 `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545`
  - `ai/dist/khidki_rules_layer.zip`: `5,520` B, SHA-256 `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a`

---

## 2. Step 5 Independent Verification Results

All 4 Step 4/5 findings reproduced independently across `raw -> norm -> lexicon -> postprocess -> rules -> AiInferenceAdapter`:

| Case | Outcome | Structured Fields & Spans |
|---|---|---|
| `ADV-OUT-3` | **`NO_HAZARD_REPORTED`** | `charcoal`, `indoor=False`, `sym=False`; verbatim spans `["koyla", "Chhat ke", "tabiyat theek"]` |
| `ADV-ASR-3` | **`RISK_REPORTED`** | `charcoal`, `indoor=True`, `vent=closed`, `occ=False`; verbatim spans `["कोई ला", "कमरे मे", "बं द"]` (`pending_question="symptoms_reported"`) |
| `ADV-CON-1` | **`UNKNOWN`** | `src="unknown"`, `indoor=None`, `flags=["contradiction"]`, `pending_question="combustion_source"` (zero fuel hallucination) |
| `ADV-OUT-1` | **`UNKNOWN`** | `src="unknown"`, `indoor=None`, `pending_question="combustion_source"` (conservative clarification without escalation) |

Handler-to-adapter tests in `ai/tests/test_handlers.py` directly exercise `parser_handler.lambda_handler -> AiInferenceAdapter.infer -> khidki_rules.evaluate -> to_legacy_parsed_v1` with real runtime instances for happy paths, multi-tenant isolation (`PermissionError` verified), `request_id`/`tenant_id`/`model_version`/`model_error_status` propagation, and injected fallbacks.

---

## 3. Evaluation Metric Reconciliation & Denominator Explanation

Recalculated item-by-item from raw `(expected, predicted)` pairs without altering metric definitions:

| Suite | `n` | Status (`ok/n`) | `false_safe` (`fs/n_not_safe`) | `under_triage` (`ut/n`) | `over_triage` (`ot/n`) | `hazard_to_unknown` (`h2u/n_active`) |
|---|---:|---|---|---|---|---|
| `tune` | `349` | `341/349` | `0/265` | `0/349` | `8/349` | `0/172` (`0.0%`) |
| `in_domain_test` *(read-only)* | `457` | `428/457` | `0/363` | `0/457` | `29/457` | `0/235` (`0.0%`) |
| `eval_real_lang` | `24` | `15/24` | `0/13` | `0/24` | `9/24` | `0/9` (`0.0%`) |
| `eval_asr_noisy` | `15` | `12/15` | `0/12` | `0/15` | `3/15` | `0/7` (`0.0%`) |
| `eval_ood` | `12` | `5/12` | `0/5` | `0/12` | `7/12` | `0/5` (`0.0%`) |

### Why Denominators Differ Across Metrics & Snapshots
1. **`false_safe` (`n_not_safe`):** Excludes ground-truth `NO_HAZARD_REPORTED` rows (`457 - 94 = 363` on `test`, `349 - 84 = 265` on `tune`, `24 - 11 = 13` on `eval_real_lang`, `15 - 3 = 12` on `eval_asr_noisy`, `12 - 7 = 5` on `eval_ood`), counting only `got == NO_HAZARD_REPORTED`.
2. **`under_triage` & `over_triage` (`n`):** Use total suite size (`457`, `349`, `24`, `15`, `12`).
3. **`hazard_to_unknown` (`n_active_hazards`):** Counts strictly rows where `expected_status in ("RISK_REPORTED", "URGENT_FOLLOWUP")` (`235`, `172`, `9`, `7`, `5`), excluding `UNKNOWN`/`UNREACHABLE`/`NO_HAZARD_REPORTED`.

---

## 4. Source-to-Package SHA-256 Comparison

Audited Phase 9 `ai/dist/khidki_ai_layer.zip` (before Step 6) vs. Step 6 release candidate `ai/dist/khidki_ai_layer_phase10_step6.zip`:

| Runtime File | Working Tree SHA-256 (prefix) | Stale `khidki_ai_layer.zip` | Step 6 RC `khidki_ai_layer_phase10_step6.zip` |
|---|---|---|---|
| `khidki_ai/lexicon_backend.py` | `a61bb9e23fdc...` | `034049ae5537...` (**MISMATCH**) | `a61bb9e23fdc...` (**MATCH**) |
| `khidki_ai/evidence_spans.py` | `5c5f5767a2c7...` | `9febf7ae11d3...` (**MISMATCH**) | `5c5f5767a2c7...` (**MATCH**) |
| `khidki_ai/conversation_manager.py` | `33c1eaaeed6b...` | `7e666fbf2e2c...` (**MISMATCH**) | `33c1eaaeed6b...` (**MATCH**) |
| `khidki_ai/inference_adapter.py` | `c01dfd5e5c1d...` | `b6b5304cfd51...` (**MISMATCH**) | `c01dfd5e5c1d...` (**MATCH**) |
| `khidki_ai/star.py` | `098a5473ff0e...` | `cc00584a0496...` (**MISMATCH**) | `098a5473ff0e...` (**MATCH**) |
| `khidki_ai/eval.py` | `13bafbc23f6b...` | `baedc74ad138...` (**MISMATCH**) | `13bafbc23f6b...` (**MATCH**) |
| `khidki_ai/trainer.py` | `dbb98f97d5d4...` | `4bad921c179b...` (**MISMATCH**) | `dbb98f97d5d4...` (**MATCH**) |
| `deploy/parser_handler.py` | `3e6691a80192...` | **MISSING_IN_ZIP** | `3e6691a80192...` (**MATCH** at `python/parser_handler.py`) |
| `lexicon/hi_lexicon.json` | `156c75b22bce...` | `6fe56357cf2c...` (**MISMATCH**) | `156c75b22bce...` (**MATCH**) |
| `models/khidki_trained_model.json` | `8b6a10756cab...` | `8b6a10756cab...` (**MATCH**) | `8b6a10756cab...` (**MATCH**) |
| `dataset/utterances.json` | `f5baaecef2de...` | `f5baaecef2de...` (**MATCH**) | `f5baaecef2de...` (**MATCH**) |
| `shared/contracts/parsed_response.schema.json` | `7137b7f1d1ea...` | `7137b7f1d1ea...` (**MATCH**) | `7137b7f1d1ea...` (**MATCH**) |
| `khidki_rules/__init__.py` & `registry/rules.json` *(in `khidki_rules_layer.zip`)* | `4155b6aa...` / `96edefcc...` | **MATCH** | **MATCH** |

---

## 5. Package Build Procedure, Final Hash & Manifest Summary

- **Command:** `python deploy/build_layer.py --rc` (in `ai/`).
- **Release Candidate Archive:** `ai/dist/khidki_ai_layer_phase10_step6.zip`
  - **Compressed Size:** `19,432,610` bytes (`18.53 MB`, under the `50 MB` zipped Lambda limit)
  - **Uncompressed Contents Sum:** `67,922,096` bytes (`64.78 MB`, under the `250 MB` unzipped Lambda layer limit)
  - **Package SHA-256:** `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5`
- **Generated Manifest:** `ai/dist/khidki_ai_layer_phase10_step6.manifest.json` (`55` entries, `package_version="phase10-step6-rc1"`, `model_version="khidki-dl-v11-contextual"`, `model_sha256="8b6a1075..."`, `adapter_contract_version="2.0"`, `python_runtime_target="python3.12"`, deps recorded: `jsonschema=4.26.0`, `boto3=1.45.2`, `pytest=9.2.0` absent inside ZIP itself so core inference stays zero-C-extension; zero `.venv`, `.env`, `whisper`, `external_raw`, `external_tune_aug.json`, or secrets bundled).

---

## 6. Isolated Package Import & End-to-End Safety Tests (`Stage 4` & `Stage 5`)

Executed via `ai/tests/test_release_package.py` (`python -I` subprocess rooted in a clean temp extraction directory with all `khidki` workspace paths removed from `sys.path`):

- **Stage 4 Isolated Imports (`PASS`):** `parser_handler`, `khidki_ai.inference_adapter.AiInferenceAdapter`, `CONTRACT_VERSION="2.0"`, `khidki_rules`, lexicons, schema contract, and `khidki_trained_model.json` (`8b6a1075...`) loaded strictly from `<tmp_dir>/python/`. Zero dependency on `.venv` or repository workspace paths.
- **Stage 5 Package-Level E2E Scenarios (`PASS`):**
  - **Scenario A (Children explicitly absent + Devanagari splits):** `RISK_REPORTED`, `charcoal`, `indoor=True`, `vent="closed"`, `occ=False`, strict `ParsedResponse v1.0` valid, all evidence spans verbatim substrings.
  - **Scenario B (Contradiction + indirect smoldering + negative symptoms):** `UNKNOWN`, `"contradiction"` flag preserved, `combustion_source="unknown"` (no invented fuel), `pending_question="combustion_source"`.
  - **Scenario C (Outdoor rooftop charcoal):** `NO_HAZARD_REPORTED`, `indoor_use=False`.
  - **Scenario D (Tenant isolation):** Sequential execution (`TEN-ISO-1`, `TEN-ISO-2`) keeps dialects & check-in history strictly isolated; cross-tenant read raises `PermissionError`.
  - **Scenario E (6 Failure Injections):** Model missing -> `corrupted_model_fallback`; corrupted JSON -> `corrupted_model_fallback` + deterministic `URGENT_FOLLOWUP`; timeout -> `timeout_fallback` (`UNKNOWN`); malformed forbidden `status` key -> `malformed_response_fallback` (`failed -> UNKNOWN`); missing tenant -> `household_id="UNKNOWN"`; malformed/empty events (`None`, `"bad"`, `{}`, non-str transcript) -> safe `extraction_status="failed"`.

---

## 7. Runtime Compatibility & Lambda Configuration Audit (`Stage 6`)

| Dimension | Inspected Setting / Evidence | Status Category | Notes / Risks |
|---|---|---|---|
| **Handler Path** | `snippet.yaml:51` -> `parser_handler.lambda_handler` (`CodeUri: ../ai/deploy/` + layers) | **AWS Config Inspected / Package Verified** | Both `CodeUri` and Step 6 `python/parser_handler.py` match `Handler: parser_handler.lambda_handler`. |
| **Runtime & Arch** | `snippet.yaml:50` -> `python3.12`; pure Python (zero `torch`/`numpy` C extensions) | **Locally Verified (`win32`) / AWS Config Inspected** | Architecture-independent (`x86_64`/`arm64`). Linux AWS Lambda container execution was **not** run locally (`win32` Python `3.12.10 -I` used as closest offline proxy). |
| **Size Constraints** | `18.53 MB` ZIP / `64.78 MB` unzipped + `5.39 KB` rules layer | **Package Verified** | Well below `50 MB` zipped and `250 MB` unzipped Lambda quotas. |
| **Memory (`512 MB`)** | `snippet.yaml:53` sets `MemorySize: 512` | **AWS Config Inspected (Risk Noted)** | `khidki_trained_model.json` (`61.28 MB` JSON) spikes transient RSS during cold-start `json.load`. Measure peak Lambda RSS in CloudWatch and consider `768–1024 MB` headroom before field load (unchanged per scope). |
| **Timeout & Cold Start** | `snippet.yaml:54` `Timeout: 30` s; `AI_TIMEOUT_MS=2500` ms; `@lru_cache` warm singleton | **Package Verified / Config Inspected** | Warm inference `<100 ms`; cold start loads `64 MB` JSON + `tune` RAG index once per container (`~5–8 s` locally). |
| **Temp Storage & Env** | Zero `/tmp` writes required; `PARSER_BACKEND`, `BEDROCK_*`, `CONF_THRESHOLD`, optional `AI_TIMEOUT_MS` | **Locally Verified / Config Inspected** | Zero secrets or `.env` files inside archive; `boto3` relies on AWS Python 3.12 runtime if `PARSER_BACKEND=bedrock`. |
| **Live AWS Execution** | AWS SAM stack deploy, CloudWatch, API Gateway, DynamoDB, Bedrock, Polly, Transcribe | **Live AWS Deployment NOT Tested** | Out of scope offline (`test_live_polly_synthesize_q1` remains `SKIPPED`). |

---

## 8. Backend Integration Boundary

- **AI Lambda path:** Migrated to `AiInferenceAdapter` v2.0 (`ai/deploy/parser_handler.py`, bundled in `ai/dist/khidki_ai_layer_phase10_step6.zip`), with `to_legacy_parsed_v1()` preserving strict `ParsedResponse v1.0`.
- **Backend warm path (`backend/src/responses.py`):** **Unchanged** — `warm_ai_pipeline()` remains a direct `KhidkiPipeline` caller per strict backend-exclusion scope. Operating dual codepaths creates telemetry/fallback drift (`backend` lacks `timeout_ms` & Contract v2.0 audit envelopes) until coordinated backend migration executes per `ai/docs/PHASE10_BACKEND_INTEGRATION_REQUIREMENTS.md`.

---

## 9. Verbatim Final Verification Outputs & Git Diff Summary

1. **Full `ai/` Suite (`cd ai && python -m pytest -q`, `task-3213`, post-final-edit):**
   ```text
   ........................................................................ [ 84%]
   .....s.......                                                            [100%]
   84 passed, 1 skipped in 265.41s (0:04:25)
   ```
   *(Skipped `1`: `test_live_polly_synthesize_q1` — `RUN_AWS_TESTS` unset.)*
2. **Root Smoke & Backend Suites (`python -m pytest tests/test_ai_smoke.py backend/tests -q`, `task-3214`):**
   ```text
   ........................                                                 [100%]
   24 passed in 10.74s
   ```
3. **Isolated Package Suite (`python -m pytest tests/test_release_package.py -v`, `task-3207`):**
   ```text
   ============================= 2 passed in 27.05s ==============================
   ```
4. **Git Diff Scope (`git diff --stat -- . ":(exclude)ai/models/khidki_trained_model.json"`):**
   `19 files changed, 2336 insertions(+), 196 deletions(-)` — zero modified or untracked files outside `ai/`.

---

## 10. Remaining Blockers (Before Field or AWS Production Claims)

1. Live AWS SAM deployment, CloudWatch cold-start RSS measurement under Linux `python3.12` Lambda container, and live Polly/Transcribe/Bedrock integration tests.
2. Coordinated backend migration of `backend/src/responses.py` (`warm_ai_pipeline()` -> `AiInferenceAdapter` v2.0).
3. Updating `snippet.yaml` Layer reference to `khidki_ai_layer_phase10_step6.zip` (when infra changes are authorized).
4. Group-isolated Phase 10 benchmark rebuild, calibrated probability provenance (`ECE = 0.4817` on OOD), Latin-script unsupported-language gating, `8/8 PENDING_CLINICAL_REVIEW`, and `PENDING_NATIVE_REVIEW`.
