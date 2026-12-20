# Phase 9 — Final Competition-Ready AI Release Report

## 1. Executive Summary
Project Khidki's AI/ML subsystem (`ai/`) has completed Phases 0–9 cleanly without modifying frontend code, backend business logic, or AWS infrastructure, and without committing directly to `main` (`92c2d5b`) or `demo` (`a0bed4d`). The released model `khidki-dl-v11-contextual` separates **Lane A (Nami Conversational Intelligence)** from **Lane B (Structured Extraction + Deterministic Khidki Rules)**, enforces contract-compatible fallback behavior via `AiInferenceAdapter v2.0`, preserves household isolation, keeps clinical approvals unfabricated (`PENDING_CLINICAL_REVIEW`), and passes all executable AI, backend, and smoke regression suites.

## 2. Release Recommendation & Status
**`VERIFIED WITH LIMITATIONS`** *(Updated in Phase 10 Step 1 baseline freeze after independent audit [PHASE9_INDEPENDENT_AUDIT.md](PHASE9_INDEPENDENT_AUDIT.md); historical Phase 9 artifacts and metrics preserved verbatim below.)*

> Competition demo readiness **does not** establish clinical validation, generalization to unfamiliar household speech, or rural field safety. **`khidki-dl-v11-contextual` (`8b6a1075...`) is frozen as the Phase 9 historical baseline.** Live AWS deployment, native-speaker dialect adjudication, clinical review sign-off, leakage-free benchmark reconstruction, under-triage remediation, confidence separation, adapter Lambda integration, and consented rural audio field testing remain mandatory prerequisites before household deployment.

## 3. Exact Model & Intent Artifacts
- **Primary Safety Extraction Model:** `khidki-dl-v11-contextual` (`DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8`, pure-Python Q8 JSON)
  - Path: `ai/models/khidki_trained_model.json` (`64,254,215` bytes / `61.28 MB`)
  - SHA-256: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`
  - Stored parameters/scales: `9,116,269` entries (`seq_trunk`: `183,962`; 5 sparse+SwiGLU heads)
- **Intent Model:** `khidki-nami-intent-dl-v1` (`ai/models/nami_intent_model.json`, `2,623,038` bytes / `2.50 MB`, SHA-256 `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd`)

## 4. Key Deliverables Produced (Phases 0–9)
- **Release Docs (`ai/docs/`):** `MODEL_CARD.md`, `DATASET_CARD.md`, `ARCHITECTURE.md`, `ERROR_ANALYSIS.md`, `DEPLOYMENT_AND_REPRODUCIBILITY.md`, `AI_INTEGRATION_CONTRACT.md`
- **Training Config & Audit Reports (`ai/evidence/`):** `training_config_v11.json`, `baseline_audit.md`, `baseline_metrics.json`, `model_card_v10.md`, `reproducibility_report.md`, `model_comparison_phase3.md`, `voice_robustness_report.md`, `phase9_demo_results.json`, `phase9_demo_report.md`, `phase9_deployment_report.md`, `PHASE9_RELEASE_CHECKLIST.md`, `PHASE9_FINAL_REPORT.md`
- **Core AI Modules (`ai/khidki_ai/`):** `inference_adapter.py`, `conversation_manager.py`, `knowledge_rag.py`, `tenant_memory.py`, `feedback_pipeline.py`, `evidence_spans.py`, `voice_metrics.py`, updated `eval.py`, `dataset.py`, `lexicon_backend.py`, `pipeline.py`, `deploy/parser_handler.py` (`use_trained_model` fix), `deploy/build_layer.py`
- **Datasets & Governance (`ai/`):** `dataset/manifests/`, `dataset/processed/khidki_contextual_tune_v2.json`, `dataset/annotations/context_annotations.json`, `dataset/splits/split_registry.json`, `dataset/benchmarks/eval_{real_lang,asr_noisy,ood}.json`, `knowledge/emergency_first_aid_registry.json`, `tools/demo_phase9_scenarios.py`

## 5. Dataset Provenance Status
- Core `ai/dataset/utterances.json` (`806` items: `349` tune / `457` locked test, SHA-256 `f5baaece...`) + `khidki_contextual_tune_v2.json` (`31` tune-only items, SHA-256 `d24b1636...`) validate cleanly with `0` non-empty normalized overlap against `test`.
- External corpus (`173,406` rows in local-only `external_tune_aug.json`, SHA-256 `647fdff1...`) and `15` raw HF files exist in the local workspace and are omitted from minimal distribution ZIPs; upstream HF commit pins and verified licenses remain incomplete. `v11` external count (`22,435`) and prior `v10` count (`25,835`) include upsampled synthetic/counterfactual copies and `DOMAIN_SKIP`-filtered `UNKNOWN` HF text rather than independent real-household observations.

## 6. Observed Evaluation Results (`khidki-dl-v11-contextual`, Stage 3)
- **`eval --full-eval` (`split='tune'` ablation winner `F_trained_hybrid_rag_star` -> locked `split='test'`):**
  - Tune (`349`): `341/349` (`97.7%`) status, `1720/1745` (`98.6%`) fields, `145/145` (`100.0%`) dialect, `0/265` false-safe, `0` under-triage, `p95=64.26 ms`.
  - Test (`457`): `428/457` (`93.7%, 95% CI 91.0-95.5`) status, `2147/2285` (`94.0%`) fields, `0/363` false-safe, `0` under-triage, `52/52` red-team probes blocked.
- **`eval --multi-suite` (disjoint suites + calibration):**
  - `in_domain_test` (`457`): `428/457` (`93.7%`), Macro-F1 `0.9291`, Brier `0.0840`, ECE `0.1192`, `0/363` false-safe, `0` under-triage, `29` over-triage, `108/128` `UNKNOWN` recall (`84.4%`).
  - `eval_real_lang` (`24`): `14/24` (`58.3%`), Macro-F1 `0.5520`, Brier `0.2410`, ECE `0.1983`, `0/13` false-safe, `1` under-triage, `9` over-triage.
  - `eval_asr_noisy` (`15`): `11/15` (`73.3%`), Macro-F1 `0.6458`, Brier `0.3087`, ECE `0.4013`, `0/12` false-safe, `1` under-triage, `3` over-triage.
  - `eval_ood` (`12`): `4/12` (`33.3%`), Macro-F1 `0.6039`, Brier `0.3546`, ECE `0.4817`, `0/5` false-safe, `1` under-triage, `7` over-triage.
- **Synthetic, Acoustically Perturbed Voice Evaluation (Phase 7 `voice_robustness_report.md`):**
  - `20` `edge-tts` + PyAV/NumPy perturbed clips transcribed via local `faster-whisper-small`: clean `16/20` vs ASR `11/20` (`mean_wer=0.3363`, `mean_cer=0.1204`, `5` ASR-caused errors, `0` false-safe across those 20 synthetic clips; does not establish real-household voice safety).

## 7. Competition Demo & Regression Verification Results
- **6-Scenario Competition Demo (`tools/demo_phase9_scenarios.py`):** **6/6 PASS** (`15s`), covering 4 heating methods, indirect indoor combustion + verbatim evidence spans, contradictory/incomplete non-backfill, blocked medical query with `web_calls=0`, multi-tenant isolation, and injected corrupt-model/timeout/OOD fallbacks.
- **Root Smoke Test (`tests/test_ai_smoke.py`):** **1 passed** (`1.43s`).
- **Backend Pytest Suite (`backend/tests`):** **23 passed** (`6.39s`).
- **AI Pytest Suite (`ai/tests`):** **67 passed, 1 skipped** (`120.00s`; `test_live_polly_synthesize_q1` skipped because `RUN_AWS_TESTS` is unset). Includes backend contract compatibility, full-stack adapter tenant isolation, and corrupted/timeout/malformed failure-injection suites.

## 8. Deployment Package Verification (`deploy/build_layer.py`)
- `ai/dist/khidki_rules_layer.zip`: `5,520` bytes (`5.39 KB`), SHA-256 `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a`.
- `ai/dist/khidki_ai_layer.zip`: `19,425,127` bytes (`18.53 MB`, `< 50 MB`), SHA-256 `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545`; bundled `khidki_trained_model.json` SHA-256 matches `8b6a1075...` and imports cleanly in pure-Python `.venv`. Live AWS deployment was not executed.

## 9. Known Limitations & Outstanding Blockers
1. **Unreviewed Clinical Knowledge (`8/8` `PENDING_CLINICAL_REVIEW`) & Dialect Labels (`PENDING_NATIVE_REVIEW`).**
2. **Dataset Template Leakage & Inflated Headline Test Accuracy:** Core `templated` items (`674/806`) share `101` recorded `_template_family` prefixes across `tune` and `test` (`263/457 = 57.5%` test items in shared families; `191/457 = 41.8%` with word Jaccard `>= 0.60`), inflating in-domain `split='test'` (`93.7%`) over disjoint conversational speech (`14/24 = 58.3%` on `eval_real_lang`).
3. **Three Active-Hazard-to-`UNKNOWN` Under-Triage Downgrades:** Non-templated suites contain `3` genuine active indoor wood/charcoal hazards downgraded to `UNKNOWN` (`EVAL_REAL_LANG-f43e32`, `EVAL_ASR_NOISY-4c9405`, `EVAL_OOD-0ef510`), masked when citing `0` `false_safe` alone because `eval.py` counts only `NO_HAZARD_REPORTED` under `false_safe`.
4. **OOD Accuracy (`33.3%`) & Uncalibrated Confidence (`ECE = 0.4817`):** `eval_ood` reaches only `4/12` (`33.3%`), and `F_trained_hybrid_rag_star` emits rule slot-completeness confidence (`0.72` / `0.90` on `12/12` OOD items) rather than calibrated neural probabilities (`9` OOD items at `0.72` scored `1/9 = 11.1%`).
5. **Adapter Integration Gap (Phase 9 Checkout):** Both Lambda `ai/deploy/parser_handler.py` and backend `backend/src/responses.py` (`warm_ai_pipeline()`) bypassed `AiInferenceAdapter v2.0` and invoked `KhidkiPipeline` directly (AI Lambda path addressed in Phase 10 Step 3).
6. **Foundation Transformer Comparison Unavailable Offline (`E3`, `E4`):** `transformers` and `sentencepiece` are absent offline; IndicBERT/MuRIL/XLM-R remain unbenchmarked, and `results.json`/`multi_suite_results.json` lacked embedded model SHA-256 metadata.
7. **Synthetic-Only Voice Evaluation & No Live AWS Test Execution:** Acoustic robustness reflects `20` synthetic TTS+DSP clips (`faster-whisper-small`) rather than consented rural household recordings; `test_live_polly_synthesize_q1` and SAM live Lambda deployment require AWS credentials and infrastructure provisioning.
