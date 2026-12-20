# Model & Dataset Reference (`MODEL_AND_DATASET_REFERENCE.md`)

---

## 1. Delivered Model Artifacts

| Model ID | Path | Size / SHA-256 | Role & Deployment Status |
|---|---|---|---|
| **`khidki-dl-v11-contextual`** | `ai/models/khidki_trained_model.json` | `64,254,215` B (`61.28 MB`) / `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **Selected Default Production Model** (bundled in `khidki_ai_layer_v2_1_rc.zip`) |
| **`khidki-dl-v12-experimental`** | `ai/models/khidki_dl_v12_experimental.json` | `74,432,729` B (`70.98 MB`) / `58906bea4531415065da9dbeace79f8d3951ed5859b9d8416c7a796cbd35bfe0` | **Opt-In Generalization Candidate** (`AiInferenceAdapter(model_path=...)`; excluded from default Lambda ZIP to stay compact) |
| **`khidki-nami-intent-dl-v1`** | `ai/models/nami_intent_model.json` | `2,623,038` B (`2.50 MB`) / `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` | **Active Conversational Intent Router** (`12` intents; bundled in `v2.1.0-rc1`) |

### Observed Benchmark Comparison (`Post-Stage-3B`, Adapter `v2.0` vs Isolated NN)

| Suite (`n`) | `v11` Adapter `ok/n` (`fs / ut / h2u`) | `v12_exp` Adapter `ok/n` (`fs / ut / h2u`) | `v11` Isolated Acc (`ECE`) | `v12_exp` Isolated Acc (`ECE`) |
|---|---:|---:|---:|---:|
| `core_group_tune_dev` (`39`) | `39/39` (`100.0%`) (`0/0/0`) | `39/39` (`100.0%`) (`0/0/0`) | `39/39` (`0.008`) | `36/39` (`0.078`) |
| `dev_unfamiliar_v2` (`60`) | `32/60` (`53.3%`) (`0/5/5`) | **`34/60` (`56.7%`) (`0/5/4`)** | `34/60` (`0.264`) | **`48/60` (`0.108`)** |
| `unleaked_locked_test_subset` (`178`) | **`167/178` (`93.8%`) (`0/0/0`)** | `165/178` (`92.7%`) (`0/1/1`) | `138/178` (`0.134`) | `135/178` (`0.100`) |
| `in_domain_test_full` (`457`) | **`437/457` (`95.6%`) (`0/0/0`)** | `432/457` (`94.5%`) (`0/1/1`) | `399/457` (`0.061`) | `381/457` (`0.059`) |
| `eval_real_lang` (`24`) | `19/24` (`79.2%`) (`0/0/0`) | `19/24` (`79.2%`) (`0/0/0`) | `7/24` (`0.515`) | **`15/24` (`0.192`)** |
| `eval_asr_noisy` (`15`) | `13/15` (`86.7%`) (`0/0/0`) | `13/15` (`86.7%`) (`0/0/0`) | `7/15` (`0.344`) | **`12/15` (`0.120`)** |
| `eval_ood` (`12`) | `4/12` (`33.3%`) (`0/1/1`) | `4/12` (`33.3%`) (`0/1/1`) | `1/12` (`0.736`) | **`3/12` (`0.607`)** |
| `independent_heldout_v2` *(Retrospective Only)* (`100`) | `66/100` (`66.0%`) (`0/6/4`) | **`67/100` (`67.0%`) (`0/5/2`)** | `51/100` (`0.314`) | **`68/100` (`0.157`)** |

- **`v11` Default Latency & Memory:** Cold init `4.42s`, RSS `737.98 MB`, warm `p50=32.57–48.88 ms`, `p95=36.90–82.53 ms`.
- **`NamiIntentModel`:** `13/14` (`92.9%`) on bilingual intent queries.

---

## 2. Dataset Provenance & Explicit Limitations

- **Core Dataset (`ai/dataset/utterances.json`, SHA-256 `f5baaecef...`):** `806` rows (`349` `tune` / `457` `test`). **Known limitation:** `utterances.json` shares `101` template families between `tune` and `test`, inflating `in_domain_test_full` accuracy (`95.6%`). Use `unleaked_locked_test_subset` (`178` items), `eval_real_lang` (`24`), `eval_asr_noisy` (`15`), `eval_ood` (`12`), and `dev_unfamiliar_v2` (`60`) for realistic generalization tracking.
- **Clean Stage 2 Splits (`ai/dataset/v2_clean/`):** `core_group_split.json` (`341/39/178`), `train_hinglish_balanced.json` (`1,880` rows balancing Devanagari/Latin), `dev_unfamiliar_v2.json` (`60`), and `independent_heldout_v2.json` (`100`, **retrospective** since inspected in Phase 12). Zero of these dev/locked eval datasets are bundled in `khidki_ai_layer_v2_1_rc.zip` (packaged `utterances.json` inside the ZIP contains strictly the `349` `tune` rows).
- **Pending Human Audits:** Regional dialect framing (`ai/evidence/label_review.md`) remains `PENDING_NATIVE_REVIEW`; emergency advice entries (`FA-001`..`FA-008`) remain `PENDING_CLINICAL_REVIEW`.
