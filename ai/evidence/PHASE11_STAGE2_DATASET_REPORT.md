# Phase 11 — Stage 2 Dataset Quality, Script-Balance & Leakage Hygiene Report

- **Date:** 2026-12-19
- **Phase / Stage:** Phase 11 — Stage 2 (`Dataset Quality and Generalization`)
- **Stage 2 Status:** **`PASS`** *(Clean group-isolated splits, script-deconfounded training corpus, `60`-item unfamiliar dev/calibration set, and locked `100`-item Stage 6 independent held-out benchmark constructed and validated; `0` modifications to frozen baselines, `khidki_rules/`, runtime inference modules, or model weights.)*
- **Builder Tool:** `ai/tools/build_phase11_stage2_datasets.py`
- **Verification Suite:** `ai/tests/test_stage2_datasets.py` & `ai/tests/test_dataset_v2.py`

---

## 1. Immutable Baselines Preserved

- `ai/models/khidki_trained_model.json`: `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` (Unchanged)
- `ai/dataset/utterances.json`: `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` (Unchanged)
- `ai/dataset/benchmarks/eval_{real_lang,asr_noisy,ood}.json`: Unchanged
- `ai/dist/khidki_ai_layer_phase10_step6.zip`: Unchanged

---

## 2. Stage 2 Clean Artifacts Created (`ai/dataset/v2_clean/`)

| Artifact | Purpose & Lifecycle Role | Rows | SHA-256 (prefix) |
|---|---|---:|---|
| `core_group_split.json` | Atomic group-isolated split of non-test `tune+v2` (`train=341`, `dev=39`) + unleaked `locked_test` subset (`178` rows with `0` shared template families and Jaccard `< 0.60`) | `341 / 39 / 178` | `d506fef5954c...` |
| `train_hinglish_balanced.json` | Stage 3 de-confounded training corpus (strictly `train` groups + Devanagari->Hinglish translits + curated Hinglish/English/4-method contrastive set + capped script-balanced HF `UNKNOWN`) | `1,880` | `7fd5114925ad...` |
| `dev_unfamiliar_v2.json` | Multi-script unfamiliar validation & temperature calibration set for **Stages 3–4 ONLY** | `60` | `0579f59bec9f...` |
| `independent_heldout_v2.json` | Strictly **LOCKED for Stage 6 Independent Validation ONLY** (never used for Stage 3–5 training, lexicon updates, or calibration) | `100` | `383dda1896e7...` |
| `stage2_dataset_manifest.json` | Complete SHA-256 hashes, class/script distributions, leakage verification matrix, and Phase 2 weak-reassurance audit | — | Recorded on disk |

---

## 3. Resolution of Stage 1 Root Causes (`Script Shortcut`, `Class Skew`, `Leakage`)

### 3.1 Elimination of the `Latin -> UNKNOWN` Shortcut
Comparing `v11` (`external_tune_aug.json` + `core_tune`) vs Stage 2 (`train_hinglish_balanced.json`):

- **Before (`v11`):** Core `tune` was `97.7%` Devanagari (`341/349`, only `3` pure Latin items), while `100.0%` (`19,750/19,750`, including `6,341` Latin rows) of mixed HuggingFace external data carried label `UNKNOWN`.
- **After (`train_hinglish_balanced.json`, `1,880` rows):**
  - **Devanagari (`848` rows):** `NO_HAZARD_REPORTED=157`, `UNKNOWN=425`, `RISK_REPORTED=130`, `URGENT_FOLLOWUP=132`, `UNREACHABLE=4` (`coal_brazier=196, wood_fire=88, charcoal=86, other_combustion=44, none=48, electric_heater=56, unknown=330`).
  - **Latin / Hinglish / English (`989` rows):** `NO_HAZARD_REPORTED=241`, `UNKNOWN=451`, `RISK_REPORTED=142`, `URGENT_FOLLOWUP=151`, `UNREACHABLE=4` (`coal_brazier=181, wood_fire=106, charcoal=112, other_combustion=60, none=80, electric_heater=96, unknown=354`).
  - **Mixed / Other (`43` rows):** Balanced across dialects and ASR fragment cases.
  - External HuggingFace `UNKNOWN` examples are strictly capped at `250` Devanagari + `250` Latin (`500` total) so negative `UNKNOWN` sampling no longer overwhelms non-`UNKNOWN` Hinglish classes.

### 3.2 Split Independence & Zero-Leakage Verification Matrix
Verified via `verify_leakage()` across normalized text, `group_id` / `template_family_id`, and pairwise token Jaccard similarity:

| Split Pair | Exact Overlap | Shared Groups / Templates | Items with Jaccard `>= 0.60` | Max Jaccard |
|---|---:|---:|---:|---:|
| `train_hinglish_balanced` vs. `core_group_tune_dev` (`39`) | **`0`** | **`0`** | **`0`** | `0.5882` |
| `train_hinglish_balanced` vs. `unleaked_locked_test_subset` (`178`) | **`0`** | **`0`** | **`0`** | `0.5938` |
| `train_hinglish_balanced` vs. `dev_unfamiliar_v2` (`60`) | **`0`** | **`0`** | **`0`** | `0.5833` |
| `train_hinglish_balanced` vs. `independent_heldout_v2` (`100`) | **`0`** | **`0`** | **`0`** | `0.5833` |
| `train_hinglish_balanced` vs. `phase2_disjoint_all` (`51`) | **`0`** | **`0`** | **`0`** | `0.4688` |
| `core_group_tune_dev` vs. `independent_heldout_v2` (`100`) | **`0`** | **`0`** | **`0`** | `0.3214` |
| `dev_unfamiliar_v2` vs. `independent_heldout_v2` (`100`) | **`0`** | **`0`** | **`0`** | `0.5789` |
| *(Historical reference)* `train_hinglish_balanced` vs. full `locked_test` (`457`) | `0` | `0` | `171` *(inherited core overlap)* | `1.0` |

### 3.3 Script & Category Coverage of New Held-Out Benchmarks
- **`dev_unfamiliar_v2.json` (`60` items — Stage 3/4 Dev Only):** `45` Latin, `15` Devanagari; `NO_HAZARD_REPORTED=27`, `URGENT_FOLLOWUP=13`, `RISK_REPORTED=11`, `UNKNOWN=9`; spans all 4 combustion/non-combustion heating categories, 5 regional dialects, ASR splits/typos, spatial contrasts, unlit fuel, extinguished ash, and contradictions.
- **`independent_heldout_v2.json` (`100` items — Locked Stage 6 Only):** `78` Latin, `21` Devanagari, `1` empty (`UNREACHABLE`); `URGENT_FOLLOWUP=25`, `RISK_REPORTED=20`, `NO_HAZARD_REPORTED=30`, `UNKNOWN=24`, `UNREACHABLE=1`; covers `charcoal=17`, `coal_brazier=15`, `wood_fire=15`, `electric_heater=15`, `none=13`, `other_combustion=8`, `unknown=17`.

---

## 4. Phase 2 Weak-Reassurance Specification Audit (`8` Conflicts Documented)

Without altering frozen Phase 2 benchmarks, `stage2_dataset_manifest.json` explicitly flags `8` items across `eval_real_lang` (`RL02`, `RL07`), `eval_asr_noisy` (`ASR09`), and `eval_ood` (`OOD01`, `OOD03`, `OOD05`, `OOD07`, `OOD12`) where Phase 2 frozen gold assigns `NO_HAZARD_REPORTED` despite containing only generic reassurance (`"sab theek/thik/fit/swasth/okay/maze mein hain"`) without explicit symptom negation (`"sir dard nahi"` / `"koi takleef nahi"`). Both `dev_unfamiliar_v2` and `independent_heldout_v2` consistently apply **core safety policy**: generic weak reassurance without explicit symptom negation maps to `symptoms_reported=None -> UNKNOWN`.

---

## 5. Readiness for Stage 3 (`Model Architecture and Training Experiments`)

Stage 2 establishes a clean, balanced, leak-free experimental substrate. Phase 11 can now proceed cleanly to **Stage 3 (`Model Architecture and Training Experiments`)**, training candidate experimental models strictly on `train_hinglish_balanced.json` (plus ablation against `khidki-dl-v11-contextual`), evaluating development progress on `core_group_tune_dev` + `dev_unfamiliar_v2` + `unleaked_locked_test_subset`, while keeping `independent_heldout_v2.json` completely untouched until Stage 6.
