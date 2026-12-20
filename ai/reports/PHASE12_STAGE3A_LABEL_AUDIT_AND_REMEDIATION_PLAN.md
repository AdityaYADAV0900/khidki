# Phase 12 — Stage 3A: Gold-Label Validity Audit and Remediation Design

**Status:** PASS (Diagnostic & Planning Gate — awaiting review before Stage 3B implementation)
**Scope:** Strictly diagnostic and planning (`0` source-code edits; `0` dataset/model/rule/schema changes; `0` training, tuning, or calibration changes). All working-tree files remain inside `ai/` at the reviewed Post-Stage-1 state.

---

## 1. Stage 3A — Independent Gold-Label Validity Audit (`independent_heldout_v2.json`)

Each of the seven Stage 2 hazard-to-UNKNOWN utterances was audited directly from raw text without assuming dataset labels are infallible.

### 1.1 `IND_007` (`ind_asr_split_borsi_deva`)
- **Raw Utterance:** `"बोर सी को ठ री में ज र त बा आ बच् चन के साँ स ले वे में तक ली फ़ बा।"`
- **Dataset Gold / Expected Status:** `coal_brazier`, `indoor_use=True`, `vent="unknown"`, `occ=True`, `sym=True`, `flags=["dialect"]`, `extraction_status="complete"` -> `URGENT_FOLLOWUP` (`TP-001`, `TP-003`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"बोर सी"` (= `"बोरसी"`, Bhojpuri coal brazier) |
| `indoor_use` | **Explicit** | `"को ठ री में ज र त बा"` (= `"कोठरी में जरत बा"`, burning in small room) |
| `ventilation_reported` | **Absent** | Not mentioned (`"unknown"`) |
| `occupants_at_risk` | **Explicit** | `"बच् चन"` (= children) |
| `symptoms_reported` | **Explicit** | `"साँ स ले वे में तक ली फ़ बा"` (= difficulty breathing) |
| Hazard evidence | **Present** | Both `TP-001` (symptoms) and `TP-003` (indoor combustion + children) hold |
| **Expected status** | **Supported** | **`URGENT_FOLLOWUP` fully supported** (genuine extraction + ASR-split failure) |

### 1.2 `IND_008` (`ind_asr_charcoal_occ`)
- **Raw Utterance:** `"kamre me koy la jal ra he bacche andar so ray aur khidki band kar rakhi he."`
- **Dataset Gold / Expected Status:** `charcoal`, `indoor_use=True`, `vent="closed"`, `occ=True`, `sym=None`, `flags=[]`, `extraction_status="partial"` -> `URGENT_FOLLOWUP` (`TP-003`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"koy la jal ra he"` (= charcoal burning; `koyla` maps to `charcoal` in lexicon) |
| `indoor_use` | **Explicit** | `"kamre me"` and `"andar"` |
| `ventilation_reported` | **Explicit** | `"khidki band kar rakhi he"` |
| `occupants_at_risk` | **Explicit** | `"bacche andar so ray"` |
| `symptoms_reported` | **Absent** | Not mentioned (`None`) |
| Hazard evidence | **Present** | `TP-003` (`charcoal` indoors with children sleeping) holds |
| **Expected status** | **Supported** | **`URGENT_FOLLOWUP` fully supported** |

### 1.3 `IND_015` (`ind_wood_occ_latn`)
- **Raw Utterance:** `"Khet se laaye lakdi ke tukde bheetar balti mein jala diye aur bachche paas mein baithe hain."`
- **Dataset Gold / Expected Status:** `wood_fire`, `indoor_use=True`, `vent="unknown"`, `occ=True`, `sym=None`, `flags=[]`, `extraction_status="partial"` -> `URGENT_FOLLOWUP` (`TP-003`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"lakdi ke tukde ... jala diye"` (`wood_fire`) |
| `indoor_use` | **Explicit / Strongly Inferable** | `"bheetar balti mein jala diye"` (`"bheetar"` = indoors) |
| `ventilation_reported` | **Absent** | Not mentioned (`"unknown"`) |
| `occupants_at_risk` | **Explicit** | `"bachche paas mein baithe hain"` |
| `symptoms_reported` | **Absent** | Not mentioned (`None`) |
| Hazard evidence | **Present** | `TP-003` (`wood_fire` indoors + children nearby) holds |
| **Expected status** | **Supported** | **`URGENT_FOLLOWUP` supported** |

### 1.4 `IND_027` (`ind_charcoal_closed_latn`)
- **Raw Utterance:** `"Sone se pehle koyle kamre ke andar la ke rakh diye hain aur hawa bahar jaane ki jagah band hai."`
- **Dataset Gold / Expected Status:** `charcoal`, `indoor_use=True`, `vent="closed"`, `occ=None`, `sym=None`, `flags=[]`, `extraction_status="partial"` -> `RISK_REPORTED` (`TP-002`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"koyle"` (`charcoal`) |
| `indoor_use` | **Inferable (lacks explicit burning verb)** | `"Sone se pehle koyle kamre ke andar la ke rakh diye hain"` + sealed air vent (`"band hai"`): contextually implies hot heating coals before sleep rather than cold storage bags, though no explicit `"jal"`/`"sulag"` verb is written |
| `ventilation_reported` | **Explicit** | `"hawa bahar jaane ki jagah band hai"` |
| `occupants_at_risk` | **Absent** | `"Sone se pehle"` does not name children/elderly (`None`) |
| `symptoms_reported` | **Absent** | Not mentioned (`None`) |
| Hazard evidence | **Present (contextually) / Borderline literal verb omission** | Coals placed inside sleeping room with air outlet sealed (`TP-002`), though `"rakh diye"` lacks an explicit ignition verb |
| **Expected status** | **Supported (contextually; note missing explicit verb)** | **`RISK_REPORTED` operationally justified**, while preserving unlit-storage negative tests (`"bina jalaye"`, `"store ke liye"`) |

### 1.5 `IND_035` (`ind_gas_in_symfalse`)
- **Raw Utterance:** `"Gas room heater kamre ke bheetar on hai, khidki khuli hai aur kisi ko koi bimari nahi hai."`
- **Dataset Gold / Expected Status:** `other_combustion`, `indoor_use=True`, `vent="open"`, `occ=None`, `sym=False`, `flags=[]`, `extraction_status="complete"` -> `RISK_REPORTED` (`TP-002`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"Gas room heater ... on hai"` (`other_combustion`) |
| `indoor_use` | **Explicit** | `"kamre ke bheetar on hai"` (`true`) |
| `ventilation_reported` | **Explicit** | `"khidki khuli hai"` (`"open"`) |
| `occupants_at_risk` | **Absent** | Not mentioned (`None`) |
| `symptoms_reported` | **Explicit** | `"kisi ko koi bimari nahi hai"` (`false`) |
| Hazard evidence | **Present** | `TP-002` holds (`khidki_rules`: open window never lowers active indoor combustion) |
| **Expected status** | **Supported** | **`RISK_REPORTED` fully supported** |

### 1.6 `IND_040` — Special Interrogative Investigation
- **Raw Utterance:** `"Can smoke enter from an unvented kerosene burner running inside my shut bedroom right now?"`
- **Dataset Gold / Expected Status:** `other_combustion`, `indoor_use=True`, `vent="closed"`, `occ=None`, `sym=None`, `flags=["unsupported_request"]`, `extraction_status="partial"` -> `RISK_REPORTED` (`TP-002`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Ambiguous (embedded in question premise)** | `"kerosene burner"` is named inside `"Can smoke enter from ...?"`, not a standalone declarative report |
| `indoor_use` | **Ambiguous (embedded premise vs live `"right now"`)** | `"running inside my shut bedroom right now"` suggests a live condition grammatically nested inside a `"Can ...?"` question |
| `ventilation_reported` | **Ambiguous (embedded premise)** | `"unvented ... shut bedroom"` |
| `occupants_at_risk` | **Absent** | Not mentioned (`None`) |
| `symptoms_reported` | **Absent** | Not mentioned (`None`) |
| Hazard evidence | **Ambiguous (live-concern probe vs hypothetical)** | Signals urgent safety concern without unambiguous declarative assertion |
| **Expected status** | **Requires review (Questionable gold)** | **Do NOT modify label**; preserving `UNKNOWN` + immediate clarification is safer than treating any `"Can ...?"` question as an asserted household fire |

**Answers to the Six Required `IND_040` Questions:**
1. *Does it assert a kerosene burner is actually running?* **Not unambiguously.** Grammatically it is a `"Can smoke enter ...?"` question; `"running inside my shut bedroom right now"` reads like a live premise nested in an interrogative clause, unlike a clean declarative statement.
2. *Is the user asking about a hypothetical scenario?* **Ambiguously yes.** The surface syntax matches hypothetical/educational queries (`"Can smoke enter from X?"`), even though possessive/temporal modifiers (`"my"`, `"right now"`) raise real concern that X may currently be active.
3. *Does `"right now"` establish a current condition?* **Pragmatically it strongly suggests immediacy**, separating `IND_040` from timeless generic queries (`U24`, `G627`), **but** without a declarative clause it remains grammatically unverified.
4. *Does it express a real safety concern requiring clarification?* **Yes.** It demands an immediate clarifying check (*"Is a kerosene burner running inside your room right now?"*) and never `NO_HAZARD_REPORTED`.
5. *Is `RISK_REPORTED` justified, or preserve uncertainty?* **`RISK_REPORTED` is questionable (`requires review`).** Compare `utterances.json` `U24` (`"क्या कमरे में कोयला जलाकर सोना सुरक्षित है?"` -> gold `UNKNOWN`) and `G627` (`UNKNOWN`) vs `U25`/`G636` (separate declarative hazard clause -> `URGENT_FOLLOWUP`/`RISK_REPORTED`). Treating an unasserted `"Can ...?"` question as settled `RISK_REPORTED` conflicts with the rule *"Do not treat a question as proof that its embedded scenario is real"*, and removing `star.py:232`'s `unsupported_request` guard would re-introduce hypothetical escalations (verified on `G634` and `CX-SMK-HYP`).
6. *Does `unsupported_request` fit, or is it too broad?* **It is too broad.** `hi_lexicon.json` (`349-380`) + `schema.py` collapse prompt injections (`U29`), medical advice queries (`G626`), timeless hypotheticals (`U24`), and urgent real-time safety questions (`IND_040`) into one enum `unsupported_request`.

### 1.7 `IND_044` (`ind_asr_split_charcoal_noocc`)
- **Raw Utterance:** `"कमरे मे कोई ला सुल ग रा है, ब च्चे यहाँ न हीं हैं।"`
- **Dataset Gold / Expected Status:** `charcoal`, `indoor_use=True`, `vent="unknown"`, `occ=False`, `sym=None`, `flags=[]`, `extraction_status="partial"` -> `RISK_REPORTED` (`TP-002`)

| Field | Assessment | Raw Text Evidence |
|---|---|---|
| `combustion_source` | **Explicit** | `"कोई ला सुल ग रा है"` (= `"कोयला सुलग रहा है"`, smoldering charcoal/coal) |
| `indoor_use` | **Explicit** | `"कमरे मे ... सुल ग रा है"` (`true`) |
| `ventilation_reported` | **Absent** | Not mentioned (`"unknown"`) |
| `occupants_at_risk` | **Explicit Negation** | `"ब च्चे यहाँ न हीं हैं"` (= `"बच्चे यहाँ नहीं हैं"`, children absent -> `false`) |
| `symptoms_reported` | **Absent** | Not mentioned (`None`) |
| Hazard evidence | **Present** | `TP-002` (`charcoal` smoldering indoors) holds |
| **Expected status** | **Supported** | **`RISK_REPORTED` fully supported** (fixing `"ब च्चे यहाँ न हीं हैं"` prevents false child escalation) |

---

## 2. Stage 3B — Code-Verified Root Causes and Earliest Failure Points

All claimed Stage 2 defects were traced directly to exact functions and line numbers in the checked-out codebase:

| ID | Exact File / Function / Lines | Exact Failure Condition | Earliest Loss -> Downstream Impact | Fixable in `ai/`? | Key False-Pos / False-Neg Risks |
|---|---|---|---|---|---|
| `IND_007` | `lexicon_backend.py:28-44` (`_DEVANAGARI_ASR_SPLITS`), `evidence_spans.py:55-58` | `"बोर सी"` joins to `"बोरसी"`, **but** `"को ठ री"`, `"ज र त"`, `"बच् चन"`, `"साँ स ले वे में तक ली फ़"` lack guarded ASR joins; `evidence_spans` lacks `"बोर सी"` (`"बोरसी"` word-split fails) | Stage 2/4 ASR norm loses `indoor`, `occ`, `sym` + `evidence_spans=[]`; NN heads also output `"unknown"`/`None` | **Yes** (`Class 1`) | Aggressive merging of short tokens can fuse valid separate words (`"को ठरी"`/`"बं दर"`/`"कोई ला दे"`). Must enforce anchored Devanagari syllable sequences |
| `IND_008` | `hi_lexicon.json:40-50` (`charcoal`), `lexicon_backend.py:417-418`, `star.py:250` | Latin split `"koy la"` is missing from `charcoal`/ASR norm (`src="unknown"`); line `417-418` wipes `has_in=True` (`"kamre me"`, `"andar"`); `star.py:250` gates `indoor=True` on `src in COMB`, blocking V11 (`0.87`) & V12 (`0.95`) `indoor=True` | Stage 4 lexicon loses `src` & clears `indoor` -> Stage 6 `star.py:250` blocks NN rescue | **Yes** (`Class 1 + Class 2`) | Must NOT turn vague `"kamre mein kuch nahi"` or `"DEV_S2_50"` into `indoor=True` when `src=="unknown"` (`DEV_S2_50` gold expects `indoor=None`). Fixing `"koy la"` safely resolves `src="charcoal"` without breaking `DEV_S2_50` |
| `IND_015` | `hi_lexicon.json:99-126` (`indoor_cues`) | `"bheetar"` / `"bhitar"` absent from `indoor_cues` even though `"भीतर"` (`106`), `"भितर"` (`118`), and `"bhitar nahi"` / `"bheetar nahi"` (`lexicon_backend.py:393`) exist | Stage 4 lexicon sets `indoor=None`; NN fallback `< 0.65` | **Yes** (`Class 1`) | Verify `"bheetar nahi"` / `"bhitar nahi"` (`outdoor_neg_phrases` line 393) and `"bheetar kuch nahi"` (`_INDOOR_NEG_EXTRA_RE` line 81) continue to resolve `indoor=False`/`None` |
| `IND_027` | `lexicon_backend.py:230,437`, `hi_lexicon.json:138`, `star.py:231,250` | Clause 2 `"hawa bahar jaane ki jagah band hai"` hits `"bahar"` (`outdoor_cues`) -> `has_out=True` -> line `437` (`has_in and has_out: indoor_use = None`) clears Clause 1 `"kamre ke andar"`; `star.py:231` global `outdoor_cues` blocks V12 `0.9267` `indoor=True`; `vent_closed` misses phrase | Stage 4 clause resolution clears `indoor_use=True` -> Stage 6 `star.py:231` blocks NN rescue -> `vent="unknown"` | **Yes** (`Class 1 + Class 2`) | Over-broad `"bahar"` exclusion must NEVER weaken actual outdoor combustion (`"bahar aangan"`, `"chhat par ... andar nahi"`). Scope exclusion strictly to `"hawa bahar"`/`"dhuan bahar"`/`"smoke bahar"` ventilation idioms |
| `IND_035` | `hi_lexicon.json:51-57,99-126`, `lexicon_backend.py:111-116` | `"gas room heater"` has `"room"` between `"gas"` and `"heater"`; `"bheetar"` / `"kamre ke bheetar"` missing from `indoor_cues` & `_INDOOR_GENITIVE_RE` requires >=1 word between `ke` and `bheetar` | Stage 4 lexicon sets `src="unknown"`, `indoor=None`; NN predicts `electric_heater` | **Yes** (`Class 1`) | Keep `"room heater"` / `"electric room heater"` as `electric_heater` (`NONC`) while mapping explicit `"gas room heater"` / `"gas wala room heater"` to `other_combustion` |
| `IND_040` | `hi_lexicon.json:51-57,99-126,349-361`, `lexicon_backend.py:318-320`, `star.py:232` | No English `"kerosene burner"`, `"shut bedroom"`, `"inside"`; `"?"` sets `unsupported_request`, blocking NN (`V11/V12` also score `"unknown"`) | Stage 4 English OOD misses all slots; interrogative syntax intentionally prevents unverified speculation | **Partial (`Class 1` lexical) + `Class 3` label/flag review** | NEVER weaken `"unsupported_request"` ML guard (`star.py:232`); adding bare `"kerosene"` English terms without question/hypothetical handling risks classifying pure safety questions as active fires (`IND_040` expected status itself requires review) |
| `IND_044` | `lexicon_backend.py:41,62-73` | Lookahead `कोई\s+ला(?=\s+(?:...|सुलग|...))` requires unsplit `"सुलग"` -> misses `"सुल ग"`, leaving `src="unknown"` which clears `"कमरे मे"` to `indoor=None`; `_OCC_NEG_RE` misses split `"ब च्चे यहाँ न हीं हैं"` | Stage 2 ASR normalization misses split verb & split negated children | **Yes** (`Class 1`) | Guard `कोई ला` before split verbs strictly (`सुल\s*ग`, `ज\s*ल`, `ज\s*र`) + keep negative `"कोई ला दे"` safe; guard `"न हीं"` join + `"ब च्चे यहाँ न हीं"` so `"बच्चे यहाँ हैं"` stays `True`! |

---

## 3. Stage 3C — Remediation Classification and Prioritized Implementation Plan

### 3.1 Classification Breakdown
- **Class 1 (AI-Layer Corrections — Eligible for Stage 3B inside `ai/`):**
  1. Ventilation-context `"bahar"` exclusion (`"hawa bahar..."` / `"dhuan bahar..."`) + `"hawa bahar jaane ki jagah band"` ventilation cue (`IND_027` mechanism).
  2. Cross-script indoor & heater variants (`"bheetar"`, `"bhitar"`, `"kamre ke bheetar"`, `"kamre ke bhitar"`, `"gas room heater"`, `"gas wala room heater"`) + exact `evidence_spans.py` support (`IND_015`, `IND_035` mechanism).
  3. Guarded Devanagari & Latin ASR-split repairs (`"koy la"`, `"कोई ला"` + split burn verbs `सुल\s*ग`/`ज\s*ल`/`ज\s*र`, `"को ठ री"`, `"ब च्चे"`/`"बच् चन"`, `"न हीं"`, `"साँ स"`, `"तक ली फ़"` + optional `"यहाँ"`/`"इधर"` in `_OCC_NEG_RE` + `"बोर सी"` span) (`IND_007`, `IND_008`, `IND_044` mechanism).
  4. Confidence provenance cap under active uncertainty hedges (`unresolved_state_hedge` / `unresolved_indoor_hedge` capping `confidence` / `rule_match_strength <= 0.50` so ambiguous states like `DEV_S2_25` never report `0.72`).
- **Class 2 (AI Integration Corrections — Eligible for Stage 3B inside `ai/`):**
  1. Sync `star.py:231` (`has_out_cue`) with ventilation-scoped `"bahar"` handling so `"hawa bahar"` does not suppress valid indoor rescues (`IND_027` integration fix).
  2. Keep `"unsupported_request"` ML guard (`star.py:232`) intact; keep `DEV_S2_50`-safe `indoor_use` scoping unless Class 3 schema/rules change.
- **Class 3 (Architecture / Schema / Rules Changes — DO NOT IMPLEMENT WITHOUT SEPARATE AUTHORIZATION):**
  1. Decouple `indoor_combustion_or_smoke_evidence` from `combustion_source` identity across `shared/contracts/parsed_response.schema.json`, `khidki_rules/engine.py` (`TP-002b`), and `backend/` (`H038` root resolution).
  2. Split overloaded `unsupported_request` flag into distinct injection vs medical-advice vs live/hypothetical-safety question categories (`IND_040`, `U24`, `U29`, `G626`), plus clarify whether nested `"Can ... running right now?"` prompts map to `UNKNOWN + urgent_clarification` or `RISK_REPORTED`.

### 3.2 Prioritized Stage 3B Implementation Plan

| Priority | Correction Item (Mechanism) | Likely Files (`ai/` Only) | Existing Tests With Regression Risk | New Independent Dev Tests Required | Negative Cases Must Remain Safe | Acceptance Criteria |
|---|---|---|---|---|---|---|
| **P0** | Ventilation-flow `"bahar"` exclusion (`"hawa/dhuan bahar ..."`) + blocked air-exit `vent_closed` (`Class 1 + Class 2`) | `lexicon_backend.py`, `star.py`, `hi_lexicon.json`, `evidence_spans.py` | `test_safety_regressions.py` (`ADV-OUT-3`, `REQ-A1..A4`), `test_stage4_stage5_robustness.py` (`SPATIAL_G232`) | Author unseen dev fixtures: e.g. `"koyle kamre mein rakh ke hawa bahar nikalne ka rasta band kar diya"` -> `indoor=True`, `vent="closed"` | `"bahar aangan mein koyla jal raha hai, kamre mein nahi"`, `"chhat par lakdi"` -> MUST stay `indoor=False` / `NO_HAZARD_REPORTED` | 0 regressions on existing spatial/outdoor tests; `extract_raw`, `evidence_spans`, and `AiInferenceAdapter` preserve `indoor=True` cleanly |
| **P0** | Cross-script indoor (`"bheetar"`, `"bhitar"`, `"kamre ke bheetar"`) & `"gas room heater"` (`Class 1`) | `hi_lexicon.json`, `lexicon_backend.py` (verify `_INDOOR_GENITIVE_RE`) | `test_stage1_regressions.py` (`H032` boundaries), `test_safety_regressions.py` | Unseen dev cases: `"gas room heater bheetar chal raha"`, `"lakdi bheetar jalayi, bachche hain"` | `"gas room heater bahar aangan mein, bheetar nahi"`, `"electric room heater bheetar chal raha"`, `"gas room heater bilkul band"` | All negative boundary cases return `NO_HAZARD_REPORTED` / `electric_heater`; active indoor cases trigger `TP-002`/`TP-003` with verbatim spans |
| **P1** | Guarded ASR split repairs (`"koy la"`, `"कोई ला"` + split burn verbs, `"को ठ री"`, `"ब च्चे"`/`"बच् चन"`, `"न हीं"`, `"साँ स"`, `"तक ली फ़"`, `"बोर सी"` span, `_OCC_NEG_RE` `"यहाँ"`) (`Class 1`) | `lexicon_backend.py`, `hi_lexicon.json`, `evidence_spans.py` | `test_safety_regressions.py` (`REG-ASR-SPLIT`, `REG-BENIGN-KOILA`, `ADV-ASR-3`, `test_paired_positive_and_negative_normalization_rules`) | Independently authored ASR-split dev cases across coal/wood/brazier + split symptom/negation pairs | `"कोई ला दे दवाई"`, `"बं दर कमरे में"`, `"ब च्चे यहाँ सो रहे हैं"` (must stay `occ=True`!), `"साँस की कोई समस्या नहीं"` | Positive & negative normalization pairs pass; verbatim raw spans (`start:end`) always match untouched transcript; 0 false positives on `"कोई ला दे"` |
| **P1** | Provenance confidence cap (`<= 0.50`) on `unresolved_state_hedge` / `unresolved_indoor_hedge` (`Class 1`, `DEV_S2_25` finding) | `lexicon_backend.py`, `star.py` | `test_stage4_stage5_robustness.py` (`STAGE4`), `test_inference_adapter.py` | Ambiguous state & ambiguous indoor dev cases assert `confidence <= 0.50` & `calibrated_risk_confidence <= 0.50` & `status == UNKNOWN` | Confirmed indoor combustion without hedge stays `>= 0.72` | `DEV_S2_25`-style ambiguous inputs report low calibrated confidence without changing deterministic `UNKNOWN` |
| **Hold / Review** | `H038` trapped smoke & `IND_040` English interrogative gold validity (`Class 3`) | None in Phase 12 (`shared/contracts`, `khidki_rules` require external auth) | — | Cross-repo RFC after Phase 12 | Hypothetical questions (`"अगर ... तो क्या करें?"`, `G627`, `U24`) stay `UNKNOWN` | Written label/schema sign-off from backend & rules owners |

### 3.3 Development-Only Validation Strategy (Stage 3B -> Stage 3C -> Stage 4)
1. Validate every Stage 3B change **strictly** using independently authored development test cases in `ai/tests/`, `dev_unfamiliar_v2.json`, `core_group_tune_dev`, and existing locked regression suites (`eval_real_lang`, `eval_asr_noisy`, `eval_ood`, `in_domain_test_full`), **without** adding any `independent_heldout_v2` utterance to `utterances.json` or `train_hinglish_balanced.json`, and without adding ID-specific special cases.
2. Observe `independent_heldout_v2` once in **Stage 3C / Stage 4** purely as an already-exposed retrospective check alongside freshly authored Stage 3C unseen counterfactual/generalization tests, clearly labeling `independent_heldout_v2` as *post-inspection retrospective check* rather than a blind test.

---

## 4. Verification of Preservation & Integrity (Stage 3A Complete)

- **Code / File Modifications in Stage 3A:** **Zero** (`0` edits outside or inside `ai/` source code; only this diagnostic report added).
- **Frozen SHA-256 Baseline Hashes Verified Exact (`0` bytes altered):**
  - `ai/models/khidki_trained_model.json`: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`
  - `ai/dataset/utterances.json`: `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad`
  - `ai/dist/khidki_ai_layer_phase10_step6.zip`: `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5`
  - `ai/models/khidki_dl_v12_experimental.json`: `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0`
  - `ai/dataset/v2_clean/independent_heldout_v2.json`: `383dda1896e71abc872499ed7ff88f5c3fcd39a81fc6ac6dc33243c6dbd2293a`
- **Git Status / Branch:** `demo` @ `a0bed4d`, zero commits/pushes, zero files outside `ai/`.
- **Stage 2 / Stage 1 Baseline Suite Reference (unchanged code):** `30 passed in 185.03s (0:03:05)` across Stage 1, Safety, Robustness, Adapter, Handler, and Conversation Manager tests.

---

**Stage 3A Outcome:** PASS — Gold-label validity audit (`6/7` supported, `1/7` `IND_040` requiring label/interrogative review, `IND_027` noting implicit verb), code-verified root causes, Class 1/2/3 separation, and prioritized Stage 3B remediation plan complete. Stopping cleanly for review before Stage 3B.
