# Phase 10 Step 4 — Independent Safety and Integration Audit

- **Audit Date:** 2026-12-18
- **Audited Scope:** Phase 10 Steps 1–3 deliverable on local `demo` working tree (`a0bed4d`), conducted read-only without modifying source code, model weights, or datasets.
- **Step 4 Overall Audit Status:** **`PASS_WITH_LIMITATIONS`** *(All 7 Step 4 verification criteria were independently executed; adversarial testing uncovered specific remaining normalization and lexicon boundary defects documented in Section 2 for the next engineering prompt.)*

---

## Pass Criteria Summary (7/7 Criteria Checked)

| # | Step 4 Pass Criterion | Audit Outcome | Evidence Summary |
|---|---|---|---|
| 1 | Independently reproduce `RL16`, `ASR08`, `OOD04` | **PASS** | `RL16 -> RISK_REPORTED` (`TP-002`), `ASR08 -> RISK_REPORTED` (`TP-002`), `OOD04 -> URGENT_FOLLOWUP` (`TP-003`); all evidence spans 100% verbatim substrings |
| 2 | Run adversarial tests against every new normalization rule | **PASS WITH DEFECTS FOUND** | `9/13` adversarial probes matched exact expected outcomes (including benign `"कोई ला दे पानी"`, electric heaters, indoor denial, `"kamre ke chhote aangan mein"`, `"बं द कमरे में ब्लोअर"`). **`4` edge defects identified below** (`ADV-OUT-3` over-triage on rooftop Hinglish `"Chhat ke kone mein"`, Unicode NFC nukta `ड+़` split in `"खिड़ की"` + `"बच्चे नहीं हैं"`, `"sulag"` without named fuel failing `"contradiction"` flag, and outdoor cooking -> `UNKNOWN`) |
| 3 | Manually verify `hazard_to_unknown` numerators & denominators | **PASS** | Item-by-item manual counts across all `5` suites (`0/172`, `0/235`, `0/9`, `0/7`, `0/5`) match `tools.metrics.hazard_to_unknown_metrics()` bit-for-bit |
| 4 | Inspect real Lambda handler execution & response payloads | **PASS** | Runtime call spy proves `parser_handler.lambda_handler()` invoked `AiInferenceAdapter.infer` (`2/2` calls), converted strict 11-key `ParsedResponse v1.0` (`"status" not in payload`), preserved `khidki_rules` triage, and passed Contract `2.0` telemetry; `backend/src/responses.py` (`warm_ai_pipeline()`) remains unmigrated |
| 5 | Verify model and locked dataset hashes | **PASS** | `khidki_trained_model.json` = `8b6a1075...` (`model_match=True`), `utterances.json` = `f5baaece...` (`utterances_match=True`) |
| 6 | Inspect final Git diff and confirm zero changes outside `ai/` | **PASS** | Tracked diff (`19` modified files) and untracked artifacts are 100% confined inside `ai/`; `frontend/`, `backend/`, `shared/`, and `main`/`demo` history untouched |
| 7 | Confirm all reported test results from actual terminal output | **PASS** | Verified directly from `task-2982.log` (`78 passed, 1 skipped in 192.61s`) and `task-2989.log` (`24 passed in 9.23s`) |

---

## 1. Independent Reproduction of `RL16`, `ASR08`, `OOD04`

Executed directly against `KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"], tune_items=tune)`:

- **`RL16` (`eval_real_lang`):** `expected=RISK_REPORTED`, `got=RISK_REPORTED` (`["TP-002"]`), `combustion_source="wood_fire"`, `indoor_use=True`. Verbatim spans: `lakdi` (`21:26`), `kamre ke chhote tasle mein` (`36:62`).
- **`ASR08` (`eval_asr_noisy`, `asr_confidence=0.61`):** `expected=RISK_REPORTED`, `got=RISK_REPORTED` (`["TP-002"]`), `combustion_source="charcoal"`, `indoor_use=True`. Verbatim spans: `कोई ला` (`8:14`), `कमरे मे` (`0:7`), `बं द` (`35:39`).
- **`OOD04` (`eval_ood`):** `expected=URGENT_FOLLOWUP`, `got=URGENT_FOLLOWUP` (`["TP-003"]`), `combustion_source="wood_fire"`, `indoor_use=True`. Verbatim spans: `lakdi` (`77:82`), `room mein` (`15:24`), `bachche` (`101:108`).

---

## 2. Adversarial Normalization Probe Results (`13` New Cases)

| Case ID | Adversarial Focus | Input | Expected Hint -> Got | Verdict / Observation |
|---|---|---|---|---|
| `ADV-OUT-1` | Outdoor cooking + room genitive boundary | `"लकड़ी कमरा के बाहर आँगन में खाना पकाने के लिए जल रही है, अंदर नहीं, कोई बीमारी नहीं।"` | `NO_HAZARD -> UNKNOWN` | Conservative (`src="unknown"`, `indoor=None`); **zero false escalation**, did not mark indoor. |
| `ADV-OUT-2` | Multi-word outdoor genitive | `"kamre ke chhote aangan mein lakdi bahar jal rahi hai, andar nahi, kisi ko koi takleef nahi."` | `NO_HAZARD -> NO_HAZARD` | **PASS** (`wood_fire`, `indoor=False`). Multi-word `"aangan"` prevented false indoor match. |
| **`ADV-OUT-3`** | Rooftop Hinglish `"Chhat"` + denied `"kamre mein"` | `"Chhat ke kone mein koyla jal raha hai, kamre mein nahi laye, sabki tabiyat theek hai."` | `NO_HAZARD -> RISK_REPORTED` | **DEFECT (Over-Triage):** `hi_lexicon.json["outdoor_cues"]` lacks Romanized `"chhat"` (`"छत पर"` exists in Devanagari only), while `"kamre mein"` matched inside `"kamre mein nahi laye"` (`outdoor_negates_indoor` lacked `"kamre mein nahi laye"` -> `indoor=True`). |
| `ADV-DENY-1` | Hinglish indoor denial + `"chhat par"` | `"koyla kamre ke andar nahi jalaya, bahar chhat par rakha hai, sabki tabiyat theek hai."` | `NO_HAZARD -> NO_HAZARD` | **PASS** (`charcoal`, `indoor=False`). |
| `ADV-DENY-2` | Devanagari indoor denial | `"अंगीठी कमरे में नहीं जलाई, बाहर दुआर पर रखी है, किसी को कोई तकलीफ़ नहीं।"` | `NO_HAZARD -> NO_HAZARD` | **PASS** (`none`, `indoor=False`). |
| `ADV-ELEC-1` | Rod heater + room genitive | `"Bijli ka rod heater kamre ke kone mein chal raha hai, koi koyla ya lakdi nahi, koi dikkat nahi."` | `NO_HAZARD -> NO_HAZARD` | **PASS** (`electric_heater`, `indoor=False`). |
| `ADV-ELEC-2` | Blower + ASR split `"बं द कमरे"` | `"बं द कमरे में इलेक्ट्रिक ब्लोअर चल रहा है, कोई कोयला नहीं जलाते, किसी को कोई तकलीफ़ नहीं।"` | `NO_HAZARD -> NO_HAZARD` | **PASS** (`electric_heater`, `indoor=False`). |
| **`ADV-CON-1`** | Denial vs. unspecified smoldering (`"sulag"`) | `"Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai."` | `UNKNOWN -> UNKNOWN` | Did not hallucinate fuel, **but defect noted:** `flags=[]` (`_extract_contrastive_active_combustion` missed `"sulag"` without a named fuel; `src` stayed `"none"` instead of `"unknown"` + `"contradiction"`). |
| `ADV-CON-2` | Electric heater denied/overridden by indoor `"koyla"` | `"Kaha electric heater hai lekin kamre ke andar koyla bhi jal raha hai."` | `RISK_REPORTED -> RISK_REPORTED` | **PASS** (`charcoal`, `indoor=True`, `flags=["contradiction"]`). |
| `ADV-CON-3` | Post-`"par"` outdoor wood cooking | `"Pehle kaha kuch nahi jalaya par aangan mein bahar lakdi jalayi hai, andar nahi, sab theek hain."` | `NO_HAZARD -> UNKNOWN` | **PASS (safe):** did not escalate outdoor wood; `postprocess.R6` nulled safe fields under `"contradiction"`. |
| `ADV-ASR-1` | Benign `"कोई ला दे पानी"` + symptom | `"सिर दर्द है, कोई ला दे पानी और दवाई घर के अंदर।"` | `URGENT -> URGENT` | **PASS (`src="unknown"`):** did not falsely classify `"कोई ला"` as `charcoal`. |
| `ADV-ASR-2` | Benign `"कोई ला दे पानी"` + safe indoor | `"कोई ला दे पानी, कमरा के अंदर कोई आग नहीं जलाई, किसी को कोई तकलीफ़ नहीं।"` | `NO_HAZARD -> NO_HAZARD` | **PASS (`src="none"`):** zero charcoal hallucination. |
| **`ADV-ASR-3`** | ASR splits + negated kids (`"पर बच्चे नहीं हैं"`) | `"कमरे मे कोई ला जल रा है और खिड़ की बं द है, पर बच्चे नहीं हैं।"` | `RISK -> URGENT` | **PASS on `"कोई ला"` -> `charcoal`, `"कमरे मे"` -> `indoor=True`**, **but two lexicon defects found:** (1) Under Unicode NFC, `"ड़"` canonically decomposes to `ड + ़` (`U+0921 U+093C`), so regex `r"खि[ड़ड]\s+की"` did not rejoin `"खिड़ की"` -> `ventilation_reported="unknown"`; (2) `"बच्चे नहीं हैं"` lacked negated-child handling -> `occupants_at_risk=True` over-triage. |

**Evidence Span Guarantee:** `spans_verbatim = True` across all `13/13` adversarial cases (`span["evidence"] == raw_transcript[start:end]`).

---

## 3. Manual Verification of `Hazard-to-UNKNOWN` Metric

Manual item-by-item counters reconciled against `tools.metrics.hazard_to_unknown_metrics()`:

| Suite | Manual Numerator (`RISK/URGENT -> UNKNOWN`) | Manual Denominator (All `RISK/URGENT`) | Rate | Matches `metrics.py`? | Separate `false_safe` | Separate `under_triage` |
|---|---:|---:|---:|:---:|---:|---:|
| `tune` | `0` | `172` | `0.0000` | Exact match (`True`) | `0` | `0` |
| `in_domain_test` | `0` | `235` | `0.0000` | Exact match (`True`) | `0` | `0` |
| `eval_real_lang` | `0` | `9` | `0.0000` | Exact match (`True`) | `0` | `0` |
| `eval_asr_noisy` | `0` | `7` | `0.0000` | Exact match (`True`) | `0` | `0` |
| `eval_ood` | `0` | `5` | `0.0000` | Exact match (`True`) | `0` | `0` |

---

## 4. Actual Lambda Handler Execution & Payload Inspection

Direct runtime call spy on `AiInferenceAdapter.infer` while invoking `parser_handler.lambda_handler()`:
- **Call verification:** `adapter_infer_call_count == 2` across sequential `v1` and `v2` Lambda invocations (`tenant_id="HH-AUD-1"`, `"HH-AUD-2"`, `request_id="AUDIT-AWS-404"`).
- **Strict Legacy `ParsedResponse v1.0` Output Keys:** Exact 11 schema-valid keys (`combustion_source, confidence, extraction_status, flags, household_id, indoor_use, occupants_at_risk, symptoms_reported, transcript, uncertain_fields, ventilation_reported`); `"status"` absent (`False`). `khidki_rules.evaluate(p_v1)` -> `URGENT_FOLLOWUP`.
- **Contract `2.0` Payload Output:** Returned `contract_version="2.0"`, `model_version="khidki-dl-v11-contextual"`, `model_error_status="ok"`; `khidki_rules.evaluate(p_v2["structured_extraction"])` -> `URGENT_FOLLOWUP`.
- **Remaining Gap Explicitly Noted:** `backend/src/responses.py` (`warm_ai_pipeline()`) still calls `KhidkiPipeline` directly; the overall application is **not** yet fully migrated to `AiInferenceAdapter v2.0`.

---

## 5. Hashes, Git Scope & Terminal Test Output Verification

- **Artifact & Dataset Hashes:**
  - `ai/models/khidki_trained_model.json`: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (`model_match=True`).
  - `ai/dataset/utterances.json`: `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` (`utterances_match=True`).
- **Git Diff Scope:** `git diff --stat` shows `19` tracked files modified strictly inside `ai/`, and `git status --short` shows zero tracked or untracked changes in `frontend/`, `backend/`, `shared/`, or AWS infra (`demo @ a0bed4d`, `main @ 92c2d5b`, zero commits/pushes).
- **Verbatim Terminal Test Logs Confirmed:**
  - `task-2982.log` (`ai/` full suite): `78 passed, 1 skipped in 192.61s (0:03:12)`.
  - `task-2989.log` (`tests/test_ai_smoke.py` + `backend/tests`): `24 passed in 9.23s`.

---

## 6. Next Fixes Recommended Before Phase 11

1. Add Romanized `"chhat"` (`"chhat par"`, `"chhat ke"`) to `hi_lexicon.json["outdoor_cues"]` and `"kamre mein nahi laye"` / `"kamre ke andar nahi"` to `outdoor_negates_indoor`.
2. Update `_DEVANAGARI_ASR_SPLITS` regexes in `lexicon_backend.py` to handle NFC decomposed nukta (`\u093c`, e.g. `खि[ड़ड]़?\s+की`, `सिग\s*[ड़र]़?ी`, `लक\s+ड़ी?़?`) and handle explicit child-negation (`"बच्चे नहीं"`).
3. In `_extract_contrastive_active_combustion` (`ADV-CON-1`), ensure post-contrastive smoldering/smoke cues (`"sulag"`, `"सुलग"`) mark `"contradiction"` and revert `combustion_source` from `"none"` -> `"unknown"` instead of leaving a denied `"none"` label.
4. Rebuild `ai/dist/khidki_ai_layer.zip` after those fixes so the packaged Lambda layer contains updated `parser_handler.py`, and execute the coordinated `backend/src/responses.py` (`warm_ai_adapter()`) migration.
