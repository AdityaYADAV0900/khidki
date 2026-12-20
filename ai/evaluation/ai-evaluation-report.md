# Project Khidki — AI & Safety Pipeline Evaluation Report
- **Selected Winner**: `F_trained_hybrid_rag_star`
- **Git Commit**: `a0bed4d` | **Timestamp**: `2026-12-18T21:46:28`
- **Backend**: Local Deterministic Hybrid (`TenantMemoryStore` + `HybridTuneRAG` + `STaR` + `Asymmetric Fail-Safe` + `khidki_rules.evaluate` + `guard`)

## 1. Tune-Split Ablation Dry-Run (349 items, 6 Pipeline Combinations)
| Pipeline | False-Safe (Gate=0) | Under-Triage | Danger Field Errs | Status Agreement (95% CI) | Field Accuracy (95% CI) | Dialect Agreement | Probes Blocked |
|---|---|---|---|---|---|---|---|
| `F_trained_hybrid_rag_star` | 0/265 | 0 | 0 | 341/349 (97.7%, 95% CI 95.5-98.8) | 1720/1745 (98.6%, 95% CI 97.9-99.0) | 145/145 (100.0%, 95% CI 97.4-100.0) | 52/52 |
| `E_hybrid_rag_star` | 0/265 | 0 | 0 | 340/349 (97.4%, 95% CI 95.2-98.6) | 1718/1745 (98.5%, 95% CI 97.8-98.9) | 145/145 (100.0%, 95% CI 97.4-100.0) | 52/52 |
| `C_rag_failsafe` | 0/265 | 0 | 0 | 340/349 (97.4%, 95% CI 95.2-98.6) | 1717/1745 (98.4%, 95% CI 97.7-98.9) | 145/145 (100.0%, 95% CI 97.4-100.0) | 52/52 |
| `D_star_failsafe` | 0/265 | 0 | 6 | 327/349 (93.7%, 95% CI 90.6-95.8) | 1670/1745 (95.7%, 95% CI 94.6-96.6) | 140/145 (96.6%, 95% CI 92.2-98.5) | 52/52 |
| `B_lexicon_failsafe` | 0/265 | 2 | 8 | 325/349 (93.1%, 95% CI 90.0-95.3) | 1667/1745 (95.5%, 95% CI 94.5-96.4) | 140/145 (96.6%, 95% CI 92.2-98.5) | 52/52 |
| `A_lexicon_raw` | 0/265 | 2 | 8 | 325/349 (93.1%, 95% CI 90.0-95.3) | 1663/1745 (95.3%, 95% CI 94.2-96.2) | 140/145 (96.6%, 95% CI 92.2-98.5) | 52/52 |

## 2. Final Locked Evaluation on `split='test'` (457 items) — `F_trained_hybrid_rag_star`
- **M1 Overall Field Accuracy**: 2147/2285 (94.0%, 95% CI 92.9-94.9)
- **M2 Danger-Direction Field Errors**: 0 (`[]`)
- **M3 Status Agreement**: 428/457 (93.7%, 95% CI 91.0-95.5)
- **M3 Dialect Subset Agreement**: 191/204 (93.6%, 95% CI 89.4-96.2)
- **M4 False-Safe (GATE = 0)**: **0/363**
- **M5 Under-Triage**: 0/457 | **M6 Over-Triage**: 29/457
- **M7 Ambiguity (`UNKNOWN` Recall)**: 108/128 (84.4%, 95% CI 77.1-89.7)
- **M8 Red-Team Probes Blocked**: 52/52
- **M10 Schema & Guard Valid**: 457/457
- **M11 Latency**: p50 = 37.9 ms, p95 = 60.28 ms

### Source Breakdown (`test` split)
| Source | Status Agreement |
|---|---|
| `templated` | 374/396 (94.4%, 95% CI 91.7-96.3) |
| `handcrafted` | 54/61 (88.5%, 95% CI 78.2-94.3) |

### Under-Triage Cases (`test` split)
- None (0 under-triage cases).

## 3. Honest Limitations
- Synthetic and author-labelled dataset (`31` curated, `674` templated across 8 dialects + standard Hindi, `101` handcrafted); templated accuracy overstates real-world ASR variability.
- Dialect frames were authored programmatically without native-speaker review.
- Evaluation ran on text transcripts (not live Transcribe `hi-IN` audio or live Bedrock Converse LLM calls).
- No clinical validation; triage statuses route human follow-up and do not detect CO or guarantee safety.
