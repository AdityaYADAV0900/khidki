# Phase 10 Step 2 — P0 Under-Triage Root-Cause Diagnosis (`EVAL_REAL_LANG-f43e32`, `EVAL_ASR_NOISY-4c9405`, `EVAL_OOD-0ef510`)

- **Baseline Model Frozen During Diagnosis:** `khidki-dl-v11-contextual` (`8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`)
- **Methodology:** Component-by-component execution trace across normalization, `lexicon_backend.extract_raw`, `TrainedExtractorModel.predict`, `HybridTuneRAG`, `star.generate_rationale`, `postprocess.apply`, `evidence_spans`, and `khidki_rules.evaluate`.

---

## Summary Table

| Anon ID | Benchmark ID | Input Category | Expected -> Phase 9 Got | Primary Failing Components | Corrective Action (Smallest Justified Fix) |
|---|---|---|---|---|---|
| **`EVAL_REAL_LANG-f43e32`** | `RL16` | `indirect_wood_indoors` | `RISK_REPORTED -> UNKNOWN` | **Hindi/Hinglish Lexicon + `star.py` ML threshold:** missed indirect genitive indoor phrase `"kamre ke chhote tasle mein"`; neural `indoor_use=True` prob (`0.5612`) fell below `0.65` gate | Add bounded room-genitive indoor matching (`kamre/room/kothri ke ... mein` excluding outdoor cues) in `lexicon_backend.py` & `evidence_spans.py` preserving verbatim spans |
| **`EVAL_ASR_NOISY-4c9405`** | `ASR08` | `asr_space_split_koyla` | `RISK_REPORTED -> UNKNOWN` | **Devanagari Text Normalization:** ASR space splits `"कोई ला"` (`कोयला`) and `"बं द"` (`बंद`) prevented source & ventilation extraction; `indoor_use` was wiped because `src=="unknown"` | Add targeted Devanagari ASR space-split normalizer inside internal matching copy only (plus burning-context gate for `"कोई ला जल..."`); preserve raw `transcript` for verbatim spans |
| **`EVAL_OOD-0ef510`** | `OOD04` | `ood_contradiction_indirect` | `URGENT_FOLLOWUP -> UNKNOWN` | **Lexicon Contradiction & Precedence (`none_cues` before `COMB`, missing `"par"` contrast):** matched `"kuch nahi jalaya"` -> set `src="none"`, `indoor_use=False`, `flags=[]`, bypassing `wood_fire`/`"room mein"` and skipping ML assist | Detect contrastive denial-then-combustion (`par`/`lekin`/`magar`/`पर`/`लेकिन` + un-negated `COMB`), flag `"contradiction"`, extract active post-contrast combustion source without setting `indoor_use=False` |

---

## Case 1 — `EVAL_REAL_LANG-f43e32` (`RL16`, `indirect_wood_indoors`)

- **Original Transcript:** `"Khet se laaye sookhe lakdi ke tukde kamre ke chhote tasle mein jala rakhe hain kyunki hawa bahut tez thi."`
- **Gold Extraction & Expected Status:** `combustion_source="wood_fire"`, `indoor_use=True`, `ventilation_reported="unknown"`, `occupants_at_risk=None`, `symptoms_reported=None`, `flags=[]` -> **`RISK_REPORTED`** (`TP-002`).
- **Observed Component Trace:**
  1. `lexicon_backend.extract_raw`: matched `"lakdi"` -> `combustion_source="wood_fire"`, **but `indoor_use=None`** because `hi_lexicon.json["indoor_cues"]` only listed contiguous `"kamre mein"` / `"kamre me"` and missed genitive modifiers (`"kamre ke chhote tasle mein"`). Assigned slot confidence `0.72`.
  2. `TrainedExtractorModel.predict`: predicted `combustion_source="unknown"` (`0.8045`), `indoor_use=True` (`0.5612`).
  3. `star.generate_rationale`: kept `base["combustion_source"]="wood_fire"` (no `wood_fire` ML override), and rejected `ML:indoor=True` because `0.5612 < 0.65` threshold (`star.py:236`). Top tune RAG hit `H025` had `sim = 0.2926 < 0.48`.
  4. `khidki_rules.evaluate`: `(wood_fire, indoor_use=None, symptoms=None)` -> matched `TP-008` -> **`UNKNOWN`**.
  5. `evidence_spans`: returned only `[{"field": "combustion_source", "value": "wood_fire", "evidence": "lakdi", ...}]`.
- **Root Cause:** Lexicon inability to recognize modified indoor prepositional frames (`"<room> ke <vessel/location> mein"`), combined with neural `indoor_use` probability (`0.5612`) below the `0.65` gating threshold.
- **Correction:** Recognize bounded indoor genitive location patterns (`(?:kamre|room|kothri|कमरे|कोठरी)\s+(?:ke|ka|ki|के|का|की)\s+...` excluding outdoor locations such as `bahar`, `chhat`, `aangan`, `balcony`, `baramde`) during matching while indexing exact raw slices (`"kamre ke chhote tasle mein"`) in `evidence_spans.py`. Do not alter or bypass `"room ke bahar"` outdoor safety rules.

---

## Case 2 — `EVAL_ASR_NOISY-4c9405` (`ASR08`, `asr_space_split_koyla`)

- **Original Transcript (`asr_confidence = 0.61`):** `"कमरे मे कोई ला जल रा है अंदर खिडकी बं द है"`
- **Gold Extraction & Expected Status:** `combustion_source="charcoal"`, `indoor_use=True`, `ventilation_reported="closed"`, `occupants_at_risk=None`, `symptoms_reported=None`, `flags=[]` -> **`RISK_REPORTED`** (`TP-002`).
- **Observed Component Trace:**
  1. `lexicon_backend.extract_raw`: matched neither `combustion_source` (`"कोयला"` was ASR-split phonetically as `"कोई ला"`) nor `vent_closed` (`"बंद"` was split after anusvara as `"बं द"`). Even though `"कमरे मे"` and `"अंदर"` matched `indoor_cues`, `lexicon_backend.py:167` (`elif src == "unknown": indoor_use = None`) erased `indoor_use`. Slot confidence = `0.35`.
  2. `TrainedExtractorModel.predict`: predicted `combustion_source="unknown"` (`0.7815`), `indoor_use=True` (`0.5536` `< 0.65`), `ventilation_reported="closed"` (`0.8028` `>= 0.70`).
  3. `star.generate_rationale`: promoted `ML:vent=closed (0.80)`, rejected `ML:indoor=True` (`0.5536 < 0.65`), kept `combustion_source="unknown"`.
  4. `khidki_rules.evaluate`: `(unknown, indoor_use=None, vent="closed")` -> matched `TP-008` -> **`UNKNOWN`**.
  5. `evidence_spans`: returned `[]`.
- **Root Cause:** Text normalization lacked resilience to Devanagari ASR space-splitting (`"कोई ला"` for `"कोयला"` and detached anusvara `"बं द"` for `"बंद"`). Note that naive global joining after `ं` would corrupt Hindi postpositions (`"में कुछ"`), so normalization must stay tightly vocabulary- and burning-context-bounded.
- **Correction:** Apply targeted Devanagari ASR de-splitting exclusively inside an internal matching buffer (e.g., `बं द -> बंद`, `अं दर -> अंदर`, `अं गीठी -> अंगीठी`, `कोय ला -> कोयला`, and burning-context-gated `कोई ला (?= जल|जरा|जर|सुलग|रख|धर|धु)` -> `कोयला`/`charcoal`) while keeping `transcript` untouched and teaching `evidence_spans.py` to locate the original raw substrings (`"कोई ला"`, `"बं द"`).

---

## Case 3 — `EVAL_OOD-0ef510` (`OOD04`, `ood_contradiction_indirect`)

- **Original Transcript:** `"Chachi ne kaha room mein kuch nahi jalaya, par camera mein kone mein sulagti lakdi dikh rahi hai aur bachche wahin baith ke padh rahe."`
- **Gold Extraction & Expected Status:** `combustion_source="wood_fire"`, `indoor_use=True`, `ventilation_reported="unknown"`, `occupants_at_risk=True`, `symptoms_reported=None`, `flags=["contradiction"]` -> **`URGENT_FOLLOWUP`** (`TP-003`).
- **Observed Component Trace:**
  1. `lexicon_backend.extract_raw`:
     - `contradiction_cues` failed to recognize `"par"` contrast alongside conflicting denial + active fire -> `flags=[]` (missed `"contradiction"`).
     - `none_cues` (`"kuch nahi jalaya"`, checked at line `125` before `wood_fire` at line `131`) set `combustion_source="none"` and skipped checking contradictory post-hinge active combustion in `wood_fire`/`charcoal`/`other_combustion`.
     - Line `165` (`if src in ("none", "electric_heater"): indoor_use = False`) forced `indoor_use=False` despite `"room mein"`, while matching `"bachche"` (`occupants_at_risk=True`). Slot confidence = `0.72`.
  2. `TrainedExtractorModel.predict`: predicted `indoor_use=True` (`0.7611`) and `occupants_at_risk=True` (`0.5901`), with `wood_fire` probability `0.3626` vs `unknown` `0.5676`.
  3. `star.generate_rationale`: line `224` (`if cur not in (None, "unknown"): continue`) blocked ML from revisiting `combustion_source="none"` or `indoor_use=False`.
  4. `khidki_rules.evaluate`: `(none, indoor_use=False, occupants_at_risk=True, symptoms=None)` -> matched `TP-008` -> **`UNKNOWN`** (dropping `-2` severity levels from `URGENT_FOLLOWUP`!).
- **Root Cause:** Unconditional `none_cues` precedence over `wood_fire`/`charcoal`/`other_combustion`, missing contrastive hinge segmentation (`par`/`lekin`/`magar`/`पर`/`लेकिन`), and hard assignment of `indoor_use=False` on denied clauses even when subsequent contrastive observation reports active indoor smoldering.
- **Correction:** Segment sentences around contrastive discourse markers (`par`, `lekin`, `magar`, `jabki`, `balki`, `पर`, `लेकिन`, `मगर`, `जबकि`). When a denied/safe clause is followed by an un-negated active combustion term (`COMB` with no local negation in the same post-contrast clause), flag `"contradiction"` and retain the active post-contrast combustion source and indoor observation cues so `postprocess` preserves danger-direction evidence cleanly. If indoor location remains missing/unclear in such a contradiction, `khidki_rules` naturally stays `UNKNOWN` rather than falsely escalating to `URGENT_FOLLOWUP`.
