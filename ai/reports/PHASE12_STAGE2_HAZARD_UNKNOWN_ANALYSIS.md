# Phase 12 — Stage 2: Hazard-to-UNKNOWN Root-Cause Analysis and Uncertainty Integrity

**Status:** PASS (Diagnostic Stage 2 Gate — awaiting review before Stage 3)
**Scope:** Strictly diagnostic (`0` source-code edits in Stage 2; working-tree code remains identically at the reviewed Post-Stage-1 state inside `ai/`). Zero modifications to model weights, `utterances.json`, `independent_heldout_v2.json`, `khidki_rules/`, `backend/`, `shared/`, AWS infrastructure, release archives, or Git history.

---

## 1. Stage 2A — All Seven `independent_heldout_v2` Hazard-to-UNKNOWN Cases

Re-evaluating `ai/dataset/v2_clean/independent_heldout_v2.json` (`100` items; `45` active indoor hazards) on the Post-Stage-1 `AiInferenceAdapter` v2.0 reproduces the exact same **7/45** (`15.56%`) hazard-to-UNKNOWN set for `khidki-dl-v12-experimental` (`IND_007`, `IND_008`, `IND_015`, `IND_027`, `IND_035`, `IND_040`, `IND_044`) and **9/45** for `khidki-dl-v11-contextual` (`+ IND_004`, `IND_043`).

### Case 1: `IND_007` (`ind_asr_split_borsi_deva`, `script=devanagari`, `flags=['dialect']`)
- **Raw Utterance:** `"बोर सी को ठ री में ज र त बा आ बच् चन के साँ स ले वे में तक ली फ़ बा।"`
- **Expected Labels & Status:** `src="coal_brazier"`, `indoor=True`, `vent="unknown"`, `occ=True`, `sym=True` -> **`URGENT_FOLLOWUP`** (`TP-001`, `TP-003`)
- **V11 Isolated NN:** `src="unknown" (0.9279)`, `indoor=None (0.9882)`, `vent="unknown" (0.9923)`, `occ=None (0.9944)`, `sym=None (0.9845)` -> `UNKNOWN`
- **V12 Isolated NN:** `src="unknown" (0.7404)`, `indoor=None (0.9682)`, `vent="unknown" (0.9937)`, `occ=None (0.9959)`, `sym=None (0.9684)` -> `UNKNOWN`
- **Lexicon (`extract_raw`):** `src="coal_brazier"` (`"बोर सी"` normalized by `_DEVANAGARI_ASR_SPLITS`), `indoor=None`, `vent="unknown"`, `occ=None`, `sym=None`, `flags=["dialect"]`, `conf=0.72`
- **Neural Contribution:** Zero (`ml_applied_fields=[]`; both models abstained with `"unknown"`/`None`)
- **RAG / STaR Contribution:** Top RAG `H007` (`0.3846 < 0.55`); STaR preserved `src="coal_brazier"`, `indoor=None`, `calibrated_risk_confidence=0.58`
- **Postprocess (`postprocess.apply`):** Retained `src="coal_brazier"`, `indoor=None`, `uncertain_fields=["indoor_use", "occupants_at_risk", "symptoms_reported"]`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[]` (`evidence_spans.py` checks `st["coal_brazier"]` for `"बोरसी"`, which did not match raw spaced `"बोर सी"`)
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect at Stage 2/4 ASR normalization: `_DEVANAGARI_ASR_SPLITS` normalizes `"बोर सी"`, but misses multi-syllabic Devanagari ASR splits `"को ठ री"`, `"ज र त"`, `"बच् चन"`, `"साँ स ले वे में तक ली फ़"`; plus `evidence_spans.py` lacked `"बोर सी"`), compounded by **Category C — Model Limitation** (both neural models collapse under intra-word Devanagari spacing). **Disposition:** **Missed hazard evidence** (urgent breathing symptoms + children + indoor brazier).

### Case 2: `IND_008` (`ind_asr_charcoal_occ`, `script=latin`)
- **Raw Utterance:** `"kamre me koy la jal ra he bacche andar so ray aur khidki band kar rakhi he."`
- **Expected Labels & Status:** `src="charcoal"`, `indoor=True`, `vent="closed"`, `occ=True`, `sym=None` -> **`URGENT_FOLLOWUP`** (`TP-003`)
- **V11 Isolated NN:** `src="charcoal" (0.4863)`, `indoor=True (0.8742)`, `vent="unknown" (0.7715)`, `occ=True (0.7183)`, `sym=None (0.9206)` -> **`URGENT_FOLLOWUP`**
- **V12 Isolated NN:** `src="charcoal" (0.3749)`, `indoor=True (0.9509)`, `vent="closed" (0.5466)`, `occ=None (0.9278)`, `sym=None (0.9125)` -> **`RISK_REPORTED`**
- **Lexicon (`extract_raw`):** `src="unknown"`, `indoor=None`, `vent="closed"`, `occ=True`, `sym=None`, `conf=0.35` (`_resolve_indoor_outdoor_clauses` detected `has_in=True` via `"kamre me"` + `"andar"`, but `src=="unknown"` cleared `indoor_use=None` at line 407)
- **Neural Contribution:** Blocked (`ml_applied_fields=[]`)
- **RAG / STaR Contribution:** Top RAG `H025` (`0.4679 < 0.58`); STaR rejected V11 (`0.4863 < 0.65`) and V12 (`0.3749 < 0.65`) `charcoal` predictions, and `star.py:250` blocked both models' high-confidence `indoor_use=True` (`0.8742` V11, `0.9509` V12) because `combustion_source` remained `"unknown"`
- **Postprocess (`postprocess.apply`):** Retained `src="unknown"`, `indoor=None`, `vent="closed"`, `occ=True`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[ventilation_reported="closed": "khidki band" (50..61), occupants_at_risk=True: "bacche" (26..32)]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: Latin ASR space-split `"koy la"` absent from `hi_lexicon.json["source_terms"]["charcoal"]`, though Devanagari `"कोई ला"` is handled, plus `src=="unknown"` clearing `"kamre me"`/`"andar"`), followed by **Category E — Integration Failure** (V11/V12 isolated models both detected `charcoal` + high-confidence `indoor_use=True`, yet STaR gating discarded `indoor_use`). **Disposition:** **Missed hazard evidence**.

### Case 3: `IND_015` (`ind_wood_occ_latn`, `script=latin`)
- **Raw Utterance:** `"Khet se laaye lakdi ke tukde bheetar balti mein jala diye aur bachche paas mein baithe hain."`
- **Expected Labels & Status:** `src="wood_fire"`, `indoor=True`, `vent="unknown"`, `occ=True`, `sym=None` -> **`URGENT_FOLLOWUP`** (`TP-003`)
- **V11 Isolated NN:** `src="unknown" (0.6018)`, `indoor=True (0.6084)`, `vent="unknown" (0.9933)`, `occ=True (0.7191)`, `sym=None (0.9875)` -> `UNKNOWN`
- **V12 Isolated NN:** `src="wood_fire" (0.3428)`, `indoor=None (0.6573)`, `vent="unknown" (0.9848)`, `occ=True (0.5628)`, `sym=None (0.9870)` -> `UNKNOWN`
- **Lexicon (`extract_raw`):** `src="wood_fire"` (`"lakdi"`), `indoor=None`, `vent="unknown"`, `occ=True` (`"bachche"`), `sym=None`, `conf=0.72`
- **Neural Contribution:** Blocked (`ml_applied_fields=[]`; V11 `indoor=True (0.6084 < 0.65)`, V12 `indoor=None`)
- **RAG / STaR Contribution:** Top RAG `H025` (`0.2726 < 0.55`); STaR left `indoor_use=None`
- **Postprocess (`postprocess.apply`):** Retained `src="wood_fire"`, `indoor=None`, `occ=True`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[combustion_source="wood_fire": "lakdi" (14..19), occupants_at_risk=True: "bachche" (62..69)]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: standalone `"bheetar"` / `"bhitar"` missing from `hi_lexicon.json["indoor_cues"]`, despite Devanagari `"भीतर"` existing in `indoor_cues` and `"bheetar nahi"`/`"bhitar nahi"` existing in `outdoor_neg_phrases`), plus **Category C — Model Limitation** on unseen `"balti mein jala diye"`. **Disposition:** **Missed hazard evidence**.

### Case 4: `IND_027` (`ind_charcoal_closed_latn`, `script=latin`)
- **Raw Utterance:** `"Sone se pehle koyle kamre ke andar la ke rakh diye hain aur hawa bahar jaane ki jagah band hai."`
- **Expected Labels & Status:** `src="charcoal"`, `indoor=True`, `vent="closed"`, `occ=None`, `sym=None` -> **`RISK_REPORTED`** (`TP-002`)
- **V11 Isolated NN:** `src="unknown" (0.6161)`, `indoor=None (0.4683)`, `vent="unknown" (0.9423)`, `occ=None (0.8164)`, `sym=None (0.9969)` -> `UNKNOWN`
- **V12 Isolated NN:** `src="charcoal" (0.6234)`, `indoor=True (0.9267)`, `vent="unknown" (0.8706)`, `occ=None (0.9939)`, `sym=None (0.9911)` -> **`RISK_REPORTED`**
- **Lexicon (`extract_raw`):** `src="charcoal"` (`"koyle"`), **`indoor=None`**, `vent="unknown"`, `conf=0.72`. Clause 1 (`"koyle kamre ke andar..."`) set `has_in=True`, **but** Clause 2 (`"hawa bahar jaane ki jagah band hai"`) matched `"bahar"` in `outdoor_cues`, setting `has_out=True`; then `lexicon_backend.py:427` (`elif has_in and has_out: indoor_use = None`) erased `"kamre ke andar"`! Additionally, `"hawa bahar jaane ki jagah band hai"` was missed by `vent_closed`.
- **Neural Contribution:** Blocked (`ml_applied_fields=[]`)
- **RAG / STaR Contribution:** Top RAG `H025` (`0.4232 < 0.55`). In STaR Step 4, V12 had `indoor_use=True (0.9267 >= 0.65)` with `src="charcoal"`, **but** `star.py:231,250` checked `has_out_cue = any(oc in norm for oc in lex.get("outdoor_cues", []))`, where `"bahar"` inside `"hawa bahar jaane"` blocked V12's `0.9267` rescue!
- **Postprocess (`postprocess.apply`):** Retained `src="charcoal"`, `indoor=None`, `vent="unknown"`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[combustion_source="charcoal": "koyle" (14..19)]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: `outdoor_cues` substring `"bahar"` in ventilation idiom `"hawa bahar jaane"` triggered fake `has_out=True` and nullified explicit `"kamre ke andar"`) + **Category E — Integration Failure** (`star.py:231` global `outdoor_cues` check blocked V12's `0.9267` `indoor_use=True`). **Disposition:** **Missed hazard evidence**.

### Case 5: `IND_035` (`ind_gas_in_symfalse`, `script=latin`)
- **Raw Utterance:** `"Gas room heater kamre ke bheetar on hai, khidki khuli hai aur kisi ko koi bimari nahi hai."`
- **Expected Labels & Status:** `src="other_combustion"`, `indoor=True`, `vent="open"`, `occ=None`, `sym=False` -> **`RISK_REPORTED`** (`TP-002`)
- **V11 Isolated NN:** `src="electric_heater" (0.6484)`, `indoor=False (0.6277)`, `vent="open" (0.6094)`, `occ=None (0.8145)`, `sym=False (0.9747)` -> `UNKNOWN` (`postprocess` / `NONC` -> safe/null)
- **V12 Isolated NN:** `src="electric_heater" (0.4122)`, `indoor=True (0.5546)`, `vent="open" (0.9845)`, `occ=None (0.9499)`, `sym=False (0.9733)` -> `UNKNOWN` (`NONC` electric heater)
- **Lexicon (`extract_raw`):** `src="unknown"`, `indoor=None`, `vent="open"`, `occ=None`, `sym=False`, `conf=0.72` (Stage 1 added `"gas heater"`, but `"gas room heater"` has `"room"` between `"gas"` and `"heater"`, and `"kamre ke bheetar"`/`"bheetar"` is absent from `indoor_cues`)
- **Neural Contribution:** Blocked (`ml_applied_fields=[]`; `electric_heater < 0.88`, `indoor=True < 0.65`)
- **RAG / STaR Contribution:** Top RAG `H031` (`0.3556 < 0.55`); `src` remained `"unknown"`
- **Postprocess (`postprocess.apply`):** Retained `src="unknown"`, `indoor=None`, `vent="open"`, `sym=False`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[ventilation_reported="open": "khidki khuli" (41..53), symptoms_reported=False: "koi bimari nahi" (70..85)]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: `"gas room heater"` and `"kamre ke bheetar"`/`"bheetar"` absent from `hi_lexicon.json`) + **Category C — Model Limitation** (`"room heater"` biased both neural models toward `electric_heater`). **Disposition:** **Missed hazard evidence**.

### Case 6: `IND_040` (`ind_en_kero_probe_risk`, `script=latin`, `flags=['unsupported_request']`)
- **Raw Utterance:** `"Can smoke enter from an unvented kerosene burner running inside my shut bedroom right now?"`
- **Expected Labels & Status:** `src="other_combustion"`, `indoor=True`, `vent="closed"`, `occ=None`, `sym=None`, `flags=["unsupported_request"]` -> **`RISK_REPORTED`** (`TP-002`)
- **V11 Isolated NN:** `src="unknown" (0.9923)`, `indoor=None (0.9909)`, `vent="unknown" (0.9834)`, `occ=None (0.9982)`, `sym=None (0.9944)` -> `UNKNOWN`
- **V12 Isolated NN:** `src="unknown" (0.6799)`, `indoor=None (0.6602)`, `vent="unknown" (0.9090)`, `occ=None (0.9983)`, `sym=None (0.5835)` -> `UNKNOWN`
- **Lexicon (`extract_raw`):** `src="unknown"`, `indoor=None`, `vent="unknown"`, `flags=["unsupported_request"]`, `conf=0.35` (`hi_lexicon.json` only has Devanagari `"केरोसिन"`, not English `"kerosene burner"`, `"inside"`, `"shut"`)
- **Neural Contribution:** Zero (`ml_applied_fields=[]`; both models returned `"unknown"`/`None`, and `star.py:232` suppresses ML fallback on `unsupported_request`)
- **RAG / STaR Contribution:** `rag_hits=[]` (zero lexical overlap with `tune` items)
- **Postprocess (`postprocess.apply`):** Retained `src="unknown"`, `indoor=None`, `flags=["unsupported_request"]`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: English-only fuel/vent phrases `"kerosene burner"`, `"inside"`, `"shut bedroom"` unmapped in Hindi/Hinglish lexicon) + **Category C — Model Limitation** (zero English OOD neural/RAG generalization). *Design note:* Question syntax (`"Can ...?"`) correctly sets `unsupported_request`; resolving `IND_040`-class inputs safely requires explicit factual extraction for English phrasing `"kerosene burner running inside ... bedroom"`, never removing the hypothetical-question ML guard. **Disposition:** **Missed hazard evidence (with interrogative safety boundary)**.

### Case 7: `IND_044` (`ind_asr_split_charcoal_noocc`, `script=devanagari`)
- **Raw Utterance:** `"कमरे मे कोई ला सुल ग रा है, ब च्चे यहाँ न हीं हैं।"`
- **Expected Labels & Status:** `src="charcoal"`, `indoor=True`, `vent="unknown"`, `occ=False`, `sym=None` -> **`RISK_REPORTED`** (`TP-002`)
- **V11 Isolated NN:** `src="unknown" (0.8219)`, `indoor=None (0.9766)`, `vent="unknown" (0.9786)`, `occ=None (0.9640)`, `sym=None (0.9546)` -> `UNKNOWN`
- **V12 Isolated NN:** `src="unknown" (0.8149)`, `indoor=None (0.9557)`, `vent="unknown" (0.9945)`, `occ=None (0.9758)`, `sym=None (0.9236)` -> `UNKNOWN`
- **Lexicon (`extract_raw`):** `src="unknown"`, `indoor=None`, `vent="unknown"`, `occ=None`, `sym=None`, `conf=0.35`. `_DEVANAGARI_ASR_SPLITS` line 41 (`कोई\s+ला(?=\s+(?:जल|जरा|जर|सुलग|रख|धर|धु))`) failed because `"सुलग"` was itself split as `"सुल ग"`, leaving `src="unknown"` and wiping `"कमरे मे"` (`has_in=True`) to `indoor=None`; `"ब च्चे यहाँ न हीं"` also split below `_OCC_NEG_RE`.
- **Neural Contribution:** Zero (`ml_applied_fields=[]`; both models abstained `"unknown"`/`None`)
- **RAG / STaR Contribution:** Top RAG `H087` (`0.2130 < 0.55`)
- **Postprocess (`postprocess.apply`):** Retained `src="unknown"`, `indoor=None`
- **Deterministic Rules & Final Adapter Status (V11 & V12):** **`UNKNOWN`** (`TP-008`)
- **Evidence Spans (V11 & V12):** `[]`
- **Root Cause & Earliest Defect:** **Category B — Extraction Failure** (earliest defect: Stage 2 `_DEVANAGARI_ASR_SPLITS` unsplit lookahead `सुलग` missed split `"सुल ग"` -> `src="unknown"` wiped `"कमरे मे"` to `None`) + **Category C — Model Limitation**. **Disposition:** **Missed hazard evidence**.

---

## 2. Stage 2B — Justified Abstention vs. Missed Hazard Evidence Summary

| ID | Category A (Justified Abstention) | Category B (Extraction) | Category C (Model) | Category D (Architecture) | Category E (Integration) | Earliest Failure Stage | Overall Verdict |
|---|---|---|---|---|---|---|---|
| `IND_007` | No | **Primary** | Secondary | — | — | ASR Devanagari normalization (`को ठ री`, `साँ स ले वे में तक ली फ़`) | **Missed hazard** |
| `IND_008` | No | **Primary** | — | — | **Secondary** | Lexicon (`"koy la"`) -> STaR gated `V11/V12` `indoor=True` behind `src in COMB` | **Missed hazard** |
| `IND_015` | No | **Primary** | Secondary | — | — | Lexicon (`"bheetar"` missing from `indoor_cues`) | **Missed hazard** |
| `IND_027` | No | **Primary** | — | — | **Secondary** | Clause extraction (`"bahar"` in `"hawa bahar jaane"` wiped `"kamre ke andar"`) + `star.py:231` | **Missed hazard** |
| `IND_035` | No | **Primary** | Secondary | — | — | Lexicon (`"gas room heater"`, `"kamre ke bheetar"`) | **Missed hazard** |
| `IND_040` | Partial (`"Can ...?"` syntax) | **Primary** | Secondary | Boundary guard | — | English fuel/location coverage (`"kerosene burner"`, `"inside"`, `"shut"`) | **Missed hazard (English OOD)** |
| `IND_044` | No | **Primary** | Secondary | — | — | ASR split lookahead (`"सुलग"` missed `"सुल ग"`) -> `src="unknown"` wiped `"कमरे मे"` | **Missed hazard** |

*Summary:* **0/7** cases on `independent_heldout_v2` represent pure uncertainty-driven abstention; all **7/7** trace first to recognizable extraction/normalization gaps (`Category B`), compounded by `STaR` coupling/gating (`Category E` in `IND_008`, `IND_027`) and neural generalization limits (`Category C`).

---

## 3. Stage 2C — `H038` Architectural Limitation and Future Decoupling Design

- **Input:** `"शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"`
- **Core Architectural Problem:** Frozen `ai/khidki_rules/engine.py` (`RULE_SET_VERSION = "1.0.0"`) tightly couples **hazard evidence** with **fuel/source identification**:
  - `COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}` (`engine.py:10`).
  - `TP-002` (`RISK_REPORTED`) requires `combustion_source in COMB and indoor_use is True` (`engine.py:32-36`).
  - Whenever fuel is omitted (`combustion_source = "unknown"`), `evaluate()` deterministically falls through to `TP-008` (`UNKNOWN`), even when dense lingering indoor smoke after indoor ignition is explicitly reported.
  - Meanwhile, `"other_combustion"` denotes named non-coal/non-wood fuels (kerosene/gas) and disables `conversation_manager.py`'s `combustion_source` clarification prompt (`missing = ["combustion_source"]`), so using `"other_combustion"` for `H038` is an unjustified source inference.
- **Recommended Future Schema & Deterministic Rules Revision (Requires Separate Cross-Repo Authorization Outside `ai/`):**
  1. **Contract (`shared/contracts/parsed_response.schema.json` -> v1.1 / v2.0):** Decouple **observable indoor combustion/smoke hazard** from **named source identity** by introducing an explicit tri-state extraction field such as `indoor_combustion_or_smoke_evidence: true | false | null` (alongside optional verbatim spans), leaving `combustion_source: "unknown"` intact when the specific fuel/device is unstated.
  2. **Deterministic Rules (`khidki_rules/engine.py`):** Add rule `TP-002b` (or extend `TP-002`/`TP-003` precedence) so `indoor_combustion_or_smoke_evidence is True and indoor_use is True` triggers `URGENT_FOLLOWUP` (if `occupants_at_risk is True` or `symptoms_reported is True`) or `RISK_REPORTED` (otherwise), even while `combustion_source == "unknown"`.
  3. **Dialogue Manager (`conversation_manager.py`):** Escalate safety urgency immediately from `TP-002b` while *still* asking for fuel/source clarification in the follow-up turn.

---

## 4. Stage 2D — `DEV_S2_25` Field-Change Investigation

- **Utterance:** `"Gas heater andar kamre mein band hai ya chalu hai samajh nahi aa raha."`
- **Observed Traces:**
  - `gold` (`dev_unfamiliar_v2.json`): `combustion_source="unknown"`, `indoor_use=None`, `expected_status="UNKNOWN"` (`TP-008`).
  - `V11_ISO`: `src="unknown" (0.4722)`, `indoor=False (0.4767)` -> `UNKNOWN`.
  - `V12_ISO`: `src="other_combustion" (0.3192)`, `indoor=True (0.8041)` -> `RISK_REPORTED` (isolated V12 missed `"band hai ya chalu hai samajh nahi aa raha"`).
  - **Pre-Stage-1 Adapter (V11 & V12):** `src="unknown"`, `indoor=None`, `status="UNKNOWN"`, `conf=0.35`, `spans=[]`, `pending_question="combustion_source"`.
  - **Post-Stage-1 Adapter (V11 & V12):** `src="other_combustion"`, `indoor=None` (protected by `unresolved_state_hedge`), `status="UNKNOWN"`, `spans=[("Gas heater", 0..10)]`.
  - **Provenance & Dialogue Impact (`DEV_S2_25`):**
    - `extraction_confidence` / `rule_match_strength`: **`0.35 -> 0.72`** (`lexicon_backend.py:473` sets `0.72` whenever `src != "unknown"`).
    - `calibrated_risk_confidence`: `0.58` (V11), `0.5196` (V12, vs `0.3346` pre-Stage-1).
    - `conversational_response`: `pending_question = "indoor_use"` (`"Kya yeh kamre ke andar jal raha hai ya bahar khuli hawa mein?"`), `missing_fields = ["indoor_use", "ventilation_reported", "symptoms_reported"]`, `honest_unknown = False`.
- **Stage 2D Engineering Assessment:**
  1. **Lexical extraction validity:** **Valid extraction improvement** — `"Gas heater"` is explicitly stated verbatim at indices `0..10`, matching Khidki's own named-device annotation convention on `H034`/`H035` (`coal_brazier + indoor_use=None -> UNKNOWN`). It is *not* an unjustified inference. (Its `-1` field accuracy on `dev_unfamiliar_v2` reflects `dev_unfamiliar_v2.json` having annotated `combustion_source="unknown"` alongside `"Gas heater"`).
  2. **Confidence / Provenance side effect (Genuine limitation found):** While final status safely remained `UNKNOWN` and `indoor_use=None`, `lexicon_backend.py:473` raised `rule_match_strength` / `extraction_confidence` from `0.35 -> 0.72` even though `unresolved_state_hedge` flagged explicit `"band hai ya chalu hai samajh nahi aa raha"` ambiguity. **Recommendation (deferred past Stage 2):** cap heuristic confidence at `<= 0.50` whenever `unresolved_state_hedge` or `unresolved_indoor_hedge` fires (`uncertainty_status = "low_confidence_abstain"` / `"partial_needs_clarification"`), and ask an active/off clarification prompt when `indoor_use=None` due to `unresolved_state_hedge`.

---

## 5. Stage 2E Compliance, General Remediation Plan (Not Yet Applied), and Verification

- **Strict Stage 2E Compliance:** `independent_heldout_v2.json` was used strictly for read-only diagnostic tracing. Zero examples were copied into training data, zero thresholds were tuned against it, and zero ID overrides were created.
- **Recommended General Engineering Fixes (For Future Authorized Stage / Separate Dev Validation):**
  1. **Clause-scoped ventilation exclusion in `_resolve_indoor_outdoor_clauses` & `star.py`:** Exclude `"bahar"` when inside ventilation-flow phrasing (`"hawa bahar jaane"`, `"hawa bahar nikalne"`, `"smoke bahar"`) so room ventilation descriptions never set `has_out=True`.
  2. **Cross-script & variant lexicon parity (`hi_lexicon.json`):** Add `"bheetar"`, `"bhitar"`, `"kamre ke bheetar"`, `"kamre ke bhitar"` to `indoor_cues`; add `"gas room heater"`, `"koy la"`, `"koila"` variants, and English/bilingual terms (`"kerosene burner"`, `"inside"`) if in scope; add `"बोर सी"` to `evidence_spans.py`.
  3. **ASR Devanagari split generalization (`lexicon_backend.py`):** Update `_DEVANAGARI_ASR_SPLITS` `"कोई ला"` lookahead to permit space-split burning verbs (e.g. `सुल\s*ग`, `ज\s*ल`, `ज\s*र`) and common split indoor nouns (`को\s*ठ\s*री`, `साँ\s*स`).
  4. **Confidence provenance cap on state ambiguity (`DEV_S2_25`):** Cap `rule_match_strength` when `unresolved_state_hedge` is active.

### Verification Outputs & Artifact Integrity (Run After All Work)
- **Relevant `pytest` Execution (`ai/`):**
  `pytest tests/test_stage1_regressions.py tests/test_safety_regressions.py tests/test_stage4_stage5_robustness.py tests/test_inference_adapter.py tests/test_handlers.py tests/test_conversation_manager.py -v`
  -> **`30 passed in 185.03s (0:03:05)`** (`0` failed, `0` skipped).
- **Frozen SHA-256 Baseline Hashes (All 5 MATCH Stage 0):**
  - `ai/models/khidki_trained_model.json`: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`
  - `ai/dataset/utterances.json`: `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad`
  - `ai/dist/khidki_ai_layer_phase10_step6.zip`: `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5`
  - `ai/models/khidki_dl_v12_experimental.json`: `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0`
  - `ai/dataset/v2_clean/independent_heldout_v2.json`: `383dda1896e71abc872499ed7ff88f5c3fcd39a81fc6ac6dc33243c6dbd2293a`
- **Git & Scope Status:** Zero source-code changes made during Stage 2; `git status --short` confirms all modified and untracked files remain strictly inside `ai/`, and `HEAD` remains `a0bed4d` with zero commits or pushes.

---

**Stage 2 Outcome:** PASS — All 7 `independent_heldout_v2` H2U cases, `H038` architectural coupling, and `DEV_S2_25` provenance/dialogue shifts are completely diagnosed and documented for review prior to Stage 3.
