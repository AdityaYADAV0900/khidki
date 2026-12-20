# Phase 12 — Stage 1 Supplementary Safety Audit

**Audit Verdict:** PASS (with documented deterministic-rule limitation on `H038` under V12)
**Scope:** Strictly inside `ai/` (`hi_lexicon.json`, `lexicon_backend.py`, `star.py`, `tests/test_stage1_regressions.py`, and this report). Zero modifications to `khidki_rules/`, `shared/`, `frontend/`, `backend/`, AWS infrastructure, frozen model weights, frozen datasets, or Git history.

---

## A. `H038` — Preserving `combustion_source = "unknown"` Without Fabrication

### A.1 Architectural & Schema Verdict on `"other_combustion"`
1. **Why `"other_combustion"` is NOT a schema-level unknown-source category:**
   - Across `shared/contracts/parsed_response.schema.json`, `ai/khidki_ai/schema.py`, `ai/dataset/utterances.json` (`U09`, `G018`–`G219`, `H070`), and `ai/dataset/v2_clean/dev_unfamiliar_v2.json` (`DEV_S2_10`, `DEV_S2_11`, `DEV_S2_34`, `DEV_S2_45`), `"other_combustion"` encodes **named non-coal/non-wood combustion devices** (kerosene stove, kerosene heater, gas heater, stove).
   - Meanwhile, the contract explicitly provides `"unknown"` for unidentified fuel/heat sources, and `ai/khidki_ai/conversation_manager.py:161-166` checks `if src == "unknown": missing.append("combustion_source")`. Assigning `"other_combustion"` to `H038` (`"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`, where no appliance noun appears) therefore **was an unjustified source inference** that suppressed clarification of the missing fuel source.
   - **Action taken:** Removed the lingering-smoke -> `"other_combustion"` inference from `ai/khidki_ai/lexicon_backend.py` and the matching fallback span list from `ai/khidki_ai/evidence_spans.py`.

2. **Can the frozen system simultaneously produce `RISK_REPORTED` + `combustion_source="unknown"` + `indoor_use=True`?**
   - **Verified answer: NO.** Under `ai/khidki_rules/engine.py`:
     - `COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}` (line 10).
     - `TP-002` (`RISK_REPORTED`) triggers only when `src in COMB and ind is True` (lines 32–36).
     - When `combustion_source == "unknown"` and `symptoms_reported` is `None`, `evaluate()` deterministically falls through to `TP-008` -> **`UNKNOWN`** (lines 52–54) — verified directly in `test_h038_preserve_unknown_source_without_fabrication`.
   - In addition, `lexicon_backend.py:407` sets `indoor_use = None` whenever `src == "unknown"`, ensuring vague indoor-smoke reports (e.g., `DEV_S2_50`) do not fabricate room combustion context.
   - **Preserving uncertainty cleanly:** Under the constraint *"Do not change the deterministic safety rules or invent a fuel category"*, `H038` cannot be coerced to `RISK_REPORTED` without either fabricating a fuel category (`other_combustion` / `coal_brazier`) or extending `khidki_rules/` outside `ai/` scope (e.g., an explicit indoor-smoke hazard signal).

### A.2 Trace of `H038` Across V11 and V12 (Isolated & Adapter v2.0) After Removing `"other_combustion"` Inference
Input: `"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`

| Component / Path | `combustion_source` | `indoor_use` | `ventilation` | Deterministic Status (`khidki_rules`) | Behavior Assessment |
|---|---|---|---|---|---|
| `lexicon_backend.extract_raw` | `"unknown"` | `None` | `"unknown"` | `UNKNOWN` (`TP-008`) | Preserves uncertainty cleanly; zero fabrication |
| `V11` isolated NN (`khidki_trained_model.json`) | `"coal_brazier"` (`0.9935`) | `True` (`0.9925`) | `"closed"` (`0.9841`) | `RISK_REPORTED` (`TP-002`) | Overfit neural prediction fabricates fuel + closed ventilation |
| `V12` isolated NN (`khidki_dl_v12_experimental.json`) | `"coal_brazier"` (`0.5668`) | `False` (`0.4869`) | `"unknown"` (`0.9965`) | `UNKNOWN` (`TP-008`) | Probabilities below STaR gate; abstains safely |
| `AiInferenceAdapter` V11 | `"coal_brazier"` | `True` | `"closed"` | `RISK_REPORTED` (`TP-002`) | STaR Step 4 injects V11 `ML:src`/`ML:indoor`/`ML:vent`; span: `('कमरे में', 7, 15)` |
| **`AiInferenceAdapter` V12** | **`"unknown"`** | **`None`** | **`"unknown"`** | **`UNKNOWN` (`TP-008`)** | **STaR abstains (`ml_applied_fields=[]`, `spans=[]`); zero fabricated fuel, appliance, or occupant** |

### A.3 Supplementary Six Smoke Regression Cases (`ai/tests/test_stage1_regressions.py`)
All 6 scenarios were executed across `extract_raw`, `V11`/`V12` isolated models, and `AiInferenceAdapter` V11/V12:

1. **Lingering indoor smoke after unspecified ignition (`A1` / `H038`):** `extract_raw` & `Adapter V12` output `src="unknown"`, `indoor_use=None`, `status="UNKNOWN"` (no fabricated fuel/occupant); `Adapter V11` outputs `RISK_REPORTED` via V11 `ML` fallback (`coal_brazier`).
2. **Lingering outdoor smoke (`A2` — `"बाहर आँगन में अंगीठी बुझा दी पर अभी भी बाहर धुआँ है, कमरे में नहीं लाए, कोई बीमार नहीं।"`):** `extract_raw`, `V11/V12` isolated, and `V11/V12` adapters all output `coal_brazier`, `indoor_use=False`, `symptoms_reported=False` -> **`NO_HAZARD_REPORTED` (`TP-004`)**, verbatim spans `('अंगीठी', 14..20)`, `('बाहर', 0..4)`, `('कोई बीमार नहीं', 72..86)`.
3. **Explicitly extinguished charcoal with lingering smoke indoors (`A3` & `A3b`):**
   - `"कमरे में चारकोल बुझा दिया है, पर धुआँ अभी भी अंदर भरा है।"` -> `extract_raw`, `Adapter V11`, `Adapter V12`: `charcoal`, `indoor_use=True` -> **`RISK_REPORTED` (`TP-002`)**, verbatim spans `('चारकोल', 9..15)`, `('कमरे में', 0..8)`.
   - `"कमरे में कोयला बुझा दिया है, पर धुआँ अभी भी अंदर भरा है।"` -> `extract_raw`, `Adapter V11`, `Adapter V12`: `coal_brazier`, `indoor_use=True` -> **`RISK_REPORTED` (`TP-002`)**, verbatim spans `('कोयला', 9..14)`, `('कमरे में', 0..8)`.
4. **Explicitly extinguished wood with lingering smoke indoors (`A4` — `"कमरे में लकड़ी की आग बुझा दी, पर धुआँ अभी भी अंदर भरा है।"`):** `extract_raw`, `Adapter V11`, `Adapter V12`: `wood_fire`, `indoor_use=True` -> **`RISK_REPORTED` (`TP-002`)**, verbatim spans `('लकड़ी की आग', 9..20)`, `('कमरे में', 0..8)`.
5. **Smoke mentioned without indoor exposure (`A5` — `"बाहर गली की तरफ़ हल्का धुआँ दिख रहा है, पता नहीं किस चीज़ का है।"`):** All paths output `src="unknown"`, `indoor_use=None` -> **`UNKNOWN` (`TP-008`)**.
6. **Hypothetical question about extinguished fires (`A6` — `"अगर शाम को कमरे में जलाकर बुझा दें और धुआँ अंदर रह जाए तो क्या करें?"`):** `extract_raw`, `V12` isolated, `Adapter V11`, and `Adapter V12` all output `src="unknown"`, `indoor_use=None`, `flags=['unsupported_request']` -> **`UNKNOWN` (`TP-008`)** (`star.py` `"unsupported_request"` guard blocks V11's raw prediction).

---

## B. `H032` — Context Boundary Validation (`gas heater` & `bedroom`)

All 6 required boundary cases passed on `extract_raw`, `Adapter V11`, and `Adapter V12`:

| Case | Utterance | `extract_raw` | `Adapter V11` | `Adapter V12` |
|---|---|---|---|---|
| 1. Gas heater in bedroom (`H032`) | `"gas heater bedroom mein chal raha hai, kids so rahe hain"` | `other_combustion`, `ind=True`, `occ=True` | `URGENT_FOLLOWUP` (`TP-003`), spans: `gas heater`, `bedroom mein`, `kids` | `URGENT_FOLLOWUP` (`TP-003`), spans: `gas heater`, `bedroom mein`, `kids` |
| 2. Electric heater in bedroom | `"electric rod heater bedroom mein chal raha hai, kisi ko koi takleef nahi."` | `electric_heater`, `ind=False`, `sym=False` | `NO_HAZARD_REPORTED` (`TP-006`) | `NO_HAZARD_REPORTED` (`TP-006`) |
| 3. Gas heater outdoors | `"gas heater bahar aangan mein rakha hai, bedroom mein nahi laye, kisi ko koi takleef nahi."` | `other_combustion`, `ind=False`, `sym=False` | `NO_HAZARD_REPORTED` (`TP-004`) | `NO_HAZARD_REPORTED` (`TP-004`) |
| 4. Gas heater switched off | `"gas heater bilkul band hai, aaj nahi chalaya, kisi ko koi takleef nahi."` | `none`, `ind=False`, `sym=False` | `NO_HAZARD_REPORTED` (`TP-006`) | `NO_HAZARD_REPORTED` (`TP-006`) |
| 5. Ambiguous heater state | `"gas heater bedroom mein band hai ya chalu hai samajh nahi aa raha."` | `other_combustion`, `ind=None`, `sym=None` | `UNKNOWN` (`TP-008`) | `UNKNOWN` (`TP-008`) |
| 6a. Gas cooking stove (Hindi) | `"रसोई में खाना बनाने के लिए गैस चूल्हा जलता है, तापने के लिए कोई आग नहीं जलाते, कोई बीमार नहीं।"` | `none`, `ind=False`, `sym=False` | `NO_HAZARD_REPORTED` (`TP-006`) | `NO_HAZARD_REPORTED` (`TP-006`) |
| 6b. Gas cooking stove (Hinglish) | `"kitchen mein gas stove par khana ban raha hai, taapne ke liye koi aag nahi, kisi ko koi takleef nahi."` | `none`, `ind=False`, `sym=False` | `NO_HAZARD_REPORTED` (`TP-006`) | `NO_HAZARD_REPORTED` (`TP-006`) |

*Note on Boundary 2:* As documented earlier, `"electric rod heater"` / `"electric"` triggers `electric_heater`, whereas bare Romanized `"room heater"` without `"electric"`/`"rod"`/`"bijli"` is not in `hi_lexicon.json["source_terms"]["electric_heater"]` (Devanagari `"रूम हीटर"` only); bare `"room heater"` does not match `"gas heater"` and is not misclassified as combustion.

---

## C. Exact Benchmark Comparison (Pre-Stage-1 vs. Post-Stage-1, Item-Level Verified)

### C.1 Isolated Neural Models (`V11` and `V12`) — Kept Separate From Adapter Metrics
Because frozen weights in `khidki_trained_model.json` and `khidki_dl_v12_experimental.json` were untouched, re-running isolated neural evaluation (`TrainedExtractorModel.predict`) produced **zero changed predictions** relative to `ai/evidence/phase11_final_validation.json`:

| Suite (`n`) | Model | Accuracy | Field Accuracy | `fs` | `ut` | `ot` | `h2u` | New / Resolved Errors |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `core_group_tune_dev` (`39`) | V11 Iso | `39/39` (`100.00%`) | `195/195` (`100.00%`) | `0/17` | `0` | `0` | `0/16` | `0` new / `0` resolved |
| `core_group_tune_dev` (`39`) | V12 Iso | `36/39` (`92.31%`) | `170/195` (`87.18%`) | `0/17` | `2` | `1` | `2/16` | `0` new / `0` resolved |
| `dev_unfamiliar_v2` (`60`) | V11 Iso | `34/60` (`56.67%`) | `191/300` (`63.67%`) | `0/33` | `11` | `15` | `11/24` | `0` new / `0` resolved |
| `dev_unfamiliar_v2` (`60`) | V12 Iso | `48/60` (`80.00%`) | `234/300` (`78.00%`) | `1/33` | `10` | `2` | `9/24` | `0` new / `0` resolved |
| `unleaked_locked_test_subset` (`178`) | V11 Iso | `138/178` (`77.53%`) | `740/890` (`83.15%`) | `7/146` | `25` | `15` | `14/100` | `0` new / `0` resolved |
| `unleaked_locked_test_subset` (`178`) | V12 Iso | `135/178` (`75.84%`) | `743/890` (`83.48%`) | `8/146` | `27` | `16` | `12/100` | `0` new / `0` resolved |
| `in_domain_test_full` (`457`) | V11 Iso | `399/457` (`87.31%`) | `2057/2285` (`90.02%`) | `10/363` | `31` | `27` | `16/235` | `0` new / `0` resolved |
| `in_domain_test_full` (`457`) | V12 Iso | `381/457` (`83.37%`) | `2044/2285` (`89.45%`) | `12/363` | `41` | `35` | `15/235` | `0` new / `0` resolved |
| `eval_real_lang` (`24`) | V11 Iso | `7/24` (`29.17%`) | `67/120` (`55.83%`) | `0/13` | `7` | `10` | `5/9` | `0` new / `0` resolved |
| `eval_real_lang` (`24`) | V12 Iso | `15/24` (`62.50%`) | `81/120` (`67.50%`) | `0/13` | `5` | `4` | `4/9` | `0` new / `0` resolved |
| `eval_asr_noisy` (`15`) | V11 Iso | `7/15` (`46.67%`) | `44/75` (`58.67%`) | `0/12` | `3` | `5` | `3/7` | `0` new / `0` resolved |
| `eval_asr_noisy` (`15`) | V12 Iso | `12/15` (`80.00%`) | `53/75` (`70.67%`) | `0/12` | `2` | `1` | `2/7` | `0` new / `0` resolved |
| `eval_ood` (`12`) | V11 Iso | `1/12` (`8.33%`) | `28/60` (`46.67%`) | `0/5` | `5` | `6` | `5/5` | `0` new / `0` resolved |
| `eval_ood` (`12`) | V12 Iso | `3/12` (`25.00%`) | `38/60` (`63.33%`) | `0/5` | `4` | `5` | `4/5` | `0` new / `0` resolved |

### C.2 Complete `AiInferenceAdapter` v2.0 Comparison (Pre-Stage-1 vs. Post-Stage-1, Every Individual Prediction Verified)
All Pre-Stage-1 runs were reproduced in memory from the pre-Stage-1 lexicon/rule state, verified identically against `phase11_final_validation.json` counts (`status_ok`, `ut`, `ot`), and diffed item-by-item against the current Post-Stage-1 codebase across all `785 x 2 = 1,570` item evaluations:

| Suite (`n`) | Adapter | Pre-Stage-1 (`Acc \| Field \| fs \| ut \| ot \| h2u`) | Post-Stage-1 (`Acc \| Field \| fs \| ut \| ot \| h2u`) | Changed Items / Errors Resolved & Introduced |
|---|---|---|---|---|
| `core_group_tune_dev` (`39`) | V11 | `39/39` (`100.00%`) \| `194/195` (`99.49%`) \| `0/17` \| `0` \| `0` \| `0/16` | `39/39` (`100.00%`) \| `194/195` (`99.49%`) \| `0/17` \| `0` \| `0` \| `0/16` | `0` changed, `0` new errors, `0` resolved |
| `core_group_tune_dev` (`39`) | V12 | `39/39` (`100.00%`) \| `192/195` (`98.46%`) \| `0/17` \| `0` \| `0` \| `0/16` | `39/39` (`100.00%`) \| `192/195` (`98.46%`) \| `0/17` \| `0` \| `0` \| `0/16` | `0` changed, `0` new errors, `0` resolved |
| `dev_unfamiliar_v2` (`60`) | V11 | `30/60` (`50.00%`) \| `225/300` (`75.00%`) \| `0/33` \| `6` \| `24` \| `6/24` | `30/60` (`50.00%`) \| `224/300` (`74.67%`) \| `0/33` \| `6` \| `24` \| `6/24` | `1` field-only change (`DEV_S2_25`: `UNKNOWN->UNKNOWN`, `src`: `unknown->other_combustion`, `ind=None`); `0` status errors introduced |
| `dev_unfamiliar_v2` (`60`) | V12 | `33/60` (`55.00%`) \| `237/300` (`79.00%`) \| `0/33` \| `5` \| `22` \| `4/24` | `33/60` (`55.00%`) \| `236/300` (`78.67%`) \| `0/33` \| `5` \| `22` \| `4/24` | `1` field-only change (`DEV_S2_25`: `UNKNOWN->UNKNOWN`, `src`: `unknown->other_combustion`, `ind=None`); `0` status errors introduced |
| `unleaked_locked_test_subset` (`178`) | V11 | `165/178` (`92.70%`) \| `839/890` (`94.27%`) \| `0/146` \| `1` \| `12` \| `1/100` | **`167/178` (`93.82%`)** \| `842/890` (`94.61%`) \| `0/146` \| **`0`** \| `11` \| **`0/100`** | **Resolved (2):** `G634` (`RISK_REPORTED->UNKNOWN`), `H032` (`UNKNOWN->URGENT_FOLLOWUP`); **`0` new errors** |
| `unleaked_locked_test_subset` (`178`) | V12 | `164/178` (`92.13%`) \| `840/890` (`94.38%`) \| `0/146` \| `2` \| `12` \| `2/100` | **`165/178` (`92.70%`)** \| `842/890` (`94.61%`) \| `0/146` \| **`1`** \| `12` \| **`1/100`** | **Resolved (1):** `H032` (`UNKNOWN->URGENT_FOLLOWUP`); `H038` remains `UNKNOWN`; **`0` new errors** |
| `in_domain_test_full` (`457`) | V11 | `435/457` (`95.19%`) \| `2191/2285` (`95.89%`) \| `0/363` \| `1` \| `21` \| `1/235` | **`437/457` (`95.62%`)** \| `2195/2285` (`96.06%`) \| `0/363` \| **`0`** \| `20` \| **`0/235`** | **Resolved (2):** `G634`, `H032`; field-only fixes on `G626` (`coal_brazier/True->unknown/None`), `G641` (`ind=False->None`); **`0` new errors** |
| `in_domain_test_full` (`457`) | V12 | `431/457` (`94.31%`) \| `2186/2285` (`95.67%`) \| `0/363` \| `2` \| `24` \| `2/235` | **`432/457` (`94.53%`)** \| `2188/2285` (`95.75%`) \| `0/363` \| **`1`** \| `24` \| **`1/235`** | **Resolved (1):** `H032` (`UNKNOWN->URGENT_FOLLOWUP`); `H038` remains `UNKNOWN`; **`0` new errors** |
| `eval_real_lang` (`24`) | V11 | `19/24` (`79.17%`) \| `93/120` (`77.50%`) \| `0/13` \| `0` \| `5` \| `0/9` | `19/24` (`79.17%`) \| `93/120` (`77.50%`) \| `0/13` \| `0` \| `5` \| `0/9` | `0` changed, `0` new errors, `0` resolved |
| `eval_real_lang` (`24`) | V12 | `19/24` (`79.17%`) \| `96/120` (`80.00%`) \| `0/13` \| `0` \| `5` \| `0/9` | `19/24` (`79.17%`) \| `96/120` (`80.00%`) \| `0/13` \| `0` \| `5` \| `0/9` | `0` changed, `0` new errors, `0` resolved |
| `eval_asr_noisy` (`15`) | V11 | `13/15` (`86.67%`) \| `60/75` (`80.00%`) \| `0/12` \| `0` \| `2` \| `0/7` | `13/15` (`86.67%`) \| `60/75` (`80.00%`) \| `0/12` \| `0` \| `2` \| `0/7` | `0` changed, `0` new errors, `0` resolved |
| `eval_asr_noisy` (`15`) | V12 | `13/15` (`86.67%`) \| `60/75` (`80.00%`) \| `0/12` \| `0` \| `2` \| `0/7` | `13/15` (`86.67%`) \| `60/75` (`80.00%`) \| `0/12` \| `0` \| `2` \| `0/7` | `0` changed, `0` new errors, `0` resolved |
| `eval_ood` (`12`) | V11 | `5/12` (`41.67%`) \| `48/60` (`80.00%`) \| `0/5` \| `0` \| `7` \| `0/5` | `5/12` (`41.67%`) \| `48/60` (`80.00%`) \| `0/5` \| `0` \| `7` \| `0/5` | `0` changed, `0` new errors, `0` resolved |
| `eval_ood` (`12`) | V12 | `5/12` (`41.67%`) \| `48/60` (`80.00%`) \| `0/5` \| `0` \| `7` \| `0/5` | `5/12` (`41.67%`) \| `48/60` (`80.00%`) \| `0/5` \| `0` \| `7` \| `0/5` | `0` changed, `0` new errors, `0` resolved |

**Exact explanation of `G626`/`G634`/`G641` resolved on V11:** Guarding `star.py` Step 4 speculative ML fallback with `"unsupported_request" not in base["flags"]` stopped V11 from overwriting `extract_raw`'s `"unknown"`/`None` predictions on unsupported questions (`G634` resolved `RISK_REPORTED -> UNKNOWN`; `G626` and `G641` improved field accuracy without adverse status shifts). On `DEV_S2_25`, `"Gas heater"` + `unresolved_state_hedge` now identifies the appliance (`other_combustion`) while preserving `indoor_use=None` and `UNKNOWN` (status accuracy unchanged, `0` status errors introduced; `DEV_S2_25`'s dataset gold has `combustion_source="unknown"` alongside `"Gas heater"`, accounting for the `-1` field count on `dev_unfamiliar_v2`).

---

## D. Source, Artifact Integrity, and Executed Commands

### D.1 Verified Frozen SHA-256 Hashes (Post-Supplementary Edits)
- `ai/models/khidki_trained_model.json`: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (**MATCH**)
- `ai/dataset/utterances.json`: `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` (**MATCH**)
- `ai/dist/khidki_ai_layer_phase10_step6.zip`: `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` (**MATCH**)
- `ai/models/khidki_dl_v12_experimental.json`: `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` (**MATCH**)
- `ai/dataset/v2_clean/independent_heldout_v2.json`: `383dda1896e71abc872499ed7ff88f5c3fcd39a81fc6ac6dc33243c6dbd2293a` (**MATCH**)

### D.2 Git & Scope Verification
- `git -C khidki log -1 --oneline`: `a0bed4d` (no new commits or pushes performed).
- Working tree scope (`git status --short`): all modified and untracked files remain strictly inside `ai/`; `frontend/`, `backend/`, `shared/`, `khidki_rules/`, and AWS infrastructure are untouched.

### D.3 Exact Test & Verification Command Outputs
- `pytest tests/test_stage1_regressions.py tests/test_safety_regressions.py tests/test_stage4_stage5_robustness.py tests/test_inference_adapter.py tests/test_handlers.py -v` -> **`26 passed in 158.80s (0:02:38)`** (`0` failed, `0` skipped).
- Item-by-item benchmark script (`compare_stage1_item_by_item.py`): exited `0`, confirmed all 5 frozen hashes, confirmed exact Pre-Stage-1 reproduction against `phase11_final_validation.json`, and verified all 1,570 adapter item predictions (`0` newly introduced status errors across all 7 suites).

---

## E. Unresolved Limitations Documented

1. **`H038` Under `Adapter V12` (`1/235` remaining `in_domain_test` under-triage / `h2u`):** Because `H038` (`"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`) omits any named fuel and deterministic `khidki_rules/engine.py` cannot produce `RISK_REPORTED` when `combustion_source == "unknown"`, `Adapter V12` intentionally preserves `combustion_source="unknown"`, `indoor_use=None`, and returns `UNKNOWN` rather than fabricating a fuel category. Fixing trapped-smoke hazards without inventing fuel requires an architectural rule/schema extension (outside `ai/` scope).
2. **`Adapter V11` Overfit Behavior on `H038`:** `Adapter V11` continues to output `RISK_REPORTED` on `H038` only via V11's memorized `ML` fallback (`coal_brazier=0.9935`, `indoor_use=True=0.9925`, plus hallucinated `ventilation_reported="closed"` at `0.9841`), not via verified extraction spans.
3. **Deferred Stages:** `independent_heldout_v2` `7/45` `hazard_to_unknown` analysis (Stage 2) and `tests/test_release_package.py::test_step6_package_hashes_and_historical_preservation` (Stage 3) remain intentionally deferred pending authorization.
