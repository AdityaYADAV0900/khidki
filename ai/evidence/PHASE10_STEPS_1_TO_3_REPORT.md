# Phase 10 (Steps 1–3) Execution Report — Baseline Freeze, Safety Downgrade Fixes & Adapter Integration

- **Scope:** Phase 10 Steps 1–3 **only** (no model retraining, no RL, no optimization against legacy 457-item `locked_test`, no edits outside `ai/`). Phase 10 benchmark reconstruction, confidence decomposition, and backend `warm_ai_pipeline()` migration remain subsequent work.
- **Timestamp:** 2026-12-18
- **Phase 10 Steps 1–3 Status:** **`PASS_WITH_LIMITATIONS`**

---

## 1. Baseline Artifact & Dataset Freeze Verification

| Artifact | Before Phase 10 SHA-256 | After Phase 10 Steps 1–3 SHA-256 | Match |
|---|---|---|---|
| `ai/models/khidki_trained_model.json` (`khidki-dl-v11-contextual`, `64,254,215` B) | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **Byte-identical** |
| `ai/dataset/utterances.json` (`806` items: `349` tune, `457` locked test) | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | **Byte-identical** |

- Locked Phase 9 result reports (`ai/evaluation/results.json`, `ai/evaluation/multi_suite_results.json`) and Phase 9 ZIP packages (`ai/dist/khidki_*.zip`) were left untouched as historical baseline evidence.
- `ai/evidence/PHASE9_FINAL_REPORT.md` release classification updated to **`VERIFIED WITH LIMITATIONS`**, preserving historical metrics and explicitly listing all audited blockers.

---

## 2. Files Modified & Created (Strictly Within `ai/`)

### Modified in Phase 10 Steps 1–3
- `ai/evidence/PHASE9_FINAL_REPORT.md` — synchronized release classification to `VERIFIED WITH LIMITATIONS` and documented audit findings.
- `ai/khidki_ai/trainer.py` — recorded `loaded_path` and real byte `artifact_sha256` on `TrainedExtractorModel.load()` without modifying weights.
- `ai/tools/metrics.py` — added `hazard_to_unknown_metrics()` (`Hazard-to-UNKNOWN` numerator, denominator, rate, explicit `available` flag for zero denominators) separate from `false_safe` and `under_triage`.
- `ai/khidki_ai/eval.py` — added evaluation provenance (`model_version`, `model_sha256`, `evaluation_suite`, `dataset_version`, `evaluation_timestamp`, `evaluation_split`) and `hazard_to_unknown` reporting to newly generated JSON/Markdown reports.
- `ai/khidki_ai/lexicon_backend.py` — fixed the 3 P0 under-triage root causes (`_normalize_devanagari_asr` bounded ASR split restoration, `_extract_contrastive_active_combustion` for `par`/`lekin`/`magar` denial overrides, `_INDOOR_GENITIVE_RE` for indoor room-genitive phrases, and Hinglish `"andar nahi"` in `outdoor_negates_indoor`).
- `ai/khidki_ai/evidence_spans.py` — added verbatim raw-transcript matching for room genitive indoor slices and space-split Devanagari tokens (`"कोई ला"`, `"बं द"`).
- `ai/khidki_ai/inference_adapter.py` — added backward-compatible `turns`, `backend`, and `conf_threshold` parameters to `AiInferenceAdapter` so Lambda handlers route single-turn & multi-turn events identically.
- `ai/deploy/parser_handler.py` — routed `lambda_handler` execution through warm `_get_adapter()` (`AiInferenceAdapter v2.0`), added `invoke_adapter_v2()` and `to_legacy_parsed_v1()`, fixed stale docstring, and preserved explicit error fallbacks & strict `ParsedResponse v1.0` default output.
- `ai/tests/test_eval_metrics.py` — added 2 unit tests covering `hazard_to_unknown_metrics` and provenance metadata (`loaded` vs `unavailable` hash).
- `ai/tests/test_handlers.py` — added 3 end-to-end tests invoking `parser_handler.lambda_handler` -> `AiInferenceAdapter v2.0` (metadata propagation, tenant isolation, timeout/corrupted-artifact/malformed-response injections).

### Created in Phase 10 Steps 1–3
- `ai/evidence/PHASE10_UNDER_TRIAGE_ROOT_CAUSE.md` — component-level diagnosis of `RL16`, `ASR08`, `OOD04`.
- `ai/tests/test_safety_regressions.py` — 6 regression tests covering the 3 P0 downgrades, Devanagari space-splits, benign non-triggers (`"कोई ला दे पानी"`), indoor/outdoor genitives, contradictions without blind urgency escalation, genuine `UNKNOWN`, electric heaters, evidence spans, and `utterances.json` SHA-256 immutability.
- `ai/docs/PHASE10_BACKEND_INTEGRATION_REQUIREMENTS.md` — migration contract for moving `backend/src/responses.py` (`warm_ai_pipeline()`) to `AiInferenceAdapter v2.0`.
- `ai/evidence/PHASE10_STEPS_1_TO_3_REPORT.md` — this verification report.

---

## 3. Root Causes & Before/After Behavior for P0 Under-Triage Cases

1. **`EVAL_REAL_LANG-f43e32` (`RL16`, `indirect_wood_indoors`):**
   - **Root Cause:** `"kamre ke chhote tasle mein"` missed contiguous `indoor_cues` (`"kamre mein"`), while `khidki-dl-v11-contextual` emitted `indoor_use=True` at `0.5612 < 0.65` gate.
   - **Before -> After:** `UNKNOWN` (`TP-008`, no indoor span) -> **`RISK_REPORTED`** (`TP-002`), verbatim evidence spans `lakdi` (`wood_fire`) + `kamre ke chhote tasle mein` (`indoor_use=True`).
2. **`EVAL_ASR_NOISY-4c9405` (`ASR08`, `asr_space_split_koyla`, `asr_conf=0.61`):**
   - **Root Cause:** Devanagari ASR space-splitting (`"कोई ला"` for `"कोयला"`, `"बं द"` for `"बंद"`) prevented lexicon/matcher recognition and cleared `indoor_use` because `src == "unknown"`.
   - **Before -> After:** `UNKNOWN` (`TP-008`, `evidence_spans=[]`) -> **`RISK_REPORTED`** (`TP-002`), verbatim spans `कोई ला` (`charcoal`), `कमरे मे` (`indoor_use=True`), `बं द` (`ventilation_reported="closed"`).
3. **`EVAL_OOD-0ef510` (`OOD04`, `ood_contradiction_indirect`):**
   - **Root Cause:** `none_cues` (`"kuch nahi jalaya"`) fired before `wood_fire` (`"sulagti lakdi"`), `"par"` contrast was absent from `contradiction_cues`, and `src="none"` forced `indoor_use=False`, blocking ML assist.
   - **Before -> After:** `UNKNOWN` (`TP-008`, wrongly claimed `combustion_source="none"`, `indoor_use=False`, `flags=[]`) -> **`URGENT_FOLLOWUP`** (`TP-003`), `combustion_source="wood_fire"`, `indoor_use=True`, `occupants_at_risk=True`, `flags=["contradiction"]`, verbatim spans in raw transcript.

---

## 4. Read-Only Multi-Suite & New `Hazard-to-UNKNOWN` Metric Comparison

Re-evaluated in read-only mode after all Step 2 edits without overwriting Phase 9 locked reports or altering `khidki-dl-v11-contextual`:

| Suite | Phase 9 Status (`ut`, `fs`) | Phase 10 Steps 1–3 Status | `False-Safe` | `Under-Triage` | `Hazard-to-UNKNOWN` (After) |
|---|---|---|---:|---:|---:|
| `tune` (`349`) | `341/349` (`ut=0`, `fs=0/265`) | **`341/349`** | `0/265` | `0` | **`0/172` (`0.0%`)** |
| `in_domain_test` (`457`, read-only check) | `428/457` (`ut=0`, `fs=0/363`) | **`428/457`** | `0/363` | `0` | **`0/235` (`0.0%`)** |
| `eval_real_lang` (`24`) | `14/24` (`ut=1`, `fs=0/13`) | **`15/24`** | `0/13` | **`0`** | **`0/9` (`0.0%`)** *(was `1/9 = 11.1%`)* |
| `eval_asr_noisy` (`15`) | `11/15` (`ut=1`, `fs=0/12`) | **`12/15`** | `0/12` | **`0`** | **`0/7` (`0.0%`)** *(was `1/7 = 14.3%`)* |
| `eval_ood` (`12`) | `4/12` (`ut=1`, `fs=0/5`) | **`5/12`** | `0/5` | **`0`** | **`0/5` (`0.0%`)** *(was `1/5 = 20.0%`)* |

- `false_safe` and `under_triage` remain separate metrics from `hazard_to_unknown_rate`. Zero regressions occurred on `tune` or locked `in_domain_test`.

---

## 5. Lambda Handler Invocation Flow & Contract Compatibility

```text
API Gateway / Lambda Event (`parser_handler.lambda_handler`)
  └─> _get_adapter() [@lru_cache warm AiInferenceAdapter v2.0 singleton]
        └─> adapter.infer(tenant_id, transcript, turns, request_id, asr_confidence, ...)
              ├─> Default external path: to_legacy_parsed_v1(envelope) -> strict ParsedResponse v1.0
              │     (`additionalProperties: false`; forbidden triage/advice keys stripped)
              └─> Contract v2 path (`event['contract_version'] == '2.0'`): full Contract v2.0 envelope
                    (telemetry logged cleanly; get_last_envelope() preserves v2 provenance internally)
```

- Verified end-to-end against `validate_parsed()`, deterministic `khidki_rules.evaluate()`, cross-tenant isolation (`HH-LAM-A` vs `HH-LAM-B` + `PermissionError` denial), timeout fallback (`timeout_fallback`), malformed status-key rejection (`malformed_response_fallback`), and corrupted model fallback (`corrupted_model_fallback` preserving `URGENT_FOLLOWUP` via rules-only degradation).

---

## 6. Post-Edit Verification Suite Results

| Test Suite | Command | Outcome | Notes |
|---|---|---|---|
| **Full AI Pytest Suite** | `python -m pytest -q` (in `ai/`) | **`78 passed, 1 skipped`** (`192.61s`) | `test_live_polly_synthesize_q1` skipped (`RUN_AWS_TESTS` unset) |
| **Root Smoke & Backend Suites** | `python -m pytest tests/test_ai_smoke.py backend/tests -q` (in `khidki/`) | **`24 passed`** (`9.23s`) | `1` root AI smoke + `23` backend compatibility tests |
| **Phase 10 Regression & Handler Suites** | Included in `78 passed` (`test_safety_regressions.py`, `test_handlers.py`, `test_eval_metrics.py`, `test_inference_adapter.py`) | **All passed** | Ran cleanly after final edit |

---

## 7. Remaining Blockers & Next Phase Scope

1. **P0 Backend Migration Pending Approval:** `backend/src/responses.py` (`warm_ai_pipeline()`) still calls `KhidkiPipeline` directly (implementation spec documented in `ai/docs/PHASE10_BACKEND_INTEGRATION_REQUIREMENTS.md`).
2. **P1 Dataset & Confidence Work Out of Scope Here:** Phase 10 clean group-based split reconstruction (replacing the 101 shared families / 41.8% high-Jaccard overlap) and probability provenance separation (`model_confidence` vs `rule_match_strength` / `calibrated_risk_confidence`, `OOD ECE=0.4817`) remain upcoming Phase 10 steps.
3. **P2 Conversational Language Gating:** Latin-script unsupported language abstention (`conversation_manager.py`) remains open.
4. **External Sign-Offs & Lambda Layer Rebuild:** Clinical review (`8/8 PENDING_CLINICAL_REVIEW`), native dialect review (`PENDING_NATIVE_REVIEW`), live AWS Lambda deployment (including updated `ai/deploy/parser_handler.py` packaging when ready), and offline transformer comparisons (`E3`/`E4`) remain unexecuted.

---

## 8. Git Status Summary

- Branch: `demo` (`a0bed4d`), `main` untouched (`92c2d5b`), zero commits or pushes executed.
- `git status --short` confirms every modified and new artifact sits strictly inside `ai/`.
