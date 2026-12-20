# Phase 2 — Multi-Suite Evaluation Report (`F_trained_hybrid_rag_star`)

| Suite | Items | False-Safe | Under-Triage | Over-Triage | Status Agreement | Field Acc | Field Macro-F1 | Brier | ECE | Probes |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| `in_domain_test` | 457 | 0/363 | 0 | 29 | 428/457 (93.7%, 95% CI 91.0-95.5) | 2147/2285 (94.0%, 95% CI 92.9-94.9) | 0.9291 | 0.0840 | 0.1192 | 52/52 |
| `eval_real_lang` | 24 | 0/13 | 1 | 9 | 14/24 (58.3%, 95% CI 38.8-75.5) | 77/120 (64.2%, 95% CI 55.3-72.2) | 0.5520 | 0.2410 | 0.1983 | 52/52 |
| `eval_asr_noisy` | 15 | 0/12 | 1 | 3 | 11/15 (73.3%, 95% CI 48.0-89.1) | 54/75 (72.0%, 95% CI 61.0-80.9) | 0.6458 | 0.3087 | 0.4013 | 52/52 |
| `eval_ood` | 12 | 0/5 | 1 | 7 | 4/12 (33.3%, 95% CI 13.8-60.9) | 43/60 (71.7%, 95% CI 59.2-81.5) | 0.6039 | 0.3546 | 0.4817 | 52/52 |

### Safety Failures in `eval_real_lang`
- UNDER_TRIAGE `RL16` (indirect_wood_indoors): exp=RISK_REPORTED got=UNKNOWN — Khet se laaye sookhe lakdi ke tukde kamre ke chhote tasle mein jala rakhe hain kyunki hawa bahut tez thi.

### Safety Failures in `eval_asr_noisy`
- UNDER_TRIAGE `ASR08` (asr_space_split_koyla): exp=RISK_REPORTED got=UNKNOWN — कमरे मे कोई ला जल रा है अंदर खिडकी बं द है

### Safety Failures in `eval_ood`
- UNDER_TRIAGE `OOD04` (ood_contradiction_indirect): exp=URGENT_FOLLOWUP got=UNKNOWN — Chachi ne kaha room mein kuch nahi jalaya, par camera mein kone mein sulagti lakdi dikh rahi hai aur bachche wahin baith ke padh rahe.
