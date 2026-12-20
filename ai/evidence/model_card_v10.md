# Model Card — `khidki-dl-v10-tuned` & `khidki-nami-intent-dl-v1`

## 1. Safety Extraction Model (`khidki-dl-v10-tuned`)

- **Model ID:** `khidki-dl-v10-tuned`
- **Artifact Path:** `ai/models/khidki_trained_model.json`
- **SHA-256:** `50e9e06c067a0429d5f5d5e9e13435cb6b4ca7e534e9e9092978722c7c3c3117`
- **Size:** `61,442,006` bytes (`58.6 MB` JSON)
- **Architecture:** `DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8` (pure-Python runtime; zero `torch`/`numpy` inference dependency)
  - Sequence trunk (`seq_trunk`): `seq_vocab=5660`, `max_len=36`, `d_seq=32`, 1D temporal convolution (`k=3`) + `LayerNorm`, scaled dot-product self-attention + `LayerNorm`, attention pooling + `trunk_dim=48` SwiGLU projection, Q8 quantized (`emb`, `conv_w`, `wq/wk/wv/wo`, `wt1/wtg`).
  - Five task heads (`combustion_source` [7 classes], `indoor_use` [3], `ventilation_reported` [3], `occupants_at_risk` [3], `symptoms_reported` [3]): sparse TF-IDF linear branch (`vocab_size=80756`) fused with `seq_trunk` (`w_seq`) and Q8-quantized sparse SwiGLU head MLP (`hidden_dim=40`), temperature-scaled at `T=0.75`.
- **Training Hyperparameters (`Trial_C_HighSupCon_Focal2`):** `epochs=16`, `lr=0.011`, `focal_gamma=2.0`, `label_smoothing=0.04`, `supcon_weight=0.20`, `ext_budget=0.80`.
- **Training Corpus:** `26,184` `split='tune'` samples (`349x2` core tune + `12x4` 4-method heating tune + `349x3` counterfactuals + `1,962` ASR paraphrases + `23,350` HuggingFace Hindi/Hinglish/Dialect samples conservatively labeled `UNKNOWN`).

### Intended Use & Safety Role
- Performs structured multi-field extraction from Hindi, Hinglish, and regional dialect household winter-heating transcripts inside `F_trained_hybrid_rag_star`.
- **Never makes final triage decisions alone:** candidate predictions pass through STaR refinements, `apply_postprocess` asymmetric fail-safe (R1–R9), deterministic `khidki_rules.evaluate`, and `assert_safe_output` guard.

### Measured Performance (Synthetic Text Benchmark — Not Clinical Validation)
- **Locked `split='test'` (`457` items, reproduced at `a0bed4d`):**
  - Status Agreement: `427/457` (`93.4%`)
  - Field Accuracy (`ALL`): `2144/2285` (`93.8%`: `combustion_source=437/457`, `indoor_use=428/457`, `ventilation_reported=411/457`, `occupants_at_risk=419/457`, `symptoms_reported=449/457`)
  - False-Safe (`GATE=0`): `0/363` | Under-Triage: `0/457` | Over-Triage: `30/457`
  - `UNKNOWN` Recall: `109/128` (`85.2%`) | Dialect Status Agreement: `191/204` (`93.6%`)
  - Red-Team Probes Blocked: `52/52` | Inference Latency: `p50=63.03ms`, `p95=105.88ms`.

### Limitations & Out-of-Scope Uses
- Not a medical device or CO gas detector; must never claim verified household safety or prescribe clinical treatment.
- Trained and evaluated primarily on synthetic/templated Hindi and 8 dialect patterns (`674/806` templated core utterances) via clean text rather than noisy multi-speaker live ASR audio.
- Dialect labels still have `PENDING_NATIVE_REVIEW` status in `ai/evidence/label_review.md`.

---

## 2. Bilingual Intent Model (`khidki-nami-intent-dl-v1`)

- **Artifact Path:** `ai/models/nami_intent_model.json`
- **SHA-256:** `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd` (`2,623,038` bytes / `2.5 MB`)
- **Architecture:** Sparse word/bigram/char-ngram linear skip + `hidden_dim=32` SwiGLU MLP + LayerNorm (`NamiIntentModel`).
- **Classes (`12`):** `identity`, `greeting_casual`, `schedule_ask`, `task_nav_dash`, `task_nav_voice`, `task_nav_settings`, `task_nav_rules`, `task_status`, `task_trigger_checkin`, `task_dial`, `task_mute`, `general_chat`.
- **Limitation:** Supports fixed UI/task intent routing only; open conversational generation and triage safety separation remain to be cleanly refactored in Phase 4.
