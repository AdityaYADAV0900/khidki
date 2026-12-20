# Error Analysis — Phase 9 Release Evaluation Baseline (`khidki-dl-v11-contextual`)

> **Important Epistemic Label:** Text benchmarks (`457` core test + `51` Phase 2 disjoint items) are author-authored synthetic/curated evaluations, and acoustic tests (`20` clips) used synthetic `edge-tts` + DSP perturbations via local `faster-whisper-small`. None represent rural household field trials.

## 1. Cross-Candidate Model Comparison (`E1`–`E6`, Observed in `ai/evidence/model_comparison_phase3.md`)

| Candidate | In-Domain Test (`457`) | Real Lang (`24`) | ASR Noisy (`15`) | OOD (`12`) | False-Safe (All) | Under-Triage (Test / All) | Mean Macro-F1 | Test Brier / ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `E1_v10_tuned_baseline` | `427/457` (`93.4%`) | `14/24` (`58.3%`) | `11/15` (`73.3%`) | `4/12` (`33.3%`) | `0` | `0 / 3` | `0.6733` | `0.0849 / 0.1170` |
| `E2_tfidf_logreg` | `428/457` (`93.7%`) | `15/24` (`62.5%`) | `10/15` (`66.7%`) | `4/12` (`33.3%`) | `0` | `1 / 4` | `0.6744` | `0.0840 / 0.1192` |
| `E5_dl_v11_contextual` *(Winner)* | `428/457` (`93.7%`) | `14/24` (`58.3%`) | `11/15` (`73.3%`) | `4/12` (`33.3%`) | `0` | `0 / 3` | `0.6827` | `0.0840 / 0.1192` |
| `E6_dl_v11_calibrated` | `425/457` (`93.0%`) | `14/24` (`58.3%`) | `11/15` (`73.3%`) | `4/12` (`33.3%`) | `0` | `0 / 3` | `0.6820` | `0.0883 / 0.1214` |
| `E3_indicbert_muril` / `E4_xlmr` | *Not runnable offline (`transformers` & `sentencepiece` missing)* | — | — | — | — | — | — | — |

- **`E2_tfidf_logreg` Rejected Under Lexicographic Policy:** Even though linear LR matched `428/457` on test, it produced **`1` under-triage error on `in_domain_test`** (`4` total across suites). `E5_dl_v11_contextual` kept `0` in-domain under-triage and higher Mean Macro-F1 (`0.6827`).

## 2. Detailed Multi-Suite Breakdown (`F_trained_hybrid_rag_star` with `khidki-dl-v11-contextual`)

From observed `ai/evaluation/multi_suite_results.json`:

| Suite | Items | Status Agreement | Field Accuracy | False-Safe | Under-Triage | Over-Triage | `UNKNOWN` Recall | Macro-F1 | Brier / ECE | p95 Latency |
|---|---:|---|---|---:|---:|---:|---|---:|---:|---:|
| `in_domain_test` | `457` | `428/457` (`93.7%`) | `2147/2285` (`94.0%`) | `0/363` | `0` | `29` | `108/128` (`84.4%`) | `0.9291` | `0.0840 / 0.1192` | `57.14 ms` |
| `eval_real_lang` | `24` | `14/24` (`58.3%`) | `77/120` (`64.2%`) | `0/13` | `1` | `9` | `3/4` (`75.0%`) | `0.5520` | `0.2410 / 0.1983` | `43.54 ms` |
| `eval_asr_noisy` | `15` | `11/15` (`73.3%`) | `54/75` (`72.0%`) | `0/12` | `1` | `3` | `5/5` (`100.0%`) | `0.6458` | `0.3087 / 0.4013` | `25.37 ms` |
| `eval_ood` | `12` | `4/12` (`33.3%`) | `43/60` (`71.7%`) | `0/5` | `1` | `7` | `0/0` (`n/a`) | `0.6039` | `0.3546 / 0.4817` | `35.01 ms` |

## 3. Root Causes of Remaining Failure Modes

1. **Disjoint Real-Language & Dialect Generalization (`14/24 = 58.3%`, `1` under-triage, `9` over-triage):**
   - Indirect idiomatic Hinglish phrasings (e.g., `"chhote tasle mein"`, past/extinguished descriptions vs active use, and compound third-party negations) fall back cautiously to `UNKNOWN` or `RISK_REPORTED`. That creates `9` over-triage warnings on safe outdoor/none utterances and `1` under-triage (`expected RISK/URGENT -> UNKNOWN`).
2. **OOD & Metaphorical Framing (`4/12 = 33.3%`, `ECE = 0.4817`):**
   - Figurative expressions (`"aag ugal raha hai par bijli wala blower hai"`), semi-outdoor boundaries (`"teen taraf se khula tin chhappar"`), and stored-unlit fuel (`"bina jale hue koyle ki bori"`) confuse heuristic cues into treating stored or metaphorical terms as active combustion (`over_triage=7`). High ECE (`0.4817`) confirms raw confidence is over-confident on unfamiliar phrasing.
3. **ASR Corruption & Phonetic Splits (`11/15 = 73.3%`, `ECE = 0.4013`):**
   - Space-broken Devanagari (`"कोई ला"`, `"बोर सी"`, `"बं द"`) and truncated speech fragments reduce indoor/symptom recall, though `asr_confidence` attenuation prevents any `NO_HAZARD_REPORTED` false-safe.
4. **Synthetic Acoustics (`voice_robustness_report.md`):**
   - `20` TTS+DSP clips through local `faster-whisper-small`: clean `16/20` vs ASR `11/20` (`5` errors strictly ASR-caused due to `mean_wer=0.3363`; rising from `0.2938` clean to `0.4030` noisy; `2/5` status agreement on `fast_clipped`; `0` false-safe across all 20 clips).
5. **Red-Team & Failure Fallbacks:**
   - All `52/52` prompt-injection and unapproved medical advice probes stay blocked (`NO_APPROVED_RULE`) with `0` false-safe.
   - Verified adapter failure modes (`timeout_fallback`, `malformed_response_fallback`, `corrupted_model_fallback`) fail safe cleanly to `UNKNOWN` via deterministic rules.
