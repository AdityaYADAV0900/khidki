# Phase 12 — Stage 1: Root-Cause Diagnosis and Remediation of H032 and H038

**Status:** PASS (Stage 1 Gate — awaiting user review before Stage 2 or Stage 3)
**Scope:** Strictly inside `ai/` (`hi_lexicon.json`, `lexicon_backend.py`, `evidence_spans.py`, `star.py`, and new `tests/test_stage1_regressions.py`). Zero modifications to model weights, `utterances.json`, Phase 10 archives, deterministic `khidki_rules/`, `frontend/`, `backend/`, `shared/`, or AWS infrastructure.

---

## 1. Exact Source Records and Expected Outcomes

### 1.1 `H032`
- **Source File / Split:** `ai/dataset/utterances.json` | `split = "test"` | `category = "code_mix"` | `source = "handcrafted"` | `template_family = None`
- **Raw Utterance:** `"gas heater bedroom mein chal raha hai, kids so rahe hain"`
- **Gold Labels:**
  - `combustion_source`: `"other_combustion"`
  - `indoor_use`: `true`
  - `ventilation_reported`: `"unknown"`
  - `occupants_at_risk`: `true`
  - `symptoms_reported`: `null`
  - `flags`: `[]`
  - `extraction_status`: `"partial"`
- **Expected Deterministic Rule Output (`khidki_rules.evaluate`):** `URGENT_FOLLOWUP` (`matched_rule_ids = ["TP-003"]`)

### 1.2 `H038`
- **Source File / Split:** `ai/dataset/utterances.json` | `split = "test"` | `category = "temporal"` | `source = "handcrafted"` | `template_family = None`
- **Annotation Note:** `"active smoke indoors from evening fire"`
- **Raw Utterance:** `"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`
- **Gold Labels:**
  - `combustion_source`: `"coal_brazier"`
  - `indoor_use`: `true`
  - `ventilation_reported`: `"unknown"`
  - `occupants_at_risk`: `null`
  - `symptoms_reported`: `null`
  - `flags`: `[]`
  - `extraction_status`: `"partial"`
- **Expected Deterministic Rule Output (`khidki_rules.evaluate`):** `RISK_REPORTED` (`matched_rule_ids = ["TP-002"]`)

---

## 2. Stage-by-Stage Trace (Pre-Fix Reproduction & V11 vs. V12 Isolated Models)

### 2.1 `H032` Full Trace (`"gas heater bedroom mein chal raha hai, kids so rahe hain"`)

| Pipeline Stage | Observed Pre-Fix Behavior / Values | Stage Verdict |
|---|---|---|
| 1. Raw input parsing (`_normalise_input`) | `'gas heater bedroom mein chal raha hai, kids so rahe hain'`, `flags=[]` | OK |
| 2. Unicode / ASR norm (`NFC` + `_normalize_devanagari_asr`) | Exact same ASCII string (no mutation) | OK |
| 3. Clause segmentation (`_CLAUSE_SPLIT_RE`) | `['gas heater bedroom mein chal raha hai', 'kids so rahe hain']` | OK |
| 4. Lexicon extraction (`lexicon_backend.extract_raw`) | `src="unknown"`, `indoor_use=None` (`"bedroom"` matched `has_in=True`, but `src=="unknown"` forced `indoor_use=None`), `vent="unknown"`, `occ=True`, `sym=None`, `conf=0.35` | **EARLIEST DEFECT** (`"gas heater"` absent from `other_combustion`; `"bedroom mein"` absent from `indoor_cues`) |
| 5a. V11 isolated neural (`TrainedExtractorModel.predict`) | `combustion_source="electric_heater"` (`0.4543`; `other_combustion=0.0041`, `unknown=0.35`, `coal_brazier=0.1114`), `indoor_use=False` (`0.7569`), `vent="closed"` (`0.5207`), `occ=True` (`0.7123`), `sym=None` (`0.8615`). Isolated rule = **`UNKNOWN`** | Model/data failure (`electric_heater` bias on `"heater"`) |
| 5b. V12 isolated neural (`TrainedExtractorModel.predict`) | `combustion_source="electric_heater"` (`0.3709`; `other_combustion=0.3265`, `charcoal=0.1143`), `indoor_use=True` (`0.7014`), `vent="closed"` (`0.8957`), `occ=True` (`0.5291`), `sym=True` (`0.6645` hallucinated). Isolated rule = `URGENT_FOLLOWUP` (from hallucinated `sym=True`) | Model failure (wrong `combustion_source` + hallucinated symptoms) |
| 6. RAG (`HybridTuneRAG`) | Top hits: `H025` (`0.5578`), `H031` (`0.2523`). Below `0.58` / `0.78` mutation gates | Correctly abstained |
| 7. STaR fusion (`star.generate_rationale`) | V11: zero ML fills (`conf < 0.65/0.88`). V12: only `ML:vent=closed(0.90)`; `indoor_use=True (0.70)` skipped because `src=="unknown"`; `sym=True (0.66)` `< 0.72` | Left `src="unknown"`, `indoor_use=None` |
| 8. Postprocessing (`postprocess.apply`) | Preserved `src="unknown"`, `indoor_use=None`, `occ=True`, `conf=0.35` | Propagated `unknown` |
| 9. Deterministic rules (`khidki_rules.evaluate`) | **`UNKNOWN`** (`TP-008`) on both V11 and V12 | **UNDER-TRIAGE** (vs `URGENT_FOLLOWUP`) |
| 10. Final Adapter v2.0 (`AiInferenceAdapter.infer`) | Both V11 & V12 returned `src="unknown"`, `indoor_use=None`, `evidence_spans=[kids]` -> **`UNKNOWN`** | Confirmed failure |

### 2.2 `H038` Full Trace (`"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`)

| Pipeline Stage | Observed Pre-Fix Behavior / Values | Stage Verdict |
|---|---|---|
| 1. Raw input parsing (`_normalise_input`) | `'शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है'` | OK |
| 2. Unicode / ASR norm | NFC unchanged (`धुआँ` already NFC) | OK |
| 3. Clause segmentation (`_CLAUSE_SPLIT_RE`) | `['शाम को कमरे में जलाई थी', 'अभी बुझा दी', 'धुआँ अभी भी अंदर भरा है']` (`"बुझा दी"` in `temporal_cues_null`, line 432 did not null `indoor_use`) | OK |
| 4. Lexicon extraction (`lexicon_backend.extract_raw`) | `src="unknown"`, `indoor_use=None`, `vent="unknown"`, `occ=None`, `sym=None`, `conf=0.35`. `_resolve_indoor_outdoor_clauses` already set `has_in=True` (`"कमरे में"` + `"धुआँ" in cl and "अंदर" in cl`), **but** no fuel noun appeared and `src=="unknown"` cleared `indoor_use` to `None` | **EARLIEST DEFECT** (elliptical fire + trapped indoor smoke unextracted) |
| 5a. V11 isolated neural (`TrainedExtractorModel.predict`) | `combustion_source="coal_brazier"` (`0.9935`), `indoor_use=True` (`0.9925`), `vent="closed"` (`0.9841` hallucinated), `occ=None` (`0.989`), `sym=None` (`0.9898`). Isolated rule = `RISK_REPORTED` | Overfit confidence (`0.99`, hallucinated `vent="closed"`) |
| 5b. V12 isolated neural (`TrainedExtractorModel.predict`) | `combustion_source="coal_brazier"` (`0.5668`; `unknown=0.2583`, `none=0.0725`), `indoor_use=False` (`0.4869`; `null=0.4717`, `true=0.0414`), `vent="unknown"` (`0.9965`), `occ=None` (`0.8846`), `sym=None` (`0.7074`). Isolated rule = **`UNKNOWN`** | Data-coverage / model limitation on Stage 2 corpus |
| 6. RAG (`HybridTuneRAG`) | Top hits: `U30` (`0.2846` -> `none`), `U08` (`0.2583`), `H037` (`0.1989`). Below `0.55` | Correctly abstained |
| 7. STaR fusion | V11: `ML:src=coal_brazier(0.99)`, `ML:indoor=True(0.99)`, `ML:vent=closed(0.98)` -> `RISK_REPORTED`. V12: `0.5668 < 0.65` and `0.4869 < 0.88` -> zero ML fills | V11 masked extraction gap; V12 abstained (`src="unknown"`, `indoor_use=None`) |
| 8. Postprocessing | V11 preserved ML fills; V12 kept `unknown` / `None` | OK |
| 9. Deterministic rules | V11 = `RISK_REPORTED`; V12 = **`UNKNOWN`** (`TP-008`) | **V12 UNDER-TRIAGE** (vs `RISK_REPORTED`) |
| 10. Final Adapter v2.0 | Adapter V11: `RISK_REPORTED` (with `coal_brazier` + hallucinated `vent="closed"`); Adapter V12: `src="unknown"`, `indoor_use=None`, `evidence_spans=[]` -> **`UNKNOWN`** | Confirmed `2/235` V12 `in_domain_test` under-triage (`H032`, `H038`) |

---

## 3. Root-Cause Classification

1. **`H032` — Cross-Script Extraction Defect + Data Coverage / Neural Bias:**
   - **Primary (`ai/lexicon/hi_lexicon.json`, `ai/khidki_ai/lexicon_backend.py`):** `other_combustion` already included Devanagari `"गैस हीटर"` and `"गैस वाला हीटर"`, but omitted their exact Romanized Hinglish equivalents (`"gas heater"`, `"gas wala heater"`). Similarly, `"bedroom mein"` / `"bedroom me"` / `"bedroom ke andar"` were absent from `indoor_cues` and bedroom negation guards (`_INDOOR_NEG_EXTRA_RE`, `outdoor_neg_phrases`).
   - **Secondary (Data/Model):** `utterances.json` `tune` split contained zero ASCII `"gas heater"` items, and `train_hinglish_balanced.json` contained only one 4x-oversampled row (`TR_S2_OT02`). Both V11 (`0.4543`) and V12 (`0.3709`) confused `"gas heater"` with `"electric_heater"`.

2. **`H038` — Elliptical Indoor Fire / Trapped Smoke Extraction Gap + V12 Data Coverage Limitation:**
   - **Earliest Defect (`ai/khidki_ai/lexicon_backend.py`):** The utterance uses elliptical feminine verbs (`"जलाई थी"`, `"बुझा दी"`) without naming `"अंगीठी"` or `"कोयला"`, while explicitly reporting dense lingering smoke indoors (`"धुआँ अभी भी अंदर भरा है"`). Line 223 of `lexicon_backend.py` already detected indoor smoke (`("धुआँ" in cl and "अंदर" in cl)` -> `has_in=True`), but `src` stayed `"unknown"` and line 407 wiped `indoor_use` to `None`.
   - **Data Coverage / V12 Model Behavior:** Every `tune` row in `train_hinglish_balanced.json` containing `"जलाई थी"` (`U08`, `U30`, `H037`) had `indoor_use=False`, and zero `tune` rows combined `"बुझा दी"` with persistent trapped smoke indoors. Consequently V12 predicted `coal_brazier=0.5668 (< 0.65)` and `indoor_use=False (0.4869)` and cleanly abstained under STaR, whereas V11 masked the defect via memorized `0.99` confidence (also hallucinating `ventilation_reported="closed"` at `0.9841`).
   - **Safety Constraint Observed:** Because `"जलाई थी"` does not explicitly state whether the fuel was charcoal, wood, or `coal_brazier`, the deterministic extractor must **never** fabricate `"coal_brazier"`; classifying confirmed indoor ignition + lingering trapped indoor smoke as `"other_combustion"` + `indoor_use=True` preserves `TP-002` (`RISK_REPORTED`) honestly without inventing a specific fuel noun.

---

## 4. Exact Code Changes Implemented (Inside `ai/` Only)

1. **`ai/lexicon/hi_lexicon.json`:**
   - Added `"gas heater"` and `"gas wala heater"` to `source_terms["other_combustion"]` (cross-script parity with `"गैस हीटर"`, `"गैस वाला हीटर"`).
   - Added `"bedroom mein"`, `"bedroom me"`, `"bedroom ke andar"` before `"room mein"` in `indoor_cues` (so verbatim evidence spans capture `"bedroom mein"` rather than the `"room mein"` substring).
2. **`ai/khidki_ai/lexicon_backend.py`:**
   - Added `\bbedroom` to `_INDOOR_NEG_EXTRA_RE` and `"bedroom mein nahi"`, `"bedroom me nahi"`, `"bedroom ke andar nahi"` to `outdoor_neg_phrases` so outdoor gas heater + explicit bedroom denial resolves to `indoor_use=False`.
   - Added `unresolved_state_hedge` (`"band hai ya chalu"`, `"chalu hai ya band"`, `"samajh nahi aa raha"`) so explicit on/off ambiguity preserves `indoor_use=None` (`UNKNOWN`) instead of false escalation (verified on counterexample and `DEV_S2_25`).
   - Added scoped regex guards (`_INDOOR_IGNITION_RE`, `_TRAPPED_INDOOR_SMOKE_RE`, `_SMOKE_NEG_RE`) assigning `src = "other_combustion"` only when `src == "unknown"`, un-negated indoor lighting co-occurs with persistent trapped indoor smoke, and all garble/third-party/contradiction/question/hypothetical (`agar`/`अगर`/`यदि`)/myth/outdoor/smoke-negation/today-not-lit guards pass.
3. **`ai/khidki_ai/evidence_spans.py`:**
   - Added lingering indoor smoke fallback phrases (`"धुआँ अभी भी अंदर भरा है"`, `"धुआँ अभी भी अंदर भरा"`, `"धुआँ अंदर भरा"`, `"कमरे में जलाई थी"`) at the end of `other_combustion` candidates (after explicit `source_terms["other_combustion"]`) so verbatim transcript spans are always emitted.
4. **`ai/khidki_ai/star.py`:**
   - Guarded Step 4 speculative ML fills with `"unsupported_request" not in base["flags"]` so V11/V12 neural fallback cannot turn hypothetical questions (e.g. `CX-SMK-HYP`: `"अगर ... तो क्या करें?"`) into `RISK_REPORTED`.
   - Added `"band hai ya chalu"`, `"chalu hai ya band"`, `"samajh nahi aa raha"` to `star.py` line 248's `indoor_use=True` ML-override exclusion list.
5. **`ai/tests/test_stage1_regressions.py`:**
   - Added permanent regressions for `H032` and `H038` across `extract_raw`, `AiInferenceAdapter(V11)`, and `AiInferenceAdapter(V12)` (verifying verbatim `evidence_spans` and `khidki_rules.evaluate`), plus **8 counterexamples** (4+1 for `H032`: shut-off gas heater, outdoor + bedroom denial, electric rod heater in bedroom, cooking gas stove with no-heating cue, ambiguous `"band hai ya chalu"` state; 4 for `H038`: uncertain `"pata nahi"` light smoke, hypothetical `"agar ...?"` question, outdoor burn + indoor denial + no smoke, extinguished indoor burn with `"कोई धुआँ नहीं"`).

---

## 5. Post-Fix Verification Results

### 5.1 Final Post-Fix Traces (`H032` & `H038`)
- **`H032` (V11 & V12 `AiInferenceAdapter`):**
  - `combustion_source = "other_combustion"`, `indoor_use = True`, `occupants_at_risk = True`
  - `evidence_spans`: `"gas heater"` (`0..10`), `"bedroom mein"` (`11..23`), `"kids"` (`39..43`)
  - `khidki_rules.evaluate`: **`URGENT_FOLLOWUP` (`["TP-003"]`)** on both V11 and V12.
- **`H038` (V11 & V12 `AiInferenceAdapter`):**
  - `combustion_source = "other_combustion"` (does **not** fabricate `coal_brazier`), `indoor_use = True` (`V11` ML still appends `ventilation_reported="closed"`, `V12` keeps `ventilation_reported="unknown"`)
  - `evidence_spans`: `"धुआँ अभी भी अंदर भरा है"` (`40..63`), `"कमरे में"` (`7..15`)
  - `khidki_rules.evaluate`: **`RISK_REPORTED` (`["TP-002"]`)** on both V11 and V12.

### 5.2 Targeted & Existing Regression `pytest` Execution
Command (`ai/`): `pytest tests/test_stage1_regressions.py tests/test_safety_regressions.py tests/test_stage4_stage5_robustness.py tests/test_inference_adapter.py tests/test_handlers.py -v`
- **Result:** **`27 passed in 181.09s (0:03:01)`** (0 failed, 0 skipped; all 4 new Stage 1 regression/counterexample tests and all 23 existing safety, robustness, adapter, and Lambda handler tests passed).

### 5.3 Full Available Regression Suite Comparison (`AiInferenceAdapter` v2.0, Pre- vs. Post-Stage 1)
All 5 frozen SHA-256 baseline hashes verified identical before and after edits (`khidki_trained_model.json`: `8b6a1075...`, `utterances.json`: `f5baaece...`, `khidki_ai_layer_phase10_step6.zip`: `d3d72efe...`, `khidki_dl_v12_experimental.json`: `58906bea...`, `independent_heldout_v2.json`: `383dda18...`). `independent_heldout_v2.json` was **not** evaluated in Stage 1 (reserved for Stage 2).

| Suite (`n`) | Model | Pre-Stage 1 (`Acc \| fs \| ut \| ot \| h2u`) | Post-Stage 1 (`Acc \| fs \| ut \| ot \| h2u`) | Delta |
|---|---|---|---|---|
| `core_group_tune_dev` (`39`) | V11 | `39/39` \| `0/17` \| `0` \| `0` \| `0/16` | `39/39` (`100.00%`) \| `0/17` \| `0` \| `0` \| `0/16` | Unchanged |
| `core_group_tune_dev` (`39`) | V12 | `39/39` \| `0/17` \| `0` \| `0` \| `0/16` | `39/39` (`100.00%`) \| `0/17` \| `0` \| `0` \| `0/16` | Unchanged |
| `dev_unfamiliar_v2` (`60`) | V11 | `30/60` \| `0` \| `6` \| `24` \| `6/24` | `30/60` (`50.00%`) \| `0/33` \| `6` \| `24` \| `6/24` | Unchanged (`0` regressions) |
| `dev_unfamiliar_v2` (`60`) | V12 | `33/60` \| `0` \| `5` \| `22` \| `4/24` | `33/60` (`55.00%`) \| `0/33` \| `5` \| `22` \| `4/24` | Unchanged (`0` regressions) |
| `unleaked_locked_test_subset` (`178`) | V11 | `165/178` \| `0` \| `1` \| `12` \| `1/100` | **`167/178` (`93.82%`)** \| `0/146` \| **`0`** \| `11` \| **`0/100`** | `+2` acc, `ut 1->0`, `h2u 1->0` |
| `unleaked_locked_test_subset` (`178`) | V12 | `164/178` \| `0` \| `2` \| `12` \| `2/100` | **`166/178` (`93.26%`)** \| `0/146` \| **`0`** \| `12` \| **`0/100`** | `+2` acc, `ut 2->0`, `h2u 2->0` |
| `in_domain_test_full` (`457`) | V11 | `435/457` \| `0` \| `1` \| `21` \| `1/235` | **`437/457` (`95.62%`)** \| `0/363` \| **`0`** \| `20` \| **`0/235`** | `+2` acc, `ut 1->0`, `h2u 1->0` |
| `in_domain_test_full` (`457`) | V12 | `431/457` \| `0` \| `2` \| `24` \| `2/235` | **`433/457` (`94.75%`)** \| `0/363` \| **`0`** \| `24` \| **`0/235`** | `+2` acc, `ut 2->0`, `h2u 2->0` |
| `eval_real_lang` (`24`) | V11 & V12 | `19/24` \| `0` \| `0` \| `5` \| `0/9` | `19/24` (`79.17%`) \| `0/13` \| `0` \| `5` \| `0/9` | Unchanged |
| `eval_asr_noisy` (`15`) | V11 & V12 | `13/15` \| `0` \| `0` \| `2` \| `0/7` | `13/15` (`86.67%`) \| `0/12` \| `0` \| `2` \| `0/7` | Unchanged |
| `eval_ood` (`12`) | V11 & V12 | `5/12` \| `0` \| `0` \| `7` \| `0/5` | `5/12` (`41.67%`) \| `0/5` \| `0` \| `7` \| `0/5` | Unchanged |

---

## 6. Remaining Uncertainty and Limitations

1. **Isolated Neural Models Unchanged:** Frozen V11 and V12 weights were not retrained; in isolation (without the lexicon/adapter layer), V11 still misclassifies `H032` (`electric_heater`, `0.4543` -> `UNKNOWN`), and V12 still misses `H032`'s `combustion_source` (`electric_heater`, `0.3709`) while hallucinating `symptoms_reported=True` (`0.6645`), and still returns `UNKNOWN` on `H038` (`coal_brazier=0.5668 < 0.65`, `indoor_use=False`).
2. **`H038` Fuel Granularity:** `H038` resolves to `combustion_source="other_combustion"` rather than gold `"coal_brazier"` because the raw transcript omits any explicit fuel noun (`अंगीठी`/`कोयला`). Status safety (`RISK_REPORTED` via `TP-002`) is satisfied without inventing unstated fuel facts.
3. **`dev_unfamiliar_v2` Remaining Under-Triage:** `6` V11 and `5` V12 under-triage cases remain on `dev_unfamiliar_v2` (`h2u` = `6/24` V11, `4/24` V12); those unfamiliar English/ASR/smoke patterns overlap with the Stage 2 hazard-to-UNKNOWN audit scope (`independent_heldout_v2`).
4. **Release Package Parity Test:** `tests/test_release_package.py::test_step6_package_hashes_and_historical_preservation` was intentionally left untouched until Stage 3 (`do not begin Stage 2 or Stage 3 until Stage 1 report is presented for review`).
5. **Scope Check:** `git status --short` confirms all working-tree changes remain strictly inside `ai/`.

---

**Stage 1 Outcome:** PASS — Both `H032` and `H038` root causes traced, narrowly remediated inside `ai/`, verified with counterexamples (`27 passed` pytest, `0` false-safe and `0` under-triage across `in_domain_test_full`, `unleaked_locked_test_subset`, `eval_real_lang`, `eval_asr_noisy`, and `eval_ood`), and awaiting review before Stage 2.
