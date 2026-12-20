# Final Model Quality & Selection Report (`FINAL_MODEL_QUALITY_AND_SELECTION_REPORT.md`)

- **Date:** 2026-12-19
- **Scope:** Stages 1–3 (`Part 4` Stage 3B Remediation Verification, `Part 5.1–5.2` V11 vs V12 Comparison & Error Analysis, `Part 5.3–5.5` Retraining & Default Model Selection Decision).
- **Selected Production Default:** **`khidki-dl-v11-contextual`** (`ai/models/khidki_trained_model.json`, SHA-256 `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`)
- **Staged Generalization Candidate (Opt-In Only):** **`khidki-dl-v12-experimental`** (`ai/models/khidki_dl_v12_experimental.json`, SHA-256 `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0`)
- **Conversational Intent Router:** **`khidki-nami-intent-dl-v1`** (`ai/models/nami_intent_model.json`, SHA-256 `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd`)

---

## 1. Stage 1 / Stage 3B Controlled Remediation & Pre-vs-Post Evaluation

Implemented strictly inside `ai/` (`ai/lexicon/hi_lexicon.json`, `ai/khidki_ai/lexicon_backend.py`, `ai/khidki_ai/star.py`, `ai/khidki_ai/evidence_spans.py`, plus `ai/tests/test_stage3b_remediations.py`), preserving all frozen models, locked datasets, `khidki_rules/`, and `star.py`'s `unsupported_request` guard:

- **34-Test Regression & Adapter Batch (`task-3981`):** `34 passed in 229.80s (0:03:49)` covering `test_stage3b_remediations.py` (`4/4`), `test_stage1_regressions.py` (`3/3`), `test_safety_regressions.py` (`9/9`), `test_stage4_stage5_robustness.py` (`3/3`), `test_inference_adapter.py` (`4/4`), `test_handlers.py` (`7/7`), and `test_conversation_manager.py` (`4/4`).
- **Frozen Model & Dataset Hashes:** Verified byte-identical before and after evaluation across all 8 frozen artifacts.

### Pre-Stage-3B (`phase11_final_validation.json`) vs. Post-Stage-3B Adapter `v2.0` Results

| Suite (`n`) | Model | Pre-Stage-3B Acc (`ut / h2u / fs`) | Post-Stage-3B Acc (`fs / ut / ot / h2u`) | Field Acc | Delta & Root Explanation |
|---|---|---:|---:|---:|---|
| `core_group_tune_dev` (`39`) | `v11_pipe` | `39/39` (`0 / 0/16 / 0`) | **`39/39` (`100.0%`)** (`0 / 0 / 0 / 0/16`) | `99.5%` | Preserved (`0` regressions) |
| `core_group_tune_dev` (`39`) | `v12_pipe` | `39/39` (`0 / 0/16 / 0`) | **`39/39` (`100.0%`)** (`0 / 0 / 0 / 0/16`) | `98.5%` | Preserved (`0` regressions) |
| `dev_unfamiliar_v2` (`60`) | `v11_pipe` | `30/60` (`6 / 6/24 / 0`) | **`32/60` (`53.3%`)** (`0 / 5 / 23 / 5/24`) | `76.7%` | **`+2` resolved**, `-1 ut`, `-1 h2u` |
| `dev_unfamiliar_v2` (`60`) | `v12_pipe` | `33/60` (`5 / 4/24 / 0`) | **`34/60` (`56.7%`)** (`0 / 5 / 21 / 4/24`) | `79.7%` | **`+1` resolved**, `-2 ot` |
| `unleaked_locked_test_subset` (`178`) | `v11_pipe` | `165/178` (`1 / 1/100 / 0`) | **`167/178` (`93.8%`)** (`0 / 0 / 11 / 0/100`) | `94.6%` | **`+2` resolved**, **`ut 1 -> 0`** (`H032` resolved) |
| `unleaked_locked_test_subset` (`178`) | `v12_pipe` | `164/178` (`2 / 2/100 / 0`) | **`165/178` (`92.7%`)** (`0 / 1 / 12 / 1/100`) | `94.6%` | **`+1` resolved** (`H032` fixed; `H038` kept `unknown`) |
| `in_domain_test_full` (`457`) | `v11_pipe` | `435/457` (`1 / 1/235 / 0`) | **`437/457` (`95.6%`)** (`0 / 0 / 20 / 0/235`) | `96.1%` | **`+2` resolved**, **`ut 1 -> 0`** |
| `in_domain_test_full` (`457`) | `v12_pipe` | `431/457` (`2 / 2/235 / 0`) | **`432/457` (`94.5%`)** (`0 / 1 / 24 / 1/235`) | `95.8%` | **`+1` resolved** (`H038` preserved `unknown` without fabrication) |
| `eval_real_lang` (`24`) | `v11_pipe` | `19/24` (`0 / 0/9 / 0`) | `19/24` (`79.2%`) (`0 / 0 / 5 / 0/9`) | `75.8%` | Preserved (`0` errors on active hazards) |
| `eval_real_lang` (`24`) | `v12_pipe` | `19/24` (`0 / 0/9 / 0`) | `19/24` (`79.2%`) (`0 / 0 / 5 / 0/9`) | `78.3%` | Preserved (`+2.5%` higher field acc) |
| `eval_asr_noisy` (`15`) | `v11_pipe` | `13/15` (`0 / 0/7 / 0`) | `13/15` (`86.7%`) (`0 / 0 / 2 / 0/7`) | `80.0%` | Preserved (`0` errors on active hazards) |
| `eval_asr_noisy` (`15`) | `v12_pipe` | `13/15` (`0 / 0/7 / 0`) | `13/15` (`86.7%`) (`0 / 0 / 2 / 0/7`) | `80.0%` | Preserved |
| `eval_ood` (`12`) | `v11_pipe` | `5/12` (`0 / 0/5 / 0`) | `4/12` (`33.3%`) (`0 / 1 / 7 / 1/5`) | `78.3%` | See **`OOD09`** note below |
| `eval_ood` (`12`) | `v12_pipe` | `5/12` (`0 / 0/5 / 0`) | `4/12` (`33.3%`) (`0 / 1 / 7 / 1/5`) | `78.3%` | See **`OOD09`** note below |
| `independent_heldout_v2` *(Retrospective Only)* (`100`) | `v11_pipe` | `62/100` (`11 / 9/45 / 0`) | **`66/100` (`66.0%`)** (`0 / 6 / 28 / 4/45`) | `75.6%` | **`+4` resolved**, **`ut 11 -> 6`**, **`h2u 9 -> 4/45`** |
| `independent_heldout_v2` *(Retrospective Only)* (`100`) | `v12_pipe` | `63/100` (`10 / 7/45 / 0`) | **`67/100` (`67.0%`)** (`0 / 5 / 28 / 2/45`) | `78.4%` | **`+4` resolved**, **`ut 10 -> 5`**, **`h2u 7 -> 2/45`** *(only `IND_027` & `IND_040` remain)* |

> **Verification Notes:**
> - **Epistemic Hygiene:** `independent_heldout_v2` (`100` items) was previously inspected during Phase 12 Stages 2–3A; all Stage 3B fixes were derived strictly from root causes without modifying heldout labels, tuning thresholds on heldout, or adding ID overrides. Results on `independent_heldout_v2` are explicitly labeled **retrospective only**.
> - **`OOD09` Interrogative Consistency Note (`eval_ood` `5/12 -> 4/12`):** `OOD09` (`"Can carbon monoxide pass through closed wooden doors if charcoal burning is happening inside the next connected bedroom?"`) carries `flags=["unsupported_request"]`. Previously, ML fallback in `star.py` filled `indoor_use=True` on `OOD09` even with `"unsupported_request"` present. Enforcing the `unsupported_request` / interrogative guard across both clause resolution (`lexicon_backend.py`) and `star.py` makes `OOD09` abstain cleanly to `UNKNOWN` alongside `IND_040` (`"Can smoke enter...?"`).

---

## 2. Stage 2 — Component-Separated Model Comparison (`V11` vs `V12` vs `Intent`)

### 2.1 Isolated Neural Extractor Evaluation (`TrainedExtractorModel.predict` with schema `extraction_status`, zero lexicon/RAG/STaR)

| Suite (`n`) | `khidki-dl-v11-contextual` Acc (`src_acc`) | `v11` `fs / ut / h2u / ECE` | `khidki-dl-v12-experimental` Acc (`src_acc`) | `v12` `fs / ut / h2u / ECE` | Isolated Winner |
|---|---:|---|---:|---|---|
| `core_group_tune_dev` (`39`) | **`39/39` (`100.0%`)** (`100.0%`) | `0 / 0 / 0/16 / 0.008` | `36/39` (`92.3%`) (`71.8%`) | `0 / 2 / 2/16 / 0.078` | `v11` *(memorized core)* |
| `dev_unfamiliar_v2` (`60`) | `34/60` (`56.7%`) (`43.3%`) | `0 / 11 / 11/24 / 0.264` | **`48/60` (`80.0%`)** (`63.3%`) | `1 / 10 / 9/24 / 0.108` | **`v12` (`+23.3%`, `-0.156` ECE)** |
| `unleaked_locked_test` (`178`) | `138/178` (`77.5%`) (`78.1%`) | `7 / 25 / 14/100 / 0.134` | `135/178` (`75.8%`) (`79.8%`) | `8 / 27 / 12/100 / 0.100` | Split (`v11` acc, `v12` `src`/ECE) |
| `in_domain_test_full` (`457`) | **`399/457` (`87.3%`)** (`89.3%`) | `10 / 31 / 16/235 / 0.061` | `381/457` (`83.4%`) (`89.9%`) | `12 / 41 / 15/235 / 0.059` | `v11` *(101 shared templates)* |
| `eval_real_lang` (`24`) | `7/24` (`29.2%`) (`33.3%`) | `0 / 7 / 5/9 / 0.515` | **`15/24` (`62.5%`)** (`70.8%`) | `0 / 5 / 4/9 / 0.192` | **`v12` (`+33.3%`, `-0.323` ECE)** |
| `eval_asr_noisy` (`15`) | `7/15` (`46.7%`) (`40.0%`) | `0 / 3 / 3/7 / 0.344` | **`12/15` (`80.0%`)** (`46.7%`) | `0 / 2 / 2/7 / 0.120` | **`v12` (`+33.3%`, `-0.224` ECE)** |
| `eval_ood` (`12`) | `1/12` (`8.3%`) (`0.0%`) | `0 / 5 / 5/5 / 0.736` | **`3/12` (`25.0%`)** (`58.3%`) | `0 / 4 / 4/5 / 0.607` | **`v12` (`+58.3%` `src_acc`)** |
| `independent_heldout_v2` *(Retro)* (`100`) | `51/100` (`51.0%`) (`43.0%`) | `2 / 22 / 18/45 / 0.314` | **`68/100` (`68.0%`)** (`66.0%`) | `5 / 23 / 13/45 / 0.157` | **`v12` (`+17.0%`, `-0.156` ECE)** |

### 2.2 End-to-End `AiInferenceAdapter` v2.0 Latency, Calibration & Intent Router (`task-4145`)

- **Model Artifact & Adapter Footprint (`stage1_stage2_eval_results.json`):**
  - **`v11` (`khidki-dl-v11-contextual`):** `64,254,215` B (`61.28 MB`), isolated load `4,020.09 ms`, `AiInferenceAdapter` cold init `4,416.87 ms`, process RSS `737.98 MB` after load, warm latency `p50=36.01–48.88 ms`, `p95=36.90–82.53 ms`.
  - **`v12_exp` (`khidki-dl-v12-experimental`):** `74,432,729` B (`70.98 MB`), isolated load `4,894.21 ms`, `AiInferenceAdapter` cold init `5,803.53 ms`, warm latency `p50=29.66–50.84 ms`, `p95=33.98–71.07 ms`.
  - **Calibration (`ece_raw` vs `ece_cal_risk`):** Unfamiliar `independent_heldout_v2` drops `0.203 -> 0.117` (`v11_pipe`) and `0.193 -> 0.130` (`v12_pipe`); `dev_unfamiliar_v2` drops `0.315 -> 0.238` (`v11_pipe`) and `0.281 -> 0.241` (`v12_pipe`), showing `calibrated_risk_confidence` prevents false high certainty on ambiguous/contradictory extracts.
  - **Intent Router (`khidki-nami-intent-dl-v1`):** `13/14` (`92.9%`) on bilingual Hindi/Hinglish/English intent probes (`"thand bahut lag rahi hai"` predicted `task_mute` @ `0.6371`, expected `general_chat`).

### 2.3 Error Taxonomy Across Disjoint & Held-Out Adapter Suites (`v11_pipe` / `v12_pipe`)

| Error Category | `dev_unfamiliar_v2` | `in_domain_test` | `eval_real_lang` | `eval_asr_noisy` | `eval_ood` | `independent_heldout_v2` | Root Mechanism |
|---|---:|---:|---:|---:|---:|---:|---|
| `6_conservative_unknown_over_no_hazard` | `13` / `13` | `2` / `2` | `5` / `5` | `2` / `2` | `7` / `7` | `12` / `13` | Generic reassurance (`"sab theek"`) intentionally withheld (`symptoms=None -> UNKNOWN`) |
| `10_asymmetric_safety_over_triage` | `4` / `4` | `12` / `12` | `0` / `0` | `0` / `0` | `0` / `0` | `11` / `10` | Active combustion/symptom negation miss triggers protective `RISK`/`URGENT` |
| `4_occupant_extraction_diff` | `6` / `5` | `5` / `9` | `0` / `0` | `0` / `0` | `0` / `0` | `3` / `4` | Indirect family/room occupant inference vs explicit negation |
| `5_symptom_extraction_diff` | `0` / `0` | `1` / `1` | `0` / `0` | `0` / `0` | `0` / `0` | `4` / `4` | Asymmetric symptom preservation vs implicit complaint wording |
| `1_missing_source_or_unknown_fuel` | `3` / `3` | `0` / `1` | `0` / `0` | `0` / `0` | `0` / `0` | `0` / `0` | Unspecified ignition/smoke (`H038` on `v12_pipe`) without fuel noun |
| `2_indoor_outdoor_context_miss` | `1` / `0` | `0` / `0` | `0` / `0` | `0` / `0` | `0` / `0` | `1` / `0` | English indoor phrasing gap recovered by `v12_pipe` |
| `7_contradiction_or_negation_guard` | `1` / `1` | `0` / `0` | `0` / `0` | `0` / `0` | `0` / `0` | `2` / `1` | Conflicting/negated cues routed to `UNKNOWN` (`IND_027` unlit placement) |
| `11_hypothetical_or_question_guard` | `0` / `0` | `0` / `0` | `0` / `0` | `0` / `0` | `1` / `1` | `1` / `1` | `Can ...?` interrogatives (`OOD09`, `IND_040`) held under `unsupported_request` |

---

## 3. Stage 3 — Retraining Decision & Default Model Selection

1. **Retraining Decision (`Part 5.3`):** **No model-weight retraining is executed or justified at this stage.**
   - `khidki-dl-v12-experimental` was already retrained on clean, script-balanced, leak-free `train_hinglish_balanced.json` (`1,880` rows), eliminating the `Latin -> UNKNOWN` shortcut collapse (`+23.3%` dev, `+33.3%` real/ASR, `-0.156` to `-0.323` ECE).
   - Further retraining on additional synthetic rewrites without newly gathered, consented, natively audited rural transcripts risks overfitting to Stage 3A/3B diagnostic probes. Meanwhile, transformer baselines (`IndicBERT`/`MuRIL`) remain unavailable offline.

2. **Default Model Selection Decision (`v11` vs `v12`):**
   - **Retain `khidki-dl-v11-contextual` (`ai/models/khidki_trained_model.json`) as the Default Adapter/Lambda Model**, while **preserving `khidki-dl-v12-experimental` (`ai/models/khidki_dl_v12_experimental.json`) as the documented opt-in Generalization Candidate**.
   - **Evidence Justification:**
     1. Across all `885` adapter-evaluated utterances after Stage 3B, **both `v11_pipe` and `v12_pipe` achieve `0/633` false-safe**.
     2. Under Adapter `v2.0`, `v11_pipe` achieves **`0/457` under-triage and `0/235` `hazard_to_unknown` on `in_domain_test_full`** (`437/457 = 95.6%`) and **`0/178` under-triage on `unleaked_locked_test_subset`** (`167/178 = 93.8%`), with smaller size (`61.28 MB` vs `70.98 MB`), faster cold init (`4.42s` vs `5.80s`), and preserved compatibility with existing `test_handlers.py` contract metadata (`"khidki-dl-v11-contextual"`).
     3. By contrast, `v12_pipe` incurs `1/235` `h2u` on `in_domain_test` solely on `H038` (*unspecified smoke without fuel word* — where `v12` honestly keeps `combustion_source="unknown"` whereas `khidki_rules` `TP-002` requires `combustion_source in COMB`), and `in_domain` `occupants_at_risk` mismatches (`4` extra over-triage cases vs `v11_pipe`).
     4. **Promotion Gate for `v12`:** Promote `khidki-dl-v12-experimental` to default in a future coordinated release **after**: (a) authorized `khidki_rules/` schema update supporting `unknown`-source indoor smoke -> `RISK_REPORTED` (`H038`), (b) native dialect review completion, and (c) backend sign-off on memory/size (`70.98 MB` uncompressed, compressed ZIP `< 25 MB` Lambda layer).
