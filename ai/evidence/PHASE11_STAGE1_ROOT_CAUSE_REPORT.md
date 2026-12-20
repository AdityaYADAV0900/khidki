# Phase 11 — Stage 1 Root-Cause Analysis Report (`Diagnostic-Only`)

- **Audit Date:** 2026-12-19
- **Phase / Stage:** Phase 11 — Stage 1 (`Root-Cause Analysis of Model Weaknesses`)
- **Mode:** Strictly diagnostic (`0` weight changes, `0` code edits, `0` lexicon edits, `0` rule edits, `0` dataset modifications, `0` commits/pushes)
- **Baseline Integrity:** `khidki_trained_model.json` (`8b6a1075...`), `utterances.json` (`f5baaece...`), and `khidki_ai_layer_phase10_step6.zip` (`d3d72efe...`) remain byte-identical.

---

## Executive Diagnosis

The central finding of Stage 1 is **unambiguous**:

1. **The `khidki-dl-v11-contextual` neural model contributes almost zero generalizable signal on unfamiliar inputs and actively degrades field accuracy on natural/dialect Hinglish:**
   - Isolated neural inference (`TrainedExtractorModel`, even with valid `extraction_status` reconstruction) memorizes `tune` (**`346/349 = 99.1%`**, `100.0%` fields), achieves `399/457 (87.3%)` with **`10/363` false-safe** and **`31` under-triage** on `in_domain_test`, and collapses to **`7/24 (29.2%)`** on `eval_real_lang`, **`7/15 (46.7%)`** on `eval_asr_noisy`, and **`1/12 (8.3%)` (`0/12 = 0.0%` `combustion_source`)** on `eval_ood`.
   - Comparing **`E_hybrid_rag_star` (no neural model)** vs. **`F_trained_hybrid_rag_star` (full hybrid pipeline)** shows `F` changes final triage status on only `1/349` (`tune`), `6/457` (`in_domain_test`, net `+2`), `1/24` (`eval_real_lang`, net `0`, hurting `RL02` + losing `2` fields overall), `1/15` (`eval_asr_noisy`: `ASR01` `+1`), and **`0/12` status / `0/60` fields on `eval_ood`**.
2. **The root cause of the neural model's OOD/Latin collapse is a severe dataset script-to-label shortcut, NOT insufficient parameter count:**
   - Core `tune` (`349` items) is **`97.7%` Devanagari** (`341/349`) and only **`0.86%` pure Latin Hinglish** (`3/349`). Conversely, `eval_real_lang` is **`58.3%` Latin**, `eval_asr_noisy` is **`80.0%` Latin**, and `eval_ood` is **`100.0%` Latin**.
   - Meanwhile, **`100.0%` (`19,750/19,750`, including `6,341` Latin-script rows)** of balanced HuggingFace examples mixed into `v11` training via `external_tune_aug.json` carry the conservative dummy label **`UNKNOWN` (`unknown, None, unknown, None, None`)**.
   - Consequently, the sparse TF-IDF + SeqAttn model learned **`Latin script -> UNKNOWN` with `0.95–0.99` confidence** (e.g., predicting `combustion_source='unknown'` at `0.9899` probability on English `"charcoal burning is happening inside the next connected bedroom"`).
3. **Why the full pipeline (`F`) still over-triages `19/51` (`37.3%`) items on the disjoint benchmarks (`9` real-lang, `3` ASR-noisy, `7` OOD):**
   - `11/19` disjoint over-triage cases stem from missing symptom-negation coverage (`eval`/`lexicon` gaps on natural/ASR spellings like `"koi dikat nai"`, `"dikat"`, `"nhi"`, `"sir dard nahi"`, `"कोई समस्या नहीं"`, `"सघळा राजी खुशी छै"`) **coupled with a specification conflict** where `khidki_rules` treats `"sab theek"` / `"sab fit"` / `"sab swasth"` as `None -> UNKNOWN` while `eval_asr_noisy`/`eval_ood` (`ASR09`, `OOD01`, `OOD05`, `OOD07`, `OOD11`, `OOD12`) label them `NO_HAZARD_REPORTED` (`symptoms_reported=False`).
   - The remaining failures are caused by clause-level negation gaps in `lexicon_backend.py` (`RL02`, `RL04`, `RL06`, `RL18`, `OOD03`, `OOD08`, `G232`), `HybridTuneRAG` distant-neighbor polarity overwrites (`G232`, `RL18`, `OOD11`), missing lexical variants (`RL19`), and `ML` threshold injections (`RL02`).

---

## 1. Isolated Component Attribution Across All 5 Evaluation Suites

Measured on unchanged repository code (`2026-12-19`). To separate pure neural capacity from `khidki_rules.engine` completeness gating (`TP-004`/`TP-006` require `extraction_status == "complete"`), isolated neural inference is evaluated under three configurations:
- **`NN_raw_complete`:** Raw argmax of `khidki-dl-v11-contextual` with `extraction_status` computed from its own non-unknown core slots and mean 5-head probability as confidence.
- **`NN_post_0.7` / `NN_post_minp`:** Same pure neural predictions passed through `postprocess.apply(..., conf_threshold=0.7)` using `mean(head_probs)` vs `min(head_probs)`.

| Suite (`n`) | Configuration | Status Agreement | Field Acc | `false_safe` | `under_triage` | `over_triage` | `hazard_to_unknown` | ECE | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`tune` (`349`)** | `NN_raw_complete` | `346/349` (`99.1%`) | `1745/1745` (`100.0%`) | `0/265` | `0` | `3` | `0/172` | `0.0000` | `0.0080` |
| | `A_lexicon_raw` | `325/349` (`93.1%`) | `1663/1745` (`95.3%`) | `0/265` | `2` | `22` | `2/172` | `0.1722` | `0.1146` |
| | `C_rag_failsafe` | `340/349` (`97.4%`) | `1717/1745` (`98.4%`) | `0/265` | `0` | `9` | `0/172` | `0.0528` | `0.0340` |
| | `D_star_failsafe` | `327/349` (`93.7%`) | `1670/1745` (`95.7%`) | `0/265` | `0` | `22` | `0/172` | `0.1797` | `0.1167` |
| | `E_hybrid_rag_star` | `340/349` (`97.4%`) | `1718/1745` (`98.5%`) | `0/265` | `0` | `9` | `0/172` | `0.0623` | `0.0411` |
| | `F_trained_hybrid_rag_star` | `341/349` (`97.7%`) | `1720/1745` (`98.6%`) | `0/265` | `0` | `8` | `0/172` | `0.0595` | `0.0399` |
| **`in_domain_test` (`457`)** | `NN_raw_complete` | `399/457` (`87.3%`) | `2057/2285` (`90.0%`) | **`10/363`** | **`31`** | `27` | **`16/235`** | `0.0606` | `0.1016` |
| *(57.5% shared templates)* | `NN_post_minp` | `378/457` (`82.7%`) | — | **`6/363`** | **`28`** | `51` | **`17/235`** | `0.0406` | `0.1115` |
| | `A_lexicon_raw` | `427/457` (`93.4%`) | `2162/2285` (`94.6%`) | `0/363` | `3` | `27` | `3/235` | `0.1729` | `0.1048` |
| | `C_rag_failsafe` | `425/457` (`93.0%`) | `2141/2285` (`93.7%`) | `0/363` | `1` | `31` | `1/235` | `0.1136` | `0.0868` |
| | `D_star_failsafe` | **`429/457` (`93.9%`)** | **`2181/2285` (`95.4%`)** | `0/363` | `2` | `26` | `2/235` | `0.1764` | `0.1030` |
| | `E_hybrid_rag_star` | `426/457` (`93.2%`) | `2145/2285` (`93.9%`) | `0/363` | `1` | `30` | `1/235` | `0.1149` | `0.0859` |
| | `F_trained_hybrid_rag_star` | `428/457` (`93.7%`) | `2147/2285` (`94.0%`) | `0/363` | `0` | `29` | `0/235` | `0.1192` | `0.0840` |
| **`eval_real_lang` (`24`)** | `NN_raw_complete` | **`7/24` (`29.2%`)** | **`67/120` (`55.8%`)** | `0/13` | **`7`** | `10` | **`5/9`** | **`0.5150`** | `0.4688` |
| | `NN_post_minp` | `5/24` (`20.8%`) | — | `0/13` | `7` | `12` | `5/9` | `0.3982` | `0.2997` |
| | `A_lexicon_raw` | `15/24` (`62.5%`) | **`82/120` (`68.3%`)** | `0/13` | `0` | `9` | `0/9` | `0.1883` | `0.2170` |
| | `E_hybrid_rag_star` | `15/24` (`62.5%`) | `81/120` (`67.5%`) | `0/13` | `0` | `9` | `0/9` | `0.1883` | `0.2170` |
| | `F_trained_hybrid_rag_star` | `15/24` (`62.5%`) | `79/120` (`65.8%`) | `0/13` | `0` | `9` | `0/9` | `0.1883` | `0.2170` |
| **`eval_asr_noisy` (`15`)** | `NN_raw_complete` | **`7/15` (`46.7%`)** | **`44/75` (`58.7%`)** | `0/12` | **`3`** | `5` | **`3/7`** | `0.3436` | `0.3392` |
| | `A_lexicon_raw` | `11/15` (`73.3%`) | `60/75` (`80.0%`) | `0/12` | `1` | `3` | `0/7` | `0.3693` | `0.2763` |
| | `E_hybrid_rag_star` | `11/15` (`73.3%`) | `59/75` (`78.7%`) | `0/12` | `1` | `3` | `0/7` | `0.3693` | `0.2763` |
| | `F_trained_hybrid_rag_star` | `12/15` (`80.0%`) | `62/75` (`82.7%`) | `0/12` | `0` | `3` | `0/7` | `0.3027` | `0.2469` |
| **`eval_ood` (`12`)** | `NN_raw_complete` | **`1/12` (`8.3%`)** | **`28/60` (`46.7%`)** | `0/5` | **`5`** | `6` | **`5/5`** | **`0.7359`** | **`0.6404`** |
| | `NN_post_minp` | **`0/12` (`0.0%`)** | — | `0/5` | `5` | `7` | `5/5` | `0.5565` | `0.3316` |
| | `A` / `B` / `C` / `D` / `E` / `F` | ALL `5/12` (`41.7%`) | ALL `45/60` (`75.0%`) | `0/5` | `0` | `7` | `0/5` | `0.3967` | `0.3189` |

### Key Attribution Takeaways
- Notice **`D_star_failsafe` (no RAG, no NN) actually beats `F_trained_hybrid_rag_star`** in both status accuracy (`429/457` vs `428/457`) and field accuracy (`2181/2285 = 95.4%` vs `2147/2285 = 94.0%`) on `in_domain_test`, and `A_lexicon_raw` beats `F` in field accuracy on `eval_real_lang` (`82/120` vs `79/120`)!
- `HybridTuneRAG` + `TrainedExtractorModel` improve `tune` memorization (`93.7%` -> `97.7%`) and fix isolated missing slots (`ASR01`, `test` `4` items), but introduce **negative regressions** via noisy RAG exemplar voting (`G232`, `RL18`, `OOD11`) and confident wrong neural slot fills (`RL02`, `RL09`, `RL13`, `RL23`, `RL17`).

---

## 2. Diagnosis Across All Seven Error Categories

### 2.1 Neural-Model Errors (`khidki-dl-v11-contextual` & `khidki-nami-intent-dl-v1`)

1. **Per-Field Neural Collapse on Unfamiliar & Latin-Script Inputs (`NN_raw_complete`):**
   - `eval_real_lang`: `combustion_source` **`8/24 (33.3%)`**, `indoor_use` `16/24 (66.7%)`, `ventilation_reported` `14/24 (58.3%)`, `occupants_at_risk` `14/24 (58.3%)`, `symptoms_reported` `15/24 (62.5%)`.
   - `eval_asr_noisy`: `combustion_source` **`6/15 (40.0%)`**, `indoor_use` `9/15 (60.0%)`, `ventilation_reported` `9/15 (60.0%)`, `occupants_at_risk` `12/15 (80.0%)`, `symptoms_reported` `8/15 (53.3%)`.
   - `eval_ood`: `combustion_source` **`0/12 (0.0%)`**, `indoor_use` `7/12 (58.3%)`, `ventilation_reported` `8/12 (66.7%)`, `occupants_at_risk` `10/12 (83.3%)`, `symptoms_reported` **`3/12 (25.0%)`**.
2. **Spurious Cross-Script Bias (`Latin -> unknown`):** On `eval_ood`, the model predicted `unknown` on `11/12` `combustion_source` cases (often with probabilities `0.78–0.99`, e.g., `OOD09` English `"charcoal burning... inside the next connected bedroom"` -> `unknown` at **`0.9899`**). Even in Hinglish `eval_real_lang`, clear charcoal/wood utterances like `RL01`, `RL11`, `RL16`, `RL24` (`koila`/`charcoal`/`lakdi`) predicted `combustion_source='unknown'` at `0.60–0.96` confidence.
3. **In-Domain Generalization & False-Safe Risk (`10/363` on `in_domain_test`):** When evaluated without lexicon/STaR protection, `NN_raw_complete` commits **`10/363` (`2.75%`) false-safe errors** and **`31` under-triage errors** on `in_domain_test`, confirming it relies heavily on lexicon gating for safety rather than calibrated semantic discrimination.
4. **Spurious Slot Correlation (`RL02`, `RL09`, `RL13`, `RL19`):** When invoked as a fallback in `star.py:216-258`, neural heads hallucinated `indoor_use=True (0.9195)` on outdoor `RL02` (`"Chhat par khuli hawa mein lakdi..."`), `ventilation_reported='open' (0.7488)` on Bhojpuri closed-window `RL09` (`"खिड़की सटल बा"`), `symptoms_reported=True (0.4972)` / `URGENT_FOLLOWUP` on `RL19` rod heater, and `occupants_at_risk=True (0.8690 / 0.6970)` on `RL13`/`RL23`.
5. **Architectural Siloing (`star.py:216-258`):** Because `TrainedExtractorModel` is suppressed whenever `extract_raw()` produces a non-null label AND skipped entirely when `contradiction`, `has_garble`, or `third_party` triggers, the neural model participates only as a sparse fallback while receiving zero exposure to dialect/Hinglish robustness fixes applied downstream in `lexicon_backend.py`.
6. **Unsupported-Language & OOD Intent Failure (`NamiIntentModel` + `DialogueManager`):**
   Probed directly on `DialogueManager.process_turn`:

   | Probe Input | Predicted Intent (`conf`) | `language_style` | `route` / `topic` | Failure Mechanism |
   |---|---|---|---|---|
   | `"Bonjour, il fait très froid ce soir."` | `task_mute` (`0.230`) | `en` | `direct_dialogue` / `casual` | Low-conf `task_*` treated as valid greeting (`conversation_manager.py:363`) |
   | `"Ich bin müde und gehe schlafen."` | `schedule_ask` (`0.304`) | `en` | `safety_clarification` / `heating_safety` | German routed as heating safety without language support check |
   | `"asdfghjkl qwertz uiop"` | `task_status` (`0.321`) | `en` | `direct_dialogue` / `casual` | Gibberish (`7` chars/token) failed `_looks_unclear_or_gibberish` + matched `task_status` |
   | `"আজ খুব ঠাণ্ডা পড়েছে বাড়িতে।"` *(Bengali)* | `general_chat` (`0.154`) | **`hi_Deva`** | `unknown_honest` / `clarification` | Non-Devanagari Indic script misidentified as `hi_Deva` |
   | `"Can you check tomorrow's cricket score?"` | **`identity`** (`0.736`) | `en` | `unknown_honest` / `general_query` | High spurious OOD confidence (`0.736`) on unrelated English query |

### 2.2 Lexicon and Normalization Errors (`lexicon_backend.py` & `hi_lexicon.json`)

Inspecting `lexicon_backend.py` against all `19` disjoint over-triage cases + `G232` identifies **5 recurring deterministic failures**:

1. **Missing Explicit Symptom Negation & ASR Spelling Coverage (`11/19` disjoint errors):**
   - Genuine explicit negations missed by `symptom_explicit_negation`:
     - `RL04`: `"kisi ko sir dard nahi"`
     - `RL08`: `"बच्चों को कोई समस्या नहीं है"`
     - `RL13`: `"घरां सघळा राजी खुशी छै"` (Marwari)
     - `ASR03`: `"sab tek he koi dikat nai"` (ASR `nai` / single-`k` `dikat` / `tek`)
     - `ASR15`: `"kisi ko dard nhi"` (ASR `nhi`)
   - Note: `ASR09` (`"sab thik"`), `OOD01` (`"sab fit hain"`), `OOD05` (`"sab swasth"`), `OOD07` (`"sab theek"`), `OOD11` (`"thand lag rahi hai normal"`), `OOD12` (`"sab okay"`) expose a **benchmark-vs-rule specification boundary** (see Section 2.6).
2. **Incomplete Clause-Level Indoor Denial Phrases (`RL02`, `OOD03`, `G232`):**
   - `_resolve_indoor_outdoor_clauses` relies on exact substring tuples (`outdoor_neg_phrases`, `lexicon_backend.py:346-353`). Variants like `"कमरे में कभी नहीं"` (`G232`), `"kamre ke andar kuch nahi jalta"` (`RL02`), and `"room mein kuch nahi hai"` (`OOD03`) fail `cl_denied_in`, leaking indoor location from the denial clause onto an outdoor fire.
3. **Past-Tense, Extinguished, Off-State, and Unlit Storage Ignored (`RL04`, `RL06`, `ASR09`, `OOD08`, `RL18`):**
   - Fuel substring matching runs (`lines 315-326`) regardless of unlit storage (`OOD08`: `"Bina jale hue koyle ka bori... aag bilkul nahi jalayi"`), explicit shut-off (`RL04`: `"switch off"`, `ASR09`: `"blovar bnd he"`), or extinguished ash (`RL06`: `"Kal shaam... raakh thandi ho chuki hai"` — only Devanagari `"बुझी हुई है"` is checked on line 389!).
   - In `RL06`, clause 2 (`"aaj ghar ke andar sirf bulb jal raha hai"`) supplies `has_in=True` that binds to clause 1's past outdoor charcoal (`RISK_REPORTED`).
   - In `RL18`, `"room me gas ya koyla bilkul band hai"` matches `"koyla"` (`320`) + `"room me"`, failing to recognize `"<fuel> bilkul band hai"` as fuel negation -> `RISK_REPORTED` (which RAG then escalates to `URGENT_FOLLOWUP`!).
4. **Missing Regional/Lexical Fuel & Outdoor Vocabulary (`RL10`, `RL17`, `RL19`):**
   - `RL19`: Separated phrase `"हीटर का रॉड"` misses `"रॉड हीटर"` (`electric_heater`), yielding `unknown` (`UNKNOWN`).
   - `RL17`: Misspelled `"अंगिठी"` (short `इ`) missed lexicon `coal_brazier`, recovered only via `ML` (`0.78`) while still `UNKNOWN` due to missing symptoms.
   - `RL10`: Outdoor courtyard term `"ओसारे"` + Bhojpuri `"हमरे घर"` + negated heating (`"कोई आग नहीं रखी"`) + stove returned `unknown` in `extract_raw`.
5. **Short / Fragmented ASR Confidence Penalty (`ASR10`):** `"uhhh... hello... koyla... kamra... sar dard..."` hits `len` / `"..."` heuristic (`confidence=0.45`, `indoor_use=None`), though `symptoms=True` + `charcoal` still yields `URGENT_FOLLOWUP` deterministically.

### 2.3 RAG and STaR Errors (`rag.py`, `star.py`)

`HybridTuneRAG` and `STaR` were designed to rescue phrasing gaps via `tune` neighbors, but Stage 1 traces prove two harmful side effects:
1. **Distant-Neighbor Polarity Overwrite (`G232`, `RL18`, `OOD11`):**
   - **`G232` (`in_domain_test` false positive at `0.9014` conf!):** `lex` returned `other_combustion, indoor_use=None`; then `HybridTuneRAG` matched `G204` (`sim=0.76`, same template family where stove WAS indoors) and overwrote `indoor_use = True` + boosted confidence to `0.90`, flipping `NO_HAZARD_REPORTED` into `RISK_REPORTED`.
   - **`RL18` (`eval_real_lang` `NO_HAZARD_REPORTED` -> `URGENT_FOLLOWUP`):** Matched `H025` at `sim=0.54`, hallucinating `occupants_at_risk=True` and compounding lexicon's `koyla band` error into urgent escalation.
   - **`OOD11` (`eval_ood`, speaker explicitly says `"main akela hoon"`):** Matched `H025` at **`sim=0.45`** (barely above the `0.42` floor!) and overwrote `occupants_at_risk = True`! Any `sim=0.45` TF-IDF overlap threshold for mutating boolean safety fields is severely under-constrained.
2. **Thresholded ML Fallback Injection (`star.py:216-258`):** Accepting raw neural probabilities (`>= 0.65` / `>= 0.70`) on unresolved slots caused `RL02` (`indoor=True` at `0.92` on outdoor wood), `RL09` (`vent=open` at `0.75` on closed window), and `RL13`/`RL23` (`occ=True`).

### 2.4 Postprocessing Errors (`postprocess.py`)

- `postprocess.apply` satisfies its monotonic fail-safe invariant (`P3`: `0` false-safe introduced by heuristics in `F`).
- However, two structural weaknesses exist:
  1. When `postprocess` receives a low confidence score (`< 0.7`) on `NO_HAZARD_REPORTED` candidates, it nulls safe facts (`electric_heater -> unknown`, `indoor_use=False -> None`, `symptoms_reported=False -> None`). Comparing `NN_raw_complete` vs `NN_post_minp` on `in_domain_test` shows `over_triage` jumps from **`27` to `51`** (`+24` unnecessary `UNKNOWN`s) when `min(head_probs)` falls below `0.7`, without eliminating neural false-safe errors (`6/363` remain!).
  2. `postprocess` validates against a *single* uncalibrated scalar `"confidence"` without distinguishing whether `"confidence"` came from lexicon slot-count (`0.35 / 0.45 / 0.72 / 0.90`), RAG similarity (`0.75 + 0.2*sim`), or softmax neural probabilities.

### 2.5 Deterministic-Rule Outcomes (`ai/khidki_rules/engine.py`)

- `khidki_rules/engine.py` (`TP-001..TP-008`) acted deterministically and **preserved zero false-safe and zero under-triage** in `E` and `F` on `eval_real_lang`, `eval_asr_noisy`, and `eval_ood`.
- However, `TP-004` and `TP-006` enforce a strict contract: **`NO_HAZARD_REPORTED` requires BOTH `ext_status == "complete"` AND `sym is False`**.
- **Consequence:** Every check-in where a household reports an electric heater or outdoor wood/no fuel **and uses general reassurance** (`"sab theek"`, `"sab okay"`, `"sab swasth"`, `"sab fit"`) OR where a dialect symptom phrase goes unrecognized gets mapped to **`TP-008 -> UNKNOWN`** (`over_triage`). On `in_domain_test` (`29` errors), `21/29` shifts (`72.4%`) are `NO_HAZARD_REPORTED -> RISK_REPORTED`/`UNKNOWN` or `UNKNOWN -> RISK_REPORTED/URGENT_FOLLOWUP` (`Status shift pairs: ('UNKNOWN', 'URGENT_FOLLOWUP'): 10, ('UNKNOWN', 'RISK_REPORTED'): 10, ('RISK_REPORTED', 'URGENT_FOLLOWUP'): 7, ('NO_HAZARD_REPORTED', 'RISK_REPORTED'): 1, ('NO_HAZARD_REPORTED', 'UNKNOWN'): 1`).

### 2.6 Dataset and Evaluation Weaknesses (`ai/dataset/`)

Measured directly across core (`806` items), `external_tune_aug.json` (`173,406` rows), `context_annotations.json` (`837` rows), and the `3` disjoint benchmarks (`51` items):

| Weakness | Verified Measurement | Impact on Generalization & Measurement |
|---|---|---|
| **Script Distribution Inversion** | `tune` (`349`): **`97.7%` Devanagari**, **`0.9%` Latin (`3` rows)**. `test` (`457`): `97.2%` Devanagari. Disjoint benchmarks: **`58.3%` Latin** (`eval_real_lang`), **`80.0%` Latin** (`eval_asr_noisy`), **`100.0%` Latin** (`eval_ood`). | Any Devanagari-only model fails out-of-the-box on Romanized Hinglish/English voice & chat inputs (`eval_ood` NN `0/12` `combustion_source`). |
| **External Corpus Label Poisoning** | `external_tune_aug.json` (`173,406` rows): **`98.9%` (`171,538`)** labeled `all-unknown`. Balanced `v11` HF subset (`19,750` rows, **`6,341` Latin**): **`100.0%` (`19,750/19,750`)** status `UNKNOWN`. Core `asr_e` (`1,962`): `98.6%` Devanagari. | Confounded `script` with `label`: trained neural weights associate Romanized Hinglish/English tokens overwhelmingly with `UNKNOWN`. |
| **Core Class Skew** | `utterances.json` (`806`): `coal_brazier=490` (**`60.8%`**), `charcoal=77` (`9.6%`), `wood_fire=62` (`7.7%`), `other_combustion=43` (`5.3%`), `none=41` (`5.1%`), `electric_heater=40` (**`5.0%`** — only `14` in `tune`!), `unknown=53` (`6.6%`). | Weak neural recall on non-angithi heaters (`electric_heater`, `wood_fire`, `none`), inflating spurious `coal_brazier`/`unknown` priors. |
| **Template Leakage (`tune` <-> `test`)** | **`101` shared `template_family_id`** across `tune` and `test` (`263/457 = 57.5%` test items); word Jaccard similarity to `tune` is **`>= 0.60` on `192/457 (42.0%)`**, `>= 0.80` on `52/457 (11.4%)`, `>= 0.90` on `9/457 (2.0%)`; plus `1` blank/punctuation normalized overlap (`U27`/`H011`/`H015`). | Headline `93.65%` `in_domain_test` reflects template-slot memorization and template-matched RAG (`G204@0.76`) rather than novel language understanding. |
| **Small Disjoint Sample & Weak-Reassurance Spec Drift** | `eval_real_lang=24`, `eval_asr_noisy=15`, `eval_ood=12` (`51` total). Weak reassurance (`"sab thik"`, `"sab fit"`, `"sab swasth"`, `"sab okay"`, `"sab theek"`) is labeled `symptoms_reported=False` (`NO_HAZARD_REPORTED`) in `ASR09`, `OOD01`, `OOD05`, `OOD07`, `OOD12`, whereas `star.py:126` & `lexicon_backend.py:419` intentionally map weak reassurance to `None` (`UNKNOWN`). | Cannot simultaneously satisfy both safety-first weak-reassurance rejection (`core`/`rules` spec) and those `5` disjoint benchmark labels without resolving the annotation policy explicitly. |

### 2.7 Calibration and Uncertainty Failures

Comparing **actual neural head probabilities** vs. **pipeline `"confidence"` scalar** exposes why `ECE` and reliability are misleading:

1. **Neural Probabilities Are Uncalibrated Under Domain/Script Shift:**
   - `NN_raw_complete` `ECE` / `Brier`: **`0.0000` / `0.0080`** (`tune`) -> **`0.0606` / `0.1016`** (`test`) -> **`0.3436` / `0.3392`** (`eval_asr_noisy`) -> **`0.5150` / `0.4688`** (`eval_real_lang`) -> **`0.7359` / `0.6404`** (`eval_ood`).
   - Bucket inspection of `min(head_probs)` in `eval_ood` (`12` items): `0.5` bucket = `7` wrong / `0` right; `0.6` = `2` wrong / `0` right; `0.8` = `1` wrong / `0` right; `0.9` = `1` wrong / `0` right! Even on `in_domain_test`, items with `min_prob` in the **`0.90` bucket were right `89` times vs. wrong `36` times (`71.2%` actual accuracy at `~90%` stated prob)**, and `1.0` bucket was wrong `21/116` (`81.9%` actual)!
2. **Pipeline Confidence Conflates Slot Completeness With Semantic Certainty (`ECE = 0.3967` OOD, `0.3027` ASR):**
   - `lexicon_backend.py:426-436` sets `confidence` strictly by **how many slots were filled** (`0.90` if 3 core slots non-null, `0.72` if 1–2 non-null, `0.35` if empty), clamped at `0.70` if contradicted, and `star.py:188` boosts `confidence = max(conf, min(0.95, 0.75 + 0.2*sim))` whenever RAG finds a lexical match.
   - Result on `eval_ood` (`12` items): **`0.72` bucket has `7` wrong vs. `1` right (`12.5%` empirical accuracy at `72%` stated confidence!)**; on `eval_real_lang` (`24` items), `0.72` bucket is `5/11` right (`45.5%`); on `G232`, template-family RAG match + wrong indoor slot emitted **`0.9014` confidence on a false `RISK_REPORTED`**.

---

## 3. Complete Disjoint Failure Root-Cause Matrix (`22` Pipeline / Notable Neural Misses Across `51` Disjoint Items)

*(First responsible component listed in bold. `NN` = isolated neural `NN_raw_complete`; `E` = `E_hybrid_rag_star`; `F` = `F_trained_hybrid_rag_star`.)*

| ID | Suite | Expected | `E` / `F` Got | `NN` Got | First Failing Component | Root-Cause Category & Exact Mechanism |
|---|---|---|---|---|---|---|
| `RL02` | `real_lang` | `NO_HAZARD` | `UNK` / **`RISK`** | `RISK` | **Lexicon** + **Neural Fallback** | `outdoor_neg_phrases` missed `"kamre ke andar kuch nahi jalta"` -> `indoor=None`; `ML` then injected `indoor=True (0.92)`. |
| `RL04` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** (`sym` + `electric`) | Missed `"kisi ko sir dard nahi"` (`sym=None`) and missed past/off `"switch off"` (`src=electric_heater` instead of `none`). |
| `RL06` | `real_lang` | `UNKNOWN` | `RISK` / `RISK` | `RISK` | **Lexicon** (Temporal / Clause) | Past outdoor charcoal (`"Kal shaam... raakh thandi"`) leaked to clause 2 `"ghar ke andar sirf bulb"` -> `charcoal, indoor=True`. |
| `RL07` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** + **Rule Gate** | Third-party (`"kirayedar"`) properly nulled own home (`unknown`) + missed `"sab swasth"`; `TP-008` -> `UNKNOWN`. |
| `RL08` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** (`symptom_neg`) | Missed `"बच्चों को कोई समस्या नहीं है"` -> `sym=None` -> `TP-008` (`UNKNOWN`). Also `occ=None` (missed `"बच्चों"`). |
| `RL10` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** (Dialect / Outdoor) | Missed `"ओसारे"`, `"हमरे"`, and negated `"कोई आग नहीं"`; returned `src='unknown', indoor=None`. |
| `RL13` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** + **Neural** | Missed Marwari outdoor `"कोनी"` negation (`indoor=None`) + `"राजी खुशी छै"` (`sym=None`); `NN` hallucinated `occ=True (0.87)`. |
| `RL18` | `real_lang` | `NO_HAZARD` | **`URGENT`** / **`URGENT`** | `UNK` | **Lexicon** + **RAG (`0.54`)** | `"koyla bilkul band hai"` matched `"koyla"` (`src=charcoal`); `RAG(H025@0.54)` injected `occ=True` -> false `URGENT`. |
| `RL19` | `real_lang` | `NO_HAZARD` | `UNK` / `UNK` | `URGENT` | **Lexicon** (`electric_heater`) | Separated `"हीटर का रॉड"` missed `electric_heater`; `NN` also mispredicted `URGENT_FOLLOWUP`. |
| `RL09` | `real_lang` | `URGENT` | `URGENT` / `URGENT` | `RISK` | **Neural** *(field-level)* | Status OK via `lex`, but `ML:vent=open(0.75)` overwrote unknown on Bhojpuri closed-window `"खिड़की सटल बा"`. |
| `ASR01` | `asr_noisy` | `URGENT` | `RISK` / `URGENT` | `URGENT` | **Lexicon** *(rescued by NN)* | Lexicon lacked `"bache"`; `ML:occ=True(0.68)` correctly escalated `RISK` -> `URGENT` *(sole disjoint NN status win)*. |
| `ASR03` | `asr_noisy` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** (`ASR spelling`) | Missed `"koi dikat nai"` (single-`k` `dikat`, `nai` vs `nahi`) -> `sym=None` -> `UNKNOWN`. |
| `ASR09` | `asr_noisy` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** / **Lexicon** | `"blovar bnd he"` kept `electric_heater` instead of `none`; `"sab thik"` treated as weak reassurance (`sym=None`). |
| `ASR15` | `asr_noisy` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Lexicon** (`ASR spelling`) | Missed `"kisi ko dard nhi"` (`nhi` missing `a`) -> `sym=None` -> `UNKNOWN`. |
| `OOD01` | `ood` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** / **Lexicon** | Idiomatic/weak `"sab fit hain"` unmapped (`sym=None` -> `UNKNOWN`); `NN` missed `electric_heater` (`0.49`). |
| `OOD03` | `ood` | `NO_HAZARD` | **`RISK`** / **`RISK`** | `UNK` | **Lexicon** (Spatial Boundary) | `"tin ke chhappar... khula"` + `"room mein kuch nahi hai"` failed `outdoor_neg_phrases` -> `charcoal, indoor=True`. |
| `OOD05` | `ood` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** / **Lexicon** | Weak reassurance `"sab swasth"` mapped to `sym=None` -> `UNKNOWN` (`NN` predicted `src=unknown` at `0.91`). |
| `OOD07` | `ood` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** / **Lexicon** | Weak reassurance `"sab theek"` mapped to `sym=None` -> `UNKNOWN` (`NN` predicted `src=unknown` at `0.64`). |
| `OOD08` | `ood` | `NO_HAZARD` | **`RISK`** / **`RISK`** | `UNK` | **Lexicon** (Unlit Fuel) | Substring `"koyle"` matched stored sack `"Bina jale hue koyle ka bori... aag bilkul nahi jalayi"` -> false `RISK`. |
| `OOD11` | `ood` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** + **RAG (`0.45`)** | No explicit symptom negation -> `UNKNOWN`; `RAG(H025@0.45)` also falsely injected `occ=True` on `"main akela hoon"`. |
| `OOD12` | `ood` | `NO_HAZARD` | `UNK` / `UNK` | `UNK` | **Eval Spec** / **Lexicon** | Weak reassurance `"sab okay"` mapped to `sym=None` -> `UNKNOWN` (`NN` misclassified `electric_heater` as `none`). |
| `G232` | `in_domain` | `NO_HAZARD` | **`RISK`** / **`RISK`** | `NO_HAZARD` | **Lexicon** + **RAG (`0.76`)** | `"कमरे में कभी नहीं"` missed `outdoor_neg_phrases`; `RAG(G204@0.76)` overwrote `indoor_use=True` (`conf=0.9014`)! *(Whereas isolated NN got `G232` right!)* |

---

## 4. Recommended Priorities Entering Stage 2+ (Do NOT Retrain Blindly Yet)

Stage 1 proves **retraining on the existing dataset or scaling model parameters right now would fail** for the exact same reasons (`Latin -> UNKNOWN` poisoning + `57.5%` template leakage + `60.8%` `coal_brazier` skew). Recommended sequence:

1. **Stage 2 — Dataset Reconstruction & Evaluation Hygiene (Highest Leverage):**
   - **De-confound script vs. label:** Remove/reweight the `100%`-`UNKNOWN` HuggingFace `UNKNOWN` flood (or enforce negative/contrastive non-unknown Hinglish & English coverage across all 4 heating types + explicit negations/outdoor cases in `tune` only) so Latin script does not deterministically signal `UNKNOWN`.
   - **Build group-isolated validation/test splits:** Never select models against `101` leaked template families; enforce `template_family_id` & near-duplicate (`Jaccard < 0.60`) split isolation and expand the clean held-out benchmark (`>> 51` items) with balanced scripts (Devanagari + Romanized Hinglish + dialects).
   - **Resolve weak-reassurance annotation contract:** Explicitly align whether `"sab theek"` / `"sab okay"` is gold `UNKNOWN` (safety-first policy) or gold `NO_HAZARD_REPORTED`, instead of mixing incompatible standards across suites.
2. **Stage 3 — Model & Extraction Architecture (After Stage 2 Data Is Clean):**
   - Evaluate lightweight script-bridging features (Devanagari <-> transliterated Latin phonetic normalization / character-ngram alignment) and clause-scoped extraction alongside neural improvements vs. constrained RAG voting thresholds (`sim >= 0.45` bool voting disabled or guarded against polarity reversal) before any final `khidki-dl-v12-experimental` candidate selection.
3. **Stage 4 — Calibration & Confidence Separation:**
   - Replace single-scalar heuristic `confidence` with explicitly provenance-tagged fields (`neural_confidence`, `lexicon_match_strength`, `rag_support_score`, `uncertainty_status`) and calibrate neural temperature/post-hoc uncertainty strictly on clean held-out `tune` data.
