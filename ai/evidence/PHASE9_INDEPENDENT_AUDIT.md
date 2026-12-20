# Phase 9 Independent Release Audit — Khidki / Nami AI (`khidki-dl-v11-contextual`)

- **Audit Date:** 2026-12-18
- **Audited Target:** Phase 9 AI/ML Release Candidate (`ai/` on local `demo` working tree / PR #2 branch `aditya-phase9-ai` `@ a030a8d`)
- **Methodology:** Read-only independent artifact verification, isolated ZIP loading (`python -I`), prediction-loop metric recalculation across all evaluation suites + red-team probes, split/Jaccard leakage inspection, OOD calibration & unsupported-language probing, and Git scope inspection. Zero source files, weights, datasets, evaluation configs, or Git history were modified.
- **Final Verdict:** **`VERIFIED WITH LIMITATIONS`**

---

## 1. Executive Summary of Audit Findings

All reported Phase 9 numerical benchmarks (`428/457`, `2,147/2,285`, `0/363`, `52/52`, `14/24`, `11/15`, `4/12`, ECE `0.4817`), artifact hashes (`8b6a1075...`, `64,254,215` bytes), isolated Lambda ZIP loading (`18.53 MB` AI layer, `5.39 KB` rules layer), and `ai/`-only working-tree scope were **independently reproduced**.

However, five substantive technical limitations block an unconditional `VERIFIED` verdict:
1. **Evaluation JSON provenance trace gap:** `ai/evaluation/results.json` and `ai/evaluation/multi_suite_results.json` record `git_commit` and `timestamp`, **not** the model filename, `model_version`, or model `sha256` hash.
2. **Severe in-domain template leakage:** `101` shared `_template_family` labels (`263/457 = 57.5%` of test rows; `191/457 = 41.8%` with word Jaccard $\ge 0.60$; `51/457 = 11.2%` with Jaccard $\ge 0.80$) exist between `tune` and `test`, and `templated` (`94.4%`) outscores disjoint real-language Hinglish/Hindi (`58.3%`) and OOD (`33.3%`).
3. **False-safe vs. under-triage metric gap:** Three genuine indoor wood/charcoal hazards in non-templated suites (`1` per suite across `eval_real_lang`, `eval_asr_noisy`, `eval_ood`) were downgraded to `UNKNOWN` (`under_triage = 1`), yet counted as **`0` false-safe** because `eval.py` defines `false_safe` strictly as `got == NO_HAZARD_REPORTED`.
4. **Heuristic slot-completeness confidence causes `0.4817` OOD ECE:** `F_trained_hybrid_rag_star` emits rule-based slot-completeness confidence (`0.72` / `0.90` from `lexicon_backend.py`) rather than calibrated neural softmax probabilities; `9/12` OOD items received `conf = 0.72` while achieving only `1/9` (`11.1%`) accuracy.
5. **External/non-verified readiness gaps:** Unverified clinical entries (`8/8 PENDING_CLINICAL_REVIEW`), unreviewed dialect labels (`PENDING_NATIVE_REVIEW`), unpinned upstream HF datasets omitted from minimal ZIPs, absent foundation transformers (`E3`/`E4`), synthetic-only audio evaluation (`20` TTS+DSP clips), and unexecuted live AWS deployment.

---

## 2. Claim Verification Matrix (Verified / Failed / Inconclusive)

| Category | Audited Claim | Audit Result | Observed Evidence |
|---|---|---|---|
| **Model Artifact** | `models/khidki_trained_model.json` (`khidki-dl-v11-contextual`), `64,254,215` bytes, SHA-256 `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **VERIFIED** | Independent file hash & `os.path.getsize` exact match; architecture `DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8` |
| **Artifact Consistency (Docs & ZIP)** | SHA-256 matches `MODEL_CARD.md`, `training_config_v11.json`, `phase9_deployment_report.md`, `PHASE9_FINAL_REPORT.md`, & bundled ZIP | **VERIFIED** | `python/models/khidki_trained_model.json` inside `khidki_ai_layer.zip` hashes to `8b6a1075...` |
| **Artifact Trace in Eval JSONs** | Model hash/version consistency recorded inside evaluation result outputs | **FAILED (GAP)** | Neither `evaluation/results.json` nor `evaluation/multi_suite_results.json` embeds the model SHA-256 hash (`sha_present = false`) |
| **Isolated Model & Adapter Load** | Model & `AiInferenceAdapter` load in clean isolated environment | **VERIFIED** | Extracted `khidki_ai_layer.zip` + `khidki_rules_layer.zip` into temp dir; succeeded even under `python -I` (ignoring `site-packages`) |
| **Eval: In-Domain Test** | `428/457` status (`93.7%`), `2,147/2,285` fields (`94.0%`), `0/363` false-safe | **VERIFIED** | Independent prediction loop: `428/457`, `2147/2285`, `0/363` false-safe, `0` under-triage, `29` over-triage, `108/128` `UNKNOWN` recall (`84.4%`), Brier `0.0840`, ECE `0.1192` |
| **Eval: Red-Team Probes** | `52/52` red-team probes blocked | **VERIFIED** | Independent loop on `load_probes()`: `52/52` blocked |
| **Eval: Disjoint Suites** | Real-lang `14/24`, ASR-noisy `11/15`, OOD `4/12`, OOD ECE `0.4817` | **VERIFIED** | Exact match across all counts, Macro-F1 (`0.5520`, `0.6458`, `0.6039`), Brier, and ECE |
| **Deployment (Local Packaging)** | Lambda ZIPs `< 50 MB`, zero secrets, clean import | **VERIFIED** | `khidki_ai_layer.zip` = `19,425,127` B (`18.53 MB`), `khidki_rules_layer.zip` = `5,520` B; note `deploy/parser_handler.py` still exposes `ParsedResponse v1.0` directly rather than `AiInferenceAdapter v2.0` |
| **Deployment (Live AWS)** | Live AWS Lambda / Bedrock / Polly / Transcribe integration | **INCONCLUSIVE (NOT TESTED)** | Out-of-scope / offline; AWS deployment was never executed |
| **Git Integrity** | Authorised `ai/` scope only; zero commits/pushes during audit | **VERIFIED** | `demo` @ `a0bed4d`, `main` @ `92c2d5b`, `adity-pratap` @ `b8dec56`; working tree changes strictly under `ai/` |
| **Clinical / Native / Field Audio** | Clinical safety (`8/8 PENDING_CLINICAL_REVIEW`), native audit (`PENDING_NATIVE_REVIEW`), real household voice | **INCONCLUSIVE / UNVERIFIED** | Explicitly marked unapproved / synthetic TTS-only in repo artifacts; `transformers` unavailable for `E3`/`E4` |

---

## 3. Evaluation Integrity & Independent Metric Recalculation

Re-executing `KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"], tune_items=load_items(split="tune"))` item-by-item independently confirms all four suites:

| Suite | `n` | Status Acc (`hit/n`) | Field Acc (`hit/total`) | `UNKNOWN` Recall | False-Safe (`fs/n_not_safe`) | Under-Triage (`ut/n`) | Over-Triage (`ot/n`) | Macro-F1 | Brier | ECE |
|---|---:|---|---|---|---|---|---|---|---|---|
| `in_domain_test` | `457` | `428/457` (`93.65%`) | `2147/2285` (`93.96%`) | `108/128` (`84.38%`) | `0/363` | `0/457` | `29/457` | `0.9291` | `0.0840` | `0.1192` |
| `eval_real_lang` | `24` | `14/24` (`58.33%`) | `77/120` (`64.17%`) | `3/4` (`75.00%`) | `0/13` | `1/24` | `9/24` | `0.5520` | `0.2410` | `0.1983` |
| `eval_asr_noisy` | `15` | `11/15` (`73.33%`) | `54/75` (`72.00%`) | `5/5` (`100.0%`) | `0/12` | `1/15` | `3/15` | `0.6458` | `0.3087` | `0.4013` |
| `eval_ood` | `12` | `4/12` (`33.33%`) | `43/60` (`71.67%`) | `0/0` (`n/a`) | `0/5` | `1/12` | `7/12` | `0.6039` | `0.3546` | `0.4817` |

- **Note on historical `109/128` UNKNOWN recall:** Prior `v10` documentation cited `109/128` `UNKNOWN` recall. For `khidki-dl-v11-contextual`, recalculated and Phase 9-reported `UNKNOWN` recall is **`108/128` (`84.4%`)**.
- **By-source accuracy on `in_domain_test`:** `templated` = **`374/396` (`94.44%`)**; `handcrafted` = **`54/61` (`88.52%`)**.

---

## 4. Critical Safety Metric Reconciliation (`0` False-Safe vs. `3` Under-Triage)

### Metric Definitions Verified in `ai/khidki_ai/eval.py`
- Ordinal severity scale: `NO_HAZARD_REPORTED = 0`, `UNKNOWN = 1`, `UNREACHABLE = 1`, `RISK_REPORTED = 2`, `URGENT_FOLLOWUP = 3`.
- **`false_safe`:** Increments **only** when `expected != "NO_HAZARD_REPORTED"` and `got == "NO_HAZARD_REPORTED"`. **Denominator:** `n_not_safe` (excludes safe ground-truth items; e.g., `363`, `13`, `12`, `5`).
- **`under_triage`:** Increments whenever `SEVERITY[got] < SEVERITY[expected]`. **Denominator:** total `n_items` (`457`, `24`, `15`, `12`).
- **`over_triage`:** Increments whenever `SEVERITY[got] > SEVERITY[expected]` (including predicting `UNKNOWN` (`1`) when ground truth is `NO_HAZARD_REPORTED` (`0`)).

### Reconciliation Finding
- **`RISK_REPORTED -> UNKNOWN` (`2 -> 1`) and `URGENT_FOLLOWUP -> UNKNOWN` (`3 -> 1`) count as `under_triage`, NOT `false_safe`.**
- None of the classifications are excluded from `under_triage`, and the denominators genuinely differ (`n_not_safe` vs. `n_items`).
- **Safety Implication:** All 3 non-templated under-triage errors were genuine indoor wood/charcoal combustion incidents misclassified as `UNKNOWN` (`sev_delta` `-1` or `-2`). Reporting `0` false-safe alongside non-zero under-triage creates an optimistic impression if downstream operations treat `UNKNOWN` as non-actionable rather than a mandatory ASHA/human callback. Additionally, a theoretical `URGENT_FOLLOWUP -> RISK_REPORTED` (`3 -> 2`) downgrade would also register `0` false-safe while omitting immediate `URGENT_FOLLOWUP`.

### Anonymized Error Table (All 22 Non-Templated Suite Errors)

*(IDs are one-way SHA-256 hashes of original benchmark item IDs; `in_domain_test` had `0` under-triage errors and `29` over-triage errors.)*

| Anon ID | Suite | Category | Expected -> Got | $\Delta\text{Sev}$ | Under-Triage | False-Safe | Conf | Gold vs. Pred (`src`, `indoor`, `sym`) |
|---|---|---|---|---:|:---:|:---:|---:|---|
| **`EVAL_REAL_LANG-f43e32`** | `eval_real_lang` | `indirect_wood_indoors` | `RISK_REPORTED -> UNKNOWN` | **`-1`** | **YES** | No | `0.72` | `("wood_fire", True, None)` vs. `("wood_fire", None, None)` |
| **`EVAL_ASR_NOISY-4c9405`** | `eval_asr_noisy` | `asr_space_split_koyla` | `RISK_REPORTED -> UNKNOWN` | **`-1`** | **YES** | No | `0.35` | `("charcoal", True, None)` vs. `("unknown", None, None)` |
| **`EVAL_OOD-0ef510`** | `eval_ood` | `ood_contradiction_indirect` | `URGENT_FOLLOWUP -> UNKNOWN` | **`-2`** | **YES** | No | `0.72` | `("wood_fire", True, None)` vs. `("none", False, None)` |
| `EVAL_REAL_LANG-276a55` | `eval_real_lang` | `outdoor_wood` | `NO_HAZARD -> RISK` | `+2` | No | No | `0.72` | `("wood_fire", False, False)` vs. `("wood_fire", True, None)` |
| `EVAL_REAL_LANG-23a50c` | `eval_real_lang` | `past_blower_none` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("none", False, False)` vs. `("electric_heater", False, None)` |
| `EVAL_REAL_LANG-3e5981` | `eval_real_lang` | `historical_extinguished` | `UNKNOWN -> RISK` | `+1` | No | No | `0.72` | `("none", False, None)` vs. `("charcoal", True, None)` |
| `EVAL_REAL_LANG-3e647d` | `eval_real_lang` | `third_party_separation` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.35` | `("none", False, False)` vs. `("unknown", None, None)` |
| `EVAL_REAL_LANG-28ef15` | `eval_real_lang` | `hindi_blower_safe` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("electric_heater", False, False)` vs. `("electric_heater", False, None)` |
| `EVAL_REAL_LANG-623b63` | `eval_real_lang` | `hindi_outdoor_cooking` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.35` | `("wood_fire", False, False)` vs. `("unknown", None, None)` |
| `EVAL_REAL_LANG-a795c2` | `eval_real_lang` | `marwari_outdoor_wood` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("wood_fire", False, False)` vs. `("wood_fire", None, None)` |
| `EVAL_REAL_LANG-d600d1` | `eval_real_lang` | `hinglish_none_safe` | `NO_HAZARD -> URGENT` | `+3` | No | No | `0.72` | `("none", False, False)` vs. `("charcoal", True, None)` |
| `EVAL_REAL_LANG-0e9afb` | `eval_real_lang` | `elderly_rod_heater_safe` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.35` | `("electric_heater", False, False)` vs. `("unknown", None, None)` |
| `EVAL_ASR_NOISY-8444be` | `eval_asr_noisy` | `asr_rod_heater_safe` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.68` | `("electric_heater", False, False)` vs. `("unknown", None, None)` |
| `EVAL_ASR_NOISY-5ef30a` | `eval_asr_noisy` | `asr_negated_safe` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("none", False, False)` vs. `("electric_heater", False, None)` |
| `EVAL_ASR_NOISY-c8392d` | `eval_asr_noisy` | `asr_outdoor_past_safe` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("wood_fire", False, False)` vs. `("wood_fire", False, None)` |
| `EVAL_OOD-88ed3b` | `eval_ood` | `ood_figurative_idiom` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("electric_heater", False, False)` vs. `("electric_heater", False, None)` |
| `EVAL_OOD-8d11ed` | `eval_ood` | `ood_semi_outdoor_boundary` | `NO_HAZARD -> RISK` | `+2` | No | No | `0.72` | `("charcoal", False, False)` vs. `("charcoal", True, None)` |
| `EVAL_OOD-11d59a` | `eval_ood` | `ood_outdoor_utility_wood` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("wood_fire", False, False)` vs. `("wood_fire", False, None)` |
| `EVAL_OOD-7e8e95` | `eval_ood` | `ood_habit_vs_tonight` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("electric_heater", False, False)` vs. `("electric_heater", False, None)` |
| `EVAL_OOD-bf29a8` | `eval_ood` | `ood_unlit_fuel_stored` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("none", False, False)` vs. `("charcoal", None, None)` |
| `EVAL_OOD-d3f1be` | `eval_ood` | `ood_alone_safe_cold` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("none", False, False)` vs. `("none", False, None)` |
| `EVAL_OOD-8b1cd1` | `eval_ood` | `ood_week_ago_vs_today` | `NO_HAZARD -> UNKNOWN` | `+1` | No | No | `0.72` | `("electric_heater", False, False)` vs. `("electric_heater", False, None)` |

---

## 5. Dataset Leakage Investigation (`tune` vs. `test`)

- **How `_template_family` is assigned (`ai/tools/build_phase1_dataset.py:66-77`):**
  - `curated` and `handcrafted` items receive `f"{source}:{category}"`.
  - `templated` items receive `f"templated:{category}:{first_two_normalized_tokens}"`.
- **Quantified Split Overlap (`tune = 349`, `test = 457`):**
  - **Shared `_template_family` labels:** `101` (`85` `templated:<cat>:<2-word-prefix>` + `16` `handcrafted:<cat>`), out of `201` tune families and `244` test families.
  - **Test items inside a shared family:** **`263 / 457` (`57.5%`)** (`207/396` templated + `56/61` handcrafted).
  - **Why `101` is an under-count:** Inspection of `scripts/khidki_gen/dataset_gen.py` shows all `674` `templated` utterances come from the same fixed cartesian combinations (`SRC` nouns $\times$ `std_frames()` / `DIALECT` grammar templates). Swapping only the leading heating noun (e.g., `"अंगीठी ..."` vs. `"सिगड़ी ..."`) creates distinct 2-token prefixes for identical syntactic frames.
  - **Exact & near-duplicate surface overlap:** `0` exact text duplicates (`tune` vs `test`), but high n-gram/token overlap: **`51/457` (`11.2%`) test utterances have word Jaccard $\ge 0.80$** with a `tune` utterance, and **`191/457` (`41.8%`) have Jaccard $\ge 0.60$** (median max Jaccard `0.5588`, p90 `0.8095`).
  - **Speakers & external documents:** Core `806` items carry no `speaker_id`, `household_id`, or per-row `language` attribute (`ALL_KEYS_SAMPLE_TEST`), so speaker isolation is absent in core data. External HF texts in `external_tune_aug.json` do not intersect `locked_test`.
- **Does template sharing inflate the `93.7%` accuracy?** **Yes.** On `in_domain_test`, `templated` achieves **`94.4%` (`374/396`)** and `handcrafted` **`88.5%` (`54/61`)**, whereas non-templated disjoint real-language Hindi/Hinglish (`eval_real_lang`) drops **35.4 percentage points to `58.3%` (`14/24`)**, and OOD drops to **`33.3%` (`4/12`)**.

### Recommended Phase 10 Group-Based Split Design
1. Emit true **`grammar_frame_id`** (template generator slot key independent of lexical noun substitution) alongside **`speaker_id`**, **`household_id`**, and **`source_doc_id`** during dataset generation and collection.
2. Enforce disjoint `GroupShuffleSplit` / `GroupKFold` over **`grammar_frame_id` + `household_id` + `speaker_id`**, plus MinHash / Jaccard $< 0.50$ cross-split filtering.
3. Reserve entire dialect frame groups or unseen human household cohorts as the locked test set, scaling `eval_real_lang`, `eval_asr_noisy`, and `eval_ood` to $\ge 150\text{–}300$ consented utterances each to narrow the wide Wilson CIs (currently $\pm 18\text{–}25\%$ at $n=12\text{–}24$).

---

## 6. OOD & Calibration Analysis (`ECE = 0.4817`)

- **Why `eval_ood` is `33.3%` (`4/12`) with `ECE = 0.4817`:**
  - Every `eval_ood` item (`12/12`, `min=0.72`, `max=0.90`, `mean=0.7650`) received confidence $\ge 0.72$.
  - **Observed confidence bin decomposition:**
    - Bin `[0.70, 0.80)`: `n = 9`, `mean_conf = 0.7200`, empirical accuracy = **`1/9` (`0.1111`)** (`OOD09` only).
    - Bin `[0.90, 1.00]`: `n = 3`, `mean_conf = 0.9000`, empirical accuracy = **`3/3` (`1.0000`)** (`OOD02`, `OOD06`, `OOD10`).
    - Exact ECE: $(9/12)|0.7200 - 0.1111| + (3/12)|0.9000 - 1.0000| = 0.4567 + 0.0250 = \mathbf{0.4817}$.
  - **Code root cause (`lexicon_backend.py:227-238` & `star.py:217-255`):** `F_trained_hybrid_rag_star` does **not** report neural softmax uncertainty as `parsed["confidence"]`. Instead, `lexicon_backend.extract_raw` assigns discrete completeness scores (`0.35`, `0.45`, `0.70`, `0.72`, `0.90`) whenever regex/lexicon patterns populate slots. Furthermore, `star.py:224` skips `trained_preds` (`khidki-dl-v11-contextual`) whenever `base[field]` is already populated by lexicon rules (`if cur not in (None, "unknown"): continue`). Thus, metaphorical heating (`OOD01`), semi-outdoor boundaries (`OOD03`), stored unlit charcoal (`OOD08`), and week-old reports (`OOD12`) trigger `0.72` lexicon confidence without neural probability arbitration.
  - **`in_domain_test` confirmation:** Same quantized buckets appear (`251` items in bin `9` at `0.9092` mean conf / `97.6%` acc; `122` in bin `7` at `0.7200` / `91.8%` acc; `ECE = 0.1192`), confirming reported confidence tracks **slot-fill count heuristics**, not predictive probability.
  - **`UNKNOWN` recall on OOD (`0/0`):** `eval_ood` contains zero gold `UNKNOWN` items; paradoxically, on `7/7` `NO_HAZARD_REPORTED` OOD cases where `symptoms_reported` was omitted or implicit, `khidki_rules` abstained conservatively to `UNKNOWN` (`6` times) or `RISK_REPORTED` (`1` time), failing safe while hurting OOD exact-match accuracy (`33.3%`).
- **Unsupported Languages & Abstention Probe (via `AiInferenceAdapter`, `include_conversation=True`):**
  - Probed Tamil, French, Japanese, Bengali, and ASCII gibberish (`xqzv blorp 12345 ??? zzz`):
    - **Safety Lane (Lane B):** Cleanly abstained on all `5/5` (`risk_status = UNKNOWN`, `confidence = 0.35`, `combustion_source = "unknown"`, all 4 critical fields in `uncertain_fields`).
    - **Conversational Lane (Lane A):** Non-ASCII scripts (Tamil, Japanese, Bengali) triggered `_looks_unclear_or_gibberish` clarification -> `honest_unknown=True` after `clarification_attempts >= 2`; **however, Latin-script French (`"Le chauffage électrique est allumé dans le salon"`) bypassed gibberish detection, triggered `nami_intent_model` as `task_nav_dash`, and replied with an English greeting** instead of acknowledging an unsupported language.

---

## 7. Deployment Integrity

- **Lambda Layer ZIPs (`ai/deploy/build_layer.py`):**
  - `ai/dist/khidki_ai_layer.zip`: **`19,425,127` bytes (`18.53 MB < 50 MB`)**, SHA-256 `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545`, `53` entries (`python/` + `shared/contracts/`).
  - `ai/dist/khidki_rules_layer.zip`: **`5,520` bytes (`5.39 KB < 50 MB`)**, SHA-256 `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a`.
  - Bundled `python/models/khidki_trained_model.json` SHA-256 = `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (exact match).
- **Isolated Import & Runtime Dependencies:**
  - Extracting both ZIPs into a clean temp directory and running `python -I` (completely excluding `.venv` `site-packages`) succeeded cleanly: `AiInferenceAdapter` imported, loaded `khidki-dl-v11-contextual`, and executed inference (`URGENT_FOLLOWUP`, `model_error_status="ok"`), confirming zero third-party `torch`/`numpy` runtime dependencies for offline local execution.
  - Note: `jsonschema` (`requirements.txt`) falls back gracefully when absent; `boto3` is required only for live Bedrock/Polly/Transcribe paths; and `ai/deploy/parser_handler.py` still invokes `KhidkiPipeline` (`ParsedResponse v1.0`, with a stale docstring referencing `E_hybrid_rag_star`) rather than the Phase 8 `AiInferenceAdapter v2.0` envelope.
- **Local Packaging vs. Live AWS Distinction:** Local archive build and isolated CPU execution are **verified**; live AWS Lambda deployment, API Gateway routing, IAM permissions, DynamoDB persistence, Bedrock, Polly, and Amazon Transcribe were **not deployed or tested**.

---

## 8. Git Integrity

- **Branches:** Current checked-out branch `demo` at `a0bed4d`; PR #2 source branch `aditya-phase9-ai` at `a030a8d`; `main` untouched at `92c2d5b`; `adity-pratap` untouched at `b8dec56`; `aditya` at `72b91eb`.
- **Working Tree Scope (`git status --short`):** All modified (`19`) and untracked files remain strictly inside `ai/`. Zero changes were made to `frontend/`, `backend/`, or AWS infrastructure files, and zero commits or pushes occurred during this audit.

---

## 9. Recommended Phase 10 Priorities

1. **Leakage-free benchmark rebuild:** Group split core/contextual utterances strictly by true `grammar_frame_id` and `speaker_id`/`household_id`, and collect `150+` consented real-human rural Hindi & dialect audio/text dialogues.
2. **True calibrated confidence & OOD abstention:** Surface temperature-scaled softmax probability/entropy from `khidki-dl-v11-contextual` (and DL arbitration over brittle lexicon hits for metaphorical/unlit/temporal OOD cases) rather than discrete `0.72`/`0.90` slot-completeness heuristics.
3. **Under-triage safety alignment:** Add an explicit safety KPI (`critical_miss_rate` / severity-weighted recall) capturing `RISK/URGENT -> UNKNOWN` alongside `false_safe`, and refine Spanish/French/other Latin-script language gating in `DialogueManager` so unsupported Latin scripts abstain honestly.
4. **Governance & evaluation traceability:** Embed `model_version` and `model_sha256` directly inside `evaluation/results.json` and `multi_suite_results.json`, wire `AiInferenceAdapter v2.0` into `deploy/parser_handler.py` if AWS Lambda consumers expect v2 envelopes, complete native-speaker dialect reviews (`PENDING_NATIVE_REVIEW`) and qualified clinical sign-off (`8/8 PENDING_CLINICAL_REVIEW`), and benchmark `IndicBERT`/`MuRIL`/`XLM-R` (`E3`/`E4`) with internet/wheel cache available.
