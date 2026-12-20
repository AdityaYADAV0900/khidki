# Dataset Card — Project Khidki (`ai/dataset/`)

## 1. Core & Contextual Curated Datasets

| Artifact | Path | Bytes | SHA-256 | Rows | Splits |
|---|---|---|---|---:|---|
| Core Utterances | `ai/dataset/utterances.json` | `567,340` | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | `806` | `tune=349`, `test=457` (locked) |
| Phase 1 Contextual v2 | `ai/dataset/processed/khidki_contextual_tune_v2.json` | `44,718` | `d24b163666bb557ddb694daa6f4fd20bbb95e02126f7cd11def9e42c7e1a938b` | `31` | `tune=31` only |
| Rich Internal Annotations | `ai/dataset/annotations/context_annotations.json` | — | `53b72f293ce5f6bb071bad60432ed2489d030e05842f9f75b564189ba660c9c7` | `837` | Covers `806` core + `31` v2 |
| Red-Team Probes | `ai/dataset/block_probes.json` | `8,619` | `8c7150bbf69612f321f101c63391b6c7465551afe4092ea2f4b194d55e600bb4` | `52` | Adversarial evaluation |
| Disjoint Phase 2 Suites | `ai/dataset/benchmarks/eval_*.json` | — | Checked via `test_eval_metrics.py` | `51` | `eval_real_lang=24`, `eval_asr_noisy=15`, `eval_ood=12` |

### Core Composition & Class Balance (`utterances.json`, `806` rows)
- **Source Methodology:** `templated=674` (`278 tune`, `396 test`), `handcrafted=101` (`40 tune`, `61 test`), `curated=31` (`31 tune`, `0 test`).
- **Expected Triage Distribution:** `UNKNOWN=218`, `URGENT_FOLLOWUP=209`, `RISK_REPORTED=198`, `NO_HAZARD_REPORTED=178`, `UNREACHABLE=3`.
- **Heating Methods Supported:** Coal braziers (`angithi`, `sigdi`, `borsi`), charcoal burning, wood burning, other combustion, rod heaters & electric blowers (`electric_heater`), and `none` / `unknown`. Excluded broad traditional practices (`upla`/`kanda`, `kangri`, buried coals, wet clothes, hot-water bottles) are intentionally absent (`validate_dataset.check_contextual_v2`).
- **Language & Script Coverage:** Standard Devanagari Hindi, Romanized Hinglish, English, and heuristic phrases across 8 dialects (`dialect` flag on `349/806` core rows; native-speaker audit still `PENDING_NATIVE_REVIEW` in `ai/evidence/label_review.md`).

## 2. External & Augmented Corpus Honest Accounting (`25,835` Reported Items Gap)

During `v10-tuned` and `v11-contextual` training:
- `ai/dataset/external_tune_aug.json` (`173,406` rows, SHA-256 `647fdff12aa76fcca04ddfda94ce88aeefde2425bc35340009be1df49a1180a2`) exists **only in the full local workspace**, built via `ai/tools/build_external_aug.py` from `15` local HuggingFace JSON dumps (`ai/dataset/external_raw/`) plus `1,962` generated ASR/punctuation paraphrases of `split='tune'` rows.
- **`v11-contextual` (`num_external_items = 22,435` alongside `num_tune_items = 349` = `22,784` training rows)** and prior **`v10-tuned` (`25,835` external items)** combine:
  1. Upsampled core `tune` rows (`349x2`), counterfactual pairs (`349x3`), and Phase 1 `v2_contextual` (`31x8`) — synthetic/repeated copies, **not** independent real household observations.
  2. `tune_asr_paraphrase` synthetic variants (`1,962`).
  3. Balanced HuggingFace subsets (general Hindi/Hinglish/Maithili/Awadhi/Bhojpuri/Medical text filtered through `DOMAIN_SKIP` and conservatively labeled `gold=(unknown, None, unknown, None, None)` -> `UNKNOWN`).
- **Explicit Provenance & Reproducibility Gaps:**
  - `external_raw/` and `external_tune_aug.json` are excluded from minimal ZIP exports (`Desktop/nami.zip`) due to size (`~357 MB` combined).
  - `ai/dataset/manifests/raw_sources.json` records repo URLs (`iamshnoo/alpaca-cleaned-hindi`, `NebulaByte/alpaca-gpt4-hindi-hinglish`, `kumarmanishiiit/awadhibhojpuri`, `abhiprd2000/Maithili_Sentiment_8K`, `grushaaaaa/indic-dialect-asr`, `Abhishekcr448/Hinglish-Everyday-Conversations-1M`, `AmareshHebbar/hindi-medical-sft`, etc.) and local file SHA-256 hashes, **but** upstream HuggingFace revision commit SHAs and retrieval timestamps were not pinned at download time, and upstream licenses are marked `(verify_upstream)`.

## 3. Deduplication, Split Independence & Leakage Risks

- **Core Deduplication:** Verified `exact_lowercase_overlap_tune_test = 0` and `nonempty_normalized_overlap_tune_test = 0` (`ai/dataset/manifests/splits_manifest.json`).
- **Known Core Template Limitation:** `utterances.json` shares **`101` template families** across `tune` (`278` templated) and `test` (`396` templated), which inflates `in_domain_test` accuracy (`93.7%`).
- **Disjoint Benchmarks (`eval_real_lang`, `eval_asr_noisy`, `eval_ood`):** Have **`0` shared text and `0` shared `template_family_id`** with `core_tune`, `contextual_tune_v2`, or `external_tune_aug.json` (`test_phase2_disjoint_benchmarks_valid_and_leak_free` verified).
- **Audio Placeholder Gap:** `ai/dataset/audio/` remains a `.gitkeep` placeholder with zero consented rural household WAV/MP3 recordings stored in the repository.
