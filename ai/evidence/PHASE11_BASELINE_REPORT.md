# Phase 11 — Stage 0 Baseline Freeze & Repository Audit Report

- **Audit Timestamp:** 2026-12-19
- **Phase / Stage:** Phase 11 — Stage 0 (`Baseline Freeze and Repository Audit` only)
- **Stage 0 Verdict:** **`PASS`** *(All required baseline hashes match byte-for-byte, Git scope is strictly inside `ai/`, zero code/model/dataset/rule files were modified during Stage 0, and baseline weaknesses and experimental restrictions are recorded. Note: the frozen release candidate itself remains `VERIFIED WITH LIMITATIONS` pending Stage 1 diagnosis and Stage 2+ remediations.)*

---

## 1. Immutable Baseline Artifact Hashes

Verified directly against disk on 2026-12-19 using `khidki/../ai/.venv/Scripts/python.exe`:

| Artifact | Path | Bytes | Verified SHA-256 | Match vs Prompt Baseline |
|---|---|---:|---|---|
| **Frozen Neural Model (`khidki-dl-v11-contextual`)** | `ai/models/khidki_trained_model.json` | `64,254,215` | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **MATCH** |
| **Locked Core Dataset** | `ai/dataset/utterances.json` | `567,340` | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | **MATCH** |
| **Phase 10 Step 6 RC Archive** | `ai/dist/khidki_ai_layer_phase10_step6.zip` | `19,432,610` | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` | **MATCH** |
| Phase 10 Step 6 RC Manifest | `ai/dist/khidki_ai_layer_phase10_step6.manifest.json` | `12,195` | `6cc16915fb4efc34b1fb103e1e6766468949f59e12ce9b983be523846813ec6d` | Verified present |
| Intent Classifier (`khidki-nami-intent-dl-v1`) | `ai/models/nami_intent_model.json` | `2,623,038` | `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` | Preserved |
| Historical Phase 9 AI Layer | `ai/dist/khidki_ai_layer.zip` | `19,425,127` | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` | Preserved unchanged |
| Deterministic Rules Layer | `ai/dist/khidki_rules_layer.zip` | `5,520` | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` | Preserved unchanged |
| Phase 1 Contextual v2 (`tune`-only) | `ai/dataset/processed/khidki_contextual_tune_v2.json` | `44,718` | `d24b163666bb557ddb694daa6f4fd20bbb95e02126f7cd11def9e42c7e1a938b` | Preserved |
| Context Annotations (`837` rows) | `ai/dataset/annotations/context_annotations.json` | `598,566` | `53b72f293ce5f6bb071bad60432ed2489d030e05842f9f75b564189ba660c9c7` | Preserved |
| Red-Team Probes (`52` rows) | `ai/dataset/block_probes.json` | `8,619` | `8c7150bbf69612f321f101c63391b6c7465551afe4092ea2f4b194d55e600bb4` | Preserved |
| Disjoint Benchmark: Real Language | `ai/dataset/benchmarks/eval_real_lang.json` | `19,814` | `9aaf667730e7c92f222b8b506083bc5e1bb90400ea8b3b4fefc3de56d69a7e6d` | Preserved |
| Disjoint Benchmark: ASR Noisy | `ai/dataset/benchmarks/eval_asr_noisy.json` | `11,109` | `0b50c363ab02c0fc07e2bbc1af80434b3d5c23a5dc7321fc9ebffeb2347395a7` | Preserved |
| Disjoint Benchmark: OOD | `ai/dataset/benchmarks/eval_ood.json` | `9,165` | `b2856d77034541878b9758afce83b82b977334af6e53eb8de94239b5d520902f` | Preserved |
| External Aug Corpus (local workspace only) | `ai/dataset/external_tune_aug.json` | `102,877,686` | `647fdff12aa76fcca04ddfda94ce88aeefde2425bc35340009be1df49a1180a2` | Preserved |

---

## 2. Git Repository State

- **Active Branch & HEAD:** `demo` at `a0bed4d` (`[ahead 32] feat: add Nami emergency first-aid, 4 heating methods, web search fallback, sensors & khidki-dl-v10-tuned`)
- **Other Local Branches Observed:**
  - `main` at `92c2d5b`
  - `aditya` at `72b91eb`
  - `adity-pratap` at `b8dec56`
  - `aditya-phase9-ai` at `a030a8d`
- **Working Tree Status Scope:** Every modified (`20` paths) and untracked entry (`ai/dataset/{annotations,audio,benchmarks,manifests,processed,raw,splits}/`, `ai/docs/`, `ai/evaluation/multi_suite_*`, `ai/evidence/`, new `ai/khidki_ai/*.py`, `ai/knowledge/`, new `ai/tests/`, new `ai/tools/`) sits strictly under `ai/`. Zero modifications exist in `frontend/`, `backend/`, `shared/`, `khidki_rules/`, or infrastructure templates.
- **Stage 0 Mutation Check:** Zero tracked code, model, dataset, or rule files were edited during Stage 0; only this report (`ai/evidence/PHASE11_BASELINE_REPORT.md`) was added.

---

## 3. Current AI Architecture & Training Configuration

### 3.1 Safety Extraction & Intent Models (`ai/docs/MODEL_CARD.md`, `ai/evidence/training_config_v11.json`)
- **Primary Model (`khidki-dl-v11-contextual`, exp `E5_dl_v11_contextual`):** `DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8` quantized pure-Python Q8 JSON artifact (`9,116,269` stored numerical entries; zero runtime `torch`/`numpy` dependency).
  - **Sequence Trunk (`183,962` entries):** Token embedding (`seq_vocab_size=5,113`, `d_seq=32`, `max_len=36`) + positional embeddings -> 1D temporal convolution (`k=3`) + `LayerNorm` -> 2-head scaled dot-product self-attention + `LayerNorm` -> dual pooling -> `trunk_dim=48` SwiGLU projection.
  - **5 Multi-Task Heads (`combustion_source` [7], `indoor_use` [3], `ventilation_reported` [3], `occupants_at_risk` [3], `symptoms_reported` [3]):** Sparse TF-IDF linear skip (`vocab_size=73,171`) fused with `seq_trunk` projection and `hidden_dim=40` Q8 sparse SwiGLU MLP, fixed per-head temperature `0.75`.
  - **Training Setup:** Trained on CPU (`torch 2.7.1+cu118`, seed `20261218`) strictly on `split='tune'` (`349` core + `22,435` expanded/synthetic/HF items = `22,784` rows) using `SparseAdam` (`lr=0.011`) + `AdamW` (`lr=0.00385`, `weight_decay=1e-4`), `CosineAnnealingLR`, `16` epochs, `batch_size=1024`, Focal Loss (`gamma=2.0`, `label_smoothing=0.04`) + SupCon (`0.2`), `ext_budget=0.75`.
- **Intent Router (`khidki-nami-intent-dl-v1`):** `3,365`-vocab TF-IDF + `32`-dim SwiGLU + `LayerNorm` classifier over `12` conversational/dashboard intents.

### 3.2 End-to-End Inference & Integration Path (`ai/docs/AI_INTEGRATION_CONTRACT.md`, `ai/evidence/PHASE10_STEP6_RELEASE_READINESS_REPORT.md`)
- **Lane A (Conversational Intelligence):** `conversation_manager.py` handles bilingual detection, Nami identity/greeting, clarification prompts, and RAG/web fallback without emitting safety triage.
- **Lane B (Safety-Critical Decision Pipeline):** `lexicon_backend.py` (with Phase 10 Step 2/5 Unicode NFC, Devanagari split normalization, clause-level outdoor/indoor resolution, and entity negation) + `HybridTuneRAG` + `STaR` + neural artifact -> asymmetric postprocessing -> `evidence_spans.py` (verbatim substrings on original transcript) -> deterministic `khidki_rules.evaluate` + output guard.
- **Deployment / Contract Entrypoints:**
  - `ai/deploy/parser_handler.py` invokes `AiInferenceAdapter` v2.0 (`CONTRACT_VERSION="2.0"`) and converts to `ParsedResponse v1.0` via `to_legacy_parsed_v1()`. Packaged in `ai/dist/khidki_ai_layer_phase10_step6.zip` (`18.53 MB` ZIP / `64.78 MB` unzipped, `55` entries).
  - `backend/src/responses.py` (`warm_ai_pipeline()`) still invokes `KhidkiPipeline` directly and remains outside `ai/` modification scope.

---

## 4. Dataset Composition & Provenance Summary (`ai/docs/DATASET_CARD.md`, `ai/dataset/manifests/`)

- **Core `ai/dataset/utterances.json` (`806` rows):**
  - Splits: `349` `tune` (`278 templated`, `40 handcrafted`, `31 curated`) vs `457` locked `test` (`396 templated`, `61 handcrafted`, `0 curated`).
  - Classes: `UNKNOWN=218`, `URGENT_FOLLOWUP=209`, `RISK_REPORTED=198`, `NO_HAZARD_REPORTED=178`, `UNREACHABLE=3`.
  - Leakage metadata (`splits_manifest.json`): `0` exact/normalized text overlap between `tune` and `test`, **but `101` shared template families** between `core_tune` and `locked_test` (`263/457 = 57.5%` test items in shared families per `PHASE9_FINAL_REPORT.md`).
- **Contextual v2 (`ai/dataset/processed/khidki_contextual_tune_v2.json`):** `31` `tune`-only rows covering `rod heater`, `electric blower`, `charcoal`, and `wood`; `0` shared template families with `test`.
- **Disjoint Benchmarks (`ai/dataset/benchmarks/`, `51` rows total):** `eval_real_lang` (`24`), `eval_asr_noisy` (`15`), `eval_ood` (`12`) — `0` shared text or template families with `tune`.
- **External / Augmented Corpus (`external_tune_aug.json`, `173,406` rows + `15` raw dumps in `ai/dataset/external_raw/`):** Local workspace only; provenance manifest (`raw_sources.json`, `17` entries) lacks pinned HuggingFace revision commit SHAs and leaves licenses marked `(verify_upstream)`. Consists of upsampled `tune` copies, counterfactuals, `tune_asr_paraphrase` variants, and `DOMAIN_SKIP`-filtered HF text labeled conservatively as `UNKNOWN`.
- **Audio Folder (`ai/dataset/audio/`):** Empty `.gitkeep` placeholder (zero real household WAV/MP3 recordings).

---

## 5. Existing Evaluation Results (Frozen Phase 9 vs. Current Phase 10 Step 5/6)

To avoid conflating historical frozen JSON artifacts with current post-Step-5 code behavior, both are recorded distinctly:

### 5.1 Frozen Phase 9 Benchmark Snapshot (`ai/evaluation/results.json`, `multi_suite_results.json`, `multi_suite_report.md`)
*(Recorded prior to Phase 10 Steps 2 & 5 deterministic/normalization/lexicon remediations; preserved immutable on disk.)*

| Suite | Items | Status Agreement | Field Acc | `false_safe` | `under_triage` | `over_triage` | `ECE` | `Brier` | Probes Blocked |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `tune` (`results.json`) | `349` | `341/349` (`97.7%`) | `1720/1745` (`98.6%`) | `0/265` | `0` | — | — | — | `52/52` |
| `in_domain_test` (`multi_suite`) | `457` | `428/457` (`93.7%`) | `2147/2285` (`94.0%`) | `0/363` | `0` | `29` | `0.1192` | `0.0840` | `52/52` |
| `eval_real_lang` (`multi_suite`) | `24` | `14/24` (`58.3%`) | `77/120` (`64.2%`) | `0/13` | `1` (`RL16`) | `9` | `0.1983` | `0.2410` | `52/52` |
| `eval_asr_noisy` (`multi_suite`) | `15` | `11/15` (`73.3%`) | `54/75` (`72.0%`) | `0/12` | `1` (`ASR08`) | `3` | `0.4013` | `0.3087` | `52/52` |
| `eval_ood` (`multi_suite`) | `12` | `4/12` (`33.3%`) | `43/60` (`71.7%`) | `0/5` | `1` (`OOD04`) | `7` | `0.4817` | `0.3546` | `52/52` |

### 5.2 Current Phase 10 Step 5/6 Read-Only Evaluation (`PHASE10_STEP6_RELEASE_READINESS_REPORT.md`)
*(Includes Phase 10 Step 2 & Step 5 extraction/lexicon/context remediations with frozen `khidki-dl-v11-contextual` weights unchanged.)*

| Suite | `n` | Status Agreement | `false_safe` (`n_not_safe`) | `under_triage` (`n`) | `over_triage` (`n`) | `hazard_to_unknown` (`n_active`) |
|---|---:|---|---|---|---|---|
| `tune` | `349` | `341/349` (`97.71%`) | `0/265` | `0/349` | `8/349` | `0/172` (`0.0%`) |
| `in_domain_test` *(read-only)* | `457` | `428/457` (`93.65%`) | `0/363` | `0/457` | `29/457` | `0/235` (`0.0%`) |
| `eval_real_lang` | `24` | `15/24` (`62.50%`) | `0/13` | `0/24` | `9/24` | `0/9` (`0.0%`) |
| `eval_asr_noisy` | `15` | `12/15` (`80.00%`) | `0/12` | `0/15` | `3/15` | `0/7` (`0.0%`) |
| `eval_ood` | `12` | `5/12` (`41.67%`) | `0/5` | `0/12` | `7/12` | `0/5` (`0.0%`) |

### 5.3 Synthetic Voice Baseline (`PHASE9_FINAL_REPORT.md`)
- `20` synthetic `edge-tts` + PyAV/NumPy DSP clips decoded via local `faster-whisper-small`: clean text `16/20` vs ASR `11/20` (`mean_wer=0.3363`, `mean_cer=0.1204`, `5` ASR-induced triage shifts, `0` false-safe on those 20 synthetic clips).

---

## 6. Known Baseline Limitations (Phase 11 Investigation Targets)

1. **Template-Family Leakage:** `101` shared template families across `core_tune` and `locked_test` (`263/457 = 57.5%`) inflate `in_domain_test` (`93.65%`) compared to unfamiliar benchmarks (`62.50%` `eval_real_lang`, `41.67%` `eval_ood`).
2. **Small & Over-Triaged Disjoint Benchmarks:** Combined disjoint benchmark size is `51` items (`24 + 15 + 12`), with `19` over-triage cases (`9` real-lang, `3` ASR-noisy, `7` OOD) still misclassified on Phase 10 Step 6.
3. **High Calibration Error & Conflated Confidence Origin:** OOD `ECE = 0.4817` (historical frozen snapshot), with rule slot-fill heuristics (`0.72` / `0.90`) emitted alongside/instead of separated neural confidence, rule match strength, and uncertainty status.
4. **Unsupported-Language Conversational & OOD Handling:** Latin-script / unsupported-language intent behavior and OOD abstention require root-cause attribution across pipeline components.
5. **External Provenance & Duplication:** `external_tune_aug.json` (`173,406` rows) and `external_raw/` lack pinned HF commit hashes/verified licenses and contain upsampled/synthetic repetition.
6. **Governance & Pending Human Reviews:** `8/8` `ai/knowledge/emergency_first_aid_registry.json` entries remain `PENDING_CLINICAL_REVIEW`; dialect templates remain `PENDING_NATIVE_REVIEW`; zero real household audio exists (`ai/dataset/audio/`).
7. **Unavailable Offline Foundation Comparisons:** `E3`/`E4` (`IndicBERT`, `MuRIL`, `XLM-R`) cannot run locally (`transformers`/`sentencepiece` absent offline).
8. **Dual Runtime Path Outside `ai/` Scope:** `backend/src/responses.py` (`warm_ai_pipeline()`) still calls `KhidkiPipeline` directly rather than `AiInferenceAdapter` v2.0.

---

## 7. Existing Test Suite Coverage

Verified test collection counts (`pytest --collect-only -q`, 2026-12-19):

| Suite Scope | Collected Count | Files | Last Verified Post-Step-6 Execution (`PHASE10_STEP6_RELEASE_READINESS_REPORT.md`) |
|---|---:|---|---|
| **AI Tests (`ai/tests/`)** | **`85` tests** | `test_blocker_guard.py` (3), `test_conversation_manager.py` (4), `test_dataset_v2.py` (4), `test_eval_metrics.py` (verified in suite), `test_handlers.py`, `test_inference_adapter.py` (4), `test_knowledge_rag.py` (3), `test_metamorphic.py` (1), `test_parser.py` (3), `test_pipeline_rag_star.py` (5), `test_postprocess.py` (4), `test_redteam.py` (1), `test_release_package.py` (2), `test_rules_extended.py` (6), `test_safety_regressions.py` (9), `test_schema.py` (7), `test_tenant_personalization.py` (4), `test_trainer.py` (3), `test_voice_aws.py` (1), `test_voice_mock.py` (4), `test_voice_robustness.py` (3), plus `test_eval_metrics.py` cases | `84 passed, 1 skipped` (`265.41s`; skipped `test_live_polly_synthesize_q1` because `RUN_AWS_TESTS` is unset) |
| **Root Smoke Test (`tests/test_ai_smoke.py`)** | **`1` test** | `test_risk_engine_and_pipeline_integration` | Combined with `backend/tests`: `24 passed` (`10.74s`) |
| **Backend Tests (`backend/tests/`)** | **`23` tests** | `test_auth_and_router.py` (2), `test_checkins.py` (2), `test_dashboard_weather_rules.py` (1), `test_escalations.py` (1), `test_households.py` (2), `test_presence_nami_telephony.py` (12), `test_responses.py` (3) | Combined with `tests/test_ai_smoke.py`: `24 passed` (`10.74s`) |

*(Note: Stage 0 did not modify source files; full test re-execution was not re-triggered during this read-only freeze audit.)*

---

## 8. Phase 11 Experimental Restrictions & Gate

- **Do NOT modify** `ai/models/khidki_trained_model.json`, `ai/dataset/utterances.json`, Phase 9 frozen reports (`results.json`, `multi_suite_results.json`, `multi_suite_report.md`), Phase 10 Step 6 RC (`khidki_ai_layer_phase10_step6.zip` & `.manifest.json`), deterministic `khidki_rules/`, `frontend/`, `backend/`, `shared/`, AWS infra, or Git branches/history.
- **Any Phase 11 experimental model** must be written as a separate new artifact (e.g., `khidki-dl-v12-experimental`) — never overwriting `khidki-dl-v11-contextual`.
- **Stage 0 Gate:** **Wait for review before proceeding to Stage 1 (`Root-Cause Analysis of Model Weaknesses`). Do not modify model weights, training data, deterministic rules, or source code until Stage 0 and Stage 1 have been completed and their evidence reviewed.**
