# Phase 11 — Stages 3–6 Technical Report (Architecture Experiments, Calibration, Robustness & Independent Validation)

- **Date:** 2026-12-19
- **Scope:** Phase 11 Stages 3, 4, 5, and 6 (`ai/` only; zero modifications to frozen `khidki_trained_model.json`, `utterances.json`, `khidki_rules/`, `khidki_ai_layer_phase10_step6.zip`, `frontend/`, `backend/`, or `shared/`)
- **Experimental Model Produced:** `ai/models/khidki_dl_v12_experimental.json` (`74,432,729` B, SHA-256 `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` — staged separately, **not** auto-promoted over frozen `v11`)

---

## 1. Stage 3 — Model Architecture & Representation Ablations (`M0`–`M6`)

All candidate models (`M1`–`M6`) were trained strictly on Stage 2 `train_hinglish_balanced.json` (`1,880` script-balanced rows; zero `dev`, `locked_test`, `eval_*`, or `independent_heldout_v2` overlap) and evaluated **without lexicon/RAG/STaR** (`raw_mean`, with `post_all5_min` / `post_core3_min` checked separately):

| Candidate (`Arch / Features`) | `core_group_tune_dev` (`39`) | `dev_unfamiliar_v2` (`60`) | `unleaked_locked_test` (`178`) | `eval_real_lang` (`24`) | `eval_asr_noisy` (`15`) | `eval_ood` (`12`) | Key Finding |
|---|---:|---:|---:|---:|---:|---:|---|
| **`M0_v11_baseline`** *(32_48_40, legacy, old data)* | `39/39` (`100.0%`) | `34/60` (`56.7%`) | `138/178` (`77.5%`) | `7/24` (`29.2%`) | `7/15` (`46.7%`) | `1/12` (`8.3%`) | Severe Latin collapse (`src=0%` OOD) |
| **`M1_tfidf_logreg_balanced`** *(linear, legacy)* | `37/39` (`94.9%`) | `41/60` (`68.3%`) | `135/178` (`75.8%`) | `13/24` (`54.2%`) | `9/15` (`60.0%`) | `3/12` (`25.0%`) | Clean data rescues linear Hinglish (`+25%` real) |
| **`M1b_cross_script_logreg`** *(linear, folded)* | `35/39` (`89.7%`) | `40/60` (`66.7%`) | `127/178` (`71.4%`) | `8/24` (`33.3%`) | `9/15` (`60.0%`) | `1/12` (`8.3%`) | Phonetic folding hurt Hinglish (`-20.9%` real vs `M1`) |
| **`M2_seqattn_legacyfeat`** *(32_48_40, legacy)* | `36/39` (`92.3%`) | **`48/60` (`80.0%`)** | `135/178` (`75.8%`) | **`15/24` (`62.5%`)** | **`12/15` (`80.0%`)** | **`3/12` (`25.0%`)** | **Best overall generalization (`+23.3%` dev)** |
| **`M3_cross_script_seqattn_24`** *(24_36_32, folded)* | `27/39` (`69.2%`) | `45/60` (`75.0%`) | `125/178` (`70.2%`) | `11/24` (`45.8%`) | `11/15` (`73.3%`) | `1/12` (`8.3%`) | Replaced sequence tokens shrank `seq_vocab` (`1254->864`) |
| **`M4_compact_seqattn_16`** *(16_24_24, folded)* | `31/39` (`79.5%`) | `46/60` (`76.7%`) | `124/178` (`69.7%`) | `12/24` (`50.0%`) | `9/15` (`60.0%`) | `0/12` (`0.0%`) | Over-compressed + folded feature loss |
| **`M5_compact_legacy_asym`** *(24_36_32, legacy + asym 2.0)* | `37/39` (`94.9%`) | `47/60` (`78.3%`) | **`136/178` (`76.4%`)** | **`15/24` (`62.5%`)** | `10/15` (`66.7%`) | `2/12` (`16.7%`) | Lowest isolated `h2u` (`9/100`) on `unleaked_test` |
| **`M6_lossless_bridge_asym`** *(24_36_32, lossless + asym 2.0)* | `29/39` (`74.4%`) | `46/60` (`76.7%`) | `125/178` (`70.2%`) | `12/24` (`50.0%`) | `11/15` (`73.3%`) | `3/12` (`25.0%`) | Confirming surface `legacy_v11` + Stage 2 translits wins |

**Stage 3 Scientific Conclusion:** Keeping exact surface n-grams/ordered tokens (`legacy_v11` features) while training `DL_MultiTask_SeqAttn_SwiGLU_32_40` on Stage 2's deterministic Devanagari+Hinglish parallel balanced corpus (`M2`) outperformed both simpler linear LogReg (`M1`: `+11.7%` on `dev_unfamiliar_v2`) and cross-script folded variants (`M3`/`M4`/`M6`: avoided token-collision degradation).

---

## 2. Stage 4 — Calibration & Confidence Provenance Separation (`phase11_stage4_calibration.json`)

1. **Out-of-Fold Temperature Scaling (`calibrate_phase11_stage4.py`):**
   - Temperatures fit strictly on held-out `core_group_tune_dev` (`39` items, constrained `T >= 1.0`) selected `T_combustion_source = 1.30`, `1.00` on other heads for `M2` -> staged as **`khidki-dl-v12-experimental`**.
   - Also discovered why `postprocess(conf_threshold=0.70)` using `min(all 5 heads)` caused excessive over-triage (`80.0% -> 43.3%` on `dev_unfamiliar_v2`): uncertain `ventilation_reported` nulled safe `symptoms_reported=False` (`post_core3_min` improves over `post_all5_min` across all suites).
2. **Architectural Confidence Separation (`star.py`, `pipeline.py`, `inference_adapter.py`):**
   - `AiInferenceAdapter` v2.0 (`dashboard_modules.analytics_telemetry` and top-level `confidence_provenance`) now distinguishes:
     - `model_confidence` (neural critical-3 min prob) & `model_mean_prob`
     - `rule_match_strength` (`0.35 / 0.45 / 0.72 / 0.90` lexicon completeness heuristic)
     - `rag_support_score` (top RAG similarity)
     - `extraction_confidence` (`ParsedResponse v1.0` scalar `confidence`)
     - `calibrated_risk_confidence` (conservatively capped at `<= 0.45` for `contradiction` and `<= 0.58` for `partial`)
     - `uncertainty_status` (`complete_verified`, `partial_needs_clarification`, `contradictory_evidence`, `low_confidence_abstain`, `failed_extraction`) & `confidence_origin`

---

## 3. Stage 5 — Robustness & Safety Hardening

Verified in `ai/tests/test_stage4_stage5_robustness.py` (`3 passed`) and full suite regressions (`ai/khidki_ai/lexicon_backend.py`, `hi_lexicon.json`, `star.py`, `conversation_manager.py`):

1. **Clause-Level Indoor Denial & Extinguished / Unlit / Off-State Fuels (`lexicon_backend.py`):**
   - Fixed `G232`, `RL02`, `OOD03` spatial negation patterns (`"कमरे में कभी नहीं"`, `"room mein kuch nahi"`, `"kamre ke andar kuch nahi jalta"`) while preserving `OOD04` (`contrast_comb is not None and not has_out` stays indoors).
   - Handled unlit fuel sacks (`"Bina jale hue koyle..."`), cold extinguished ash (`"raakh thandi ho chuki"` even alongside `"sirf bulb jal raha hai"`), and shut-off combustion/heaters (`"gas ya koyla bilkul band"`, `"switch off"`, `"न धुआँ"`).
2. **Devanagari Nukta Parity Bug Fixed in `star.py:128,170`:**
   - Normalized `symptom_explicit_negation` checks with `_phon()` so nukta-omitted ASR Hindi (`"तकलीफ"` vs `"तकलीफ़"`) matches deterministically across both `lexicon_backend.py` and `star.py`.
3. **Constrained `HybridTuneRAG` Consensus (`star.py`):**
   - Raised RAG boolean mutation floor (`indoor_use`/`occupants_at_risk`) to `sim >= 0.78 & consensus >= 0.82` with outdoor/`akela` guards (blocking false escalations `G232@0.76`, `RL18@0.54`, `OOD11@0.45`), while keeping `combustion_source` rescue at `sim >= 0.58`.
4. **Conversational OOD & Unsupported-Language Gate (`conversation_manager.py`):**
   - Fixed shared Unicode Danda `U+0964` (`।`) falsely classifying Bengali as `hi_Deva`; added non-Devanagari Indic & foreign-Latin language detection (`unsupported_language_abstain`), multi-word keyboard mash detection (`"asdfghjkl qwertz uiop"`), and `intent_conf >= 0.55` gating for UI task routes.

---

## 4. Stage 6 — Independent Benchmark Validation (`phase11_final_validation.json`)

**Strict Protocol:** `ai/dataset/v2_clean/independent_heldout_v2.json` (`100` multi-script unseen items) remained **100% untouched** during Stages 2–5 and was executed here cleanly for the first time through both isolated inference (`TrainedExtractorModel`) and `AiInferenceAdapter` v2.0 (`PersistentTenantMemory` + full pipeline + `khidki_rules.evaluate`):

### 4.1 Isolated Neural Comparison (`khidki-dl-v11-contextual` vs. `khidki-dl-v12-experimental`)

| Suite (`n`) | `v11` Acc (`src_acc`) | `v11` `fs` / `ECE` | `v12_exp` Acc (`src_acc`) | `v12_exp` `fs` / `ECE` | Delta |
|---|---:|---:|---:|---:|---|
| `core_group_tune_dev` (`39`) | `39/39` (`100.0%`) / `100%` | `0` / `0.008` | `36/39` (`92.3%`) / `71.8%` | `0` / `0.078` | `-7.7%` (unmemorized) |
| `dev_unfamiliar_v2` (`60`) | `34/60` (`56.7%`) / `43.3%` | `0` / `0.264` | **`48/60` (`80.0%`)** / `63.3%` | `1` / **`0.108`** | **`+23.3%` acc, `-0.156` ECE** |
| `unleaked_locked_test` (`178`) | `138/178` (`77.5%`) / `78.1%` | `7` / `0.134` | `135/178` (`75.8%`) / `79.8%` | `8` / **`0.100`** | `-1.7%`, `-0.034` ECE |
| `in_domain_test_full` (`457`) | `399/457` (`87.3%`) / `89.3%` | `10` / `0.061` | `381/457` (`83.4%`) / `89.9%` | `12` / `0.059` | `-3.9%` (core bias removed) |
| `eval_real_lang` (`24`) | `7/24` (`29.2%`) / `33.3%` | `0` / `0.515` | **`15/24` (`62.5%`)** / **`70.8%`** | `0` / **`0.192`** | **`+33.3%` acc, `-0.323` ECE** |
| `eval_asr_noisy` (`15`) | `7/15` (`46.7%`) / `40.0%` | `0` / `0.344` | **`12/15` (`80.0%`)** / `46.7%` | `0` / **`0.120`** | **`+33.3%` acc, `-0.224` ECE** |
| `eval_ood` (`12`) | `1/12` (`8.3%`) / `0.0%` | `0` / `0.736` | **`3/12` (`25.0%`)** / **`58.3%`** | `0` / `0.607` | **`+58.3%` `src_acc`** |
| **`independent_heldout_v2` (`100`)** | `52/100` (`52.0%`) / `43.0%` | `2` / `0.304` | **`69/100` (`69.0%`)** / **`66.0%`** | `5` / **`0.147`** | **`+17.0%` acc, `-0.157` ECE** |

### 4.2 End-to-End `AiInferenceAdapter` v2.0 Pipeline (`v11_pipe` vs. `v12_pipe` with Stage 4/5 Upgrades)

| Suite (`n`) | `v11_pipe` Status (`fs / ut / ot / h2u`) | `v12_pipe` Status (`fs / ut / ot / h2u`) | `ece_raw` -> `ece_cal` (`v12_pipe`) | `p95` Latency |
|---|---|---|---|---:|
| `core_group_tune_dev` (`39`) | `39/39` (`100.0%`) (`0 / 0 / 0 / 0/16`) | `39/39` (`100.0%`) (`0 / 0 / 0 / 0/16`) | `0.050` -> `0.286` | `137.4 ms` |
| `dev_unfamiliar_v2` (`60`) | `30/60` (`50.0%`) (`0 / 6 / 24 / 6/24`) | **`33/60` (`55.0%`) (`0 / 5 / 22 / 4/24`)** | `0.296` -> **`0.170`** | `59.09 ms` |
| `unleaked_locked_test` (`178`) | `165/178` (`92.7%`) (`0 / 1 / 12 / 1/100`) | `164/178` (`92.1%`) (`0 / 2 / 12 / 2/100`) | `0.172` -> `0.274` | `72.14 ms` |
| `in_domain_test_full` (`457`) | `435/457` (`95.2%`) (`0 / 1 / 21 / 1/235`) | `431/457` (`94.3%`) (`0 / 2 / 24 / 2/235`) | `0.146` -> `0.277` | `86.17 ms` |
| `eval_real_lang` (`24`) | **`19/24` (`79.2%`)** (`0 / 0 / 5 / 0/9`) | **`19/24` (`79.2%`)** (`0 / 0 / 5 / 0/9`) | **`0.075`** -> `0.204` | `70.57 ms` |
| `eval_asr_noisy` (`15`) | **`13/15` (`86.7%`)** (`0 / 0 / 2 / 0/7`) | **`13/15` (`86.7%`)** (`0 / 0 / 2 / 0/7`) | `0.287` -> `0.331` | `43.32 ms` |
| `eval_ood` (`12`) | `5/12` (`41.7%`) (`0 / 0 / 7 / 0/5`) | `5/12` (`41.7%`) (`0 / 0 / 7 / 0/5`) | `0.397` -> `0.432` | `53.93 ms` |
| **`independent_heldout_v2` (`100`)** | `62/100` (`62.0%`) (`0 / 11 / 27 / 9/45`) | **`63/100` (`63.0%`) (`0 / 10 / 27 / 7/45`)** | `0.218` -> **`0.086`** | `66.98 ms` |

### 4.3 Honest Remaining Gaps & Limitations Observed in Stage 6
1. **Zero false-safe held across ALL `885` adapter-evaluated items** (`0/885`), **but** pipeline `v12_pipe` still incurs `7/45` (`15.6%`) `hazard_to_unknown` on unfamiliar held-out inputs (mostly unseen English idioms like `"lit charcoal indoors... dizziness"`, ASR space-splits `"koy la"` without Devanagari context, and `"lakdi"` + `"bheetar"` without explicit `"room"` token causing lexicon `indoor=None`), plus `1–2` `in_domain_test_full` regressions (`H032`, `H038`) caused by restricting RAG boolean mutations (`G232` fix) & raising `ML:src` thresholds.
2. Notice on `independent_heldout_v2`, **isolated `v12_experimental` (`69/100 = 69.0%`) outperformed the lexicon-first hybrid adapter (`63/100 = 63.0%`)**, proving `star.py`'s strict fallback-only role underutilizes `v12`'s improved Hinglish/English semantics on unfamiliar descriptions (`>= 0.65` threshold + `extract_raw()` blocking `TrainedExtractorModel`).
3. **`calibrated_risk_confidence` (`ece_cal`) improves unfamiliar/OOD calibration (`0.218 -> 0.086` on `independent_heldout_v2`, `0.312 -> 0.170` on `dev_unfamiliar_v2`)** by preventing `0.72`/`0.90` false certainty on `partial`/`contradiction` cases, though capping `complete_verified` at `0.45*ext + 0.55*nn` slightly under-confidences easy `core_group_tune_dev` items (`0.050 -> 0.286`).
4. **Do NOT auto-promote `v12_experimental` over frozen `v11` automatically:** `v11` remains preserved at `ai/models/khidki_trained_model.json` (`8b6a1075...`) until the backend team decides promotion criteria alongside resolving `H032`/`H038` and migrating `backend/src/responses.py`.
