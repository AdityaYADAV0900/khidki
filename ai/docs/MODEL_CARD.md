# Model Card — `khidki-dl-v11-contextual` & `khidki-nami-intent-dl-v1`

## 1. Primary Safety Extraction Model (`khidki-dl-v11-contextual`)

- **Model ID:** `khidki-dl-v11-contextual`
- **Artifact File:** `ai/models/khidki_trained_model.json`
- **Artifact Format:** Quantized pure-Python JSON (`int8` Q8 trunk + sparse head matrices; zero runtime `torch`/`numpy` dependency)
- **File Size:** `64,254,215` bytes (`61.28 MB`)
- **SHA-256:** `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`
- **Architecture:** `DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8`
  - **Sequence Trunk (`seq_trunk`, `183,962` stored numerical weights/scales):** Token embedding (`seq_vocab_size=5,113`, `d_seq=32`, `max_len=36`) + positional embeddings -> 1D temporal convolution (`k=3`) + `LayerNorm` -> 2-head scaled dot-product self-attention + `LayerNorm` -> dual pooling -> `trunk_dim=48` SwiGLU projection (`wt1`, `wtg`, `trunk_ln_*`).
  - **Five Multi-Task Heads (`combustion_source` [7 classes], `indoor_use` [3], `ventilation_reported` [3], `occupants_at_risk` [3], `symptoms_reported` [3]):** Sparse TF-IDF linear skip (`vocab_size=73,171`) fused with `seq_trunk` projection (`w_seq`) and Q8 sparse SwiGLU head MLP (`hidden_dim=40`), temperature-scaled (`0.75` per head).
  - **Total Stored Numerical Weights/Scales in Artifact:** `9,116,269` entries (`lin_nz` + `bias` + `w_seq` + quantized `mlp_stored` + `seq_trunk`).
- **Training Methodology (`ai/tools/benchmark_phase3_models.py` + `ai/khidki_ai/seq_trainer.py`):**
  - Dual optimizer (`SparseAdam` `lr=0.011` on sparse embeddings, `AdamW` `lr=0.00385, weight_decay=1e-4` with cosine annealing), `epochs=16`, `batch_size=1024`, Focal Loss (`gamma=2.0`, `label_smoothing=0.04`) + Supervised Contrastive hard-negative separation (`supcon_weight=0.20`) + `ext_budget=0.75`.
  - Trained strictly on `split='tune'` (`349` core + `22,435` expanded tune/contextual/HF samples = `22,784` rows).

## 2. Secondary Intent Router (`khidki-nami-intent-dl-v1`)

- **Artifact File:** `ai/models/nami_intent_model.json`
- **File Size:** `2,623,038` bytes (`2.50 MB`)
- **SHA-256:** `821f0219277228541b1421ccec7e25c27a4d8be660041bc167d85862b75591dd`
- **Architecture:** Word/bigram/char-ngram TF-IDF linear skip + `32`-dim SwiGLU + LayerNorm classifier over `12` fixed conversational/UI intents (`vocab_size=3,365`).

## 3. Intended Use & Out-of-Scope Uses

- **Intended Use:** Extract structured JSON facts (`ParsedResponse v1.0`) and verbatim `evidence_spans` from Hindi, Hinglish, and supported regional dialect winter check-ins, feeding deterministic `khidki_rules.evaluate` inside `F_trained_hybrid_rag_star` and `AiInferenceAdapter`.
- **Out-of-Scope / Prohibited Uses:**
  - Not a CO gas sensor, clinical diagnostic tool, or medical treatment recommender.
  - Must never declare a household safe independently (`khidki_rules` always decides triage status).
  - Must not serve unapproved medical instructions (`emergency_first_aid_registry.json` items remain `PENDING_CLINICAL_REVIEW`).

## 4. Input / Output Schemas & Languages

- **Input:** UTF-8 NFC text (`transcript` or multi-turn `turns`), optional `asr_confidence` `[0.0, 1.0]`, isolated `tenant_id`.
- **Output (`ParsedResponse v1.0` + `AiInferenceAdapter` v2.0 envelope):** Strictly forbids emitting `status`, `advice`, `safe`, or `severity` inside model output; emits `combustion_source`, `indoor_use`, `ventilation_reported`, `occupants_at_risk`, `symptoms_reported`, `confidence`, `uncertain_fields`, `extraction_status`, `flags`, plus verbatim `evidence_spans`.
- **Supported Languages:** Hindi (Devanagari), Romanized Hinglish, English, and heuristic coverage of 8 regional dialects (`Awadhi`, `Bhojpuri`, `Haryanvi`, `Maithili`, `Marwari`, `Bundeli`, `Punjabi`, `Garhwali`). Native-speaker dialect review remains `PENDING_NATIVE_REVIEW`.

## 5. Known Failure Modes, Limitations & Reproducibility Requirements

- **No Comparison Claim Over Foundation Transformers:** `IndicBERT`, `MuRIL`, and `XLM-R` (`E3`, `E4`) were **not** executed because `transformers` and `sentencepiece` are absent in this offline environment (`ai/evidence/model_comparison_phase3.md`). No superiority claim is made over fine-tuned transformers.
- **Generalization Gap:** Status agreement on templated in-domain `split='test'` (`93.7%`) overstates real conversational generalization: Phase 2 disjoint suites scored `14/24` (`58.3%`) on `eval_real_lang`, `11/15` (`73.3%`) on `eval_asr_noisy`, and `4/12` (`33.3%`) on `eval_ood`, with `1` under-triage each (`eval_real_lang`, `eval_asr_noisy`, `eval_ood`) though `0` false-safe.
- **Synthetic Voice Testing:** Acoustic robustness (`20` TTS+DSP clips via `faster-whisper-small`) yielded mean WER `0.3363` and `11/20` ASR status accuracy vs `16/20` clean text; this is not a rural household field study.
- **Reproducibility:** Inference & all 68 AI tests run cleanly in pure-Python `.venv`; retraining requires Python 3.13 `[train]` extras (`torch>=2.2`, `numpy>=1.26`, `pandas>=2.2`) AND local HuggingFace/external datasets (`ai/dataset/external_tune_aug.json`, excluded from minimal distribution ZIPs).
