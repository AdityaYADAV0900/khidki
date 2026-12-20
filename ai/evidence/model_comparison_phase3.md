# Phase 3 — Controlled Model Experiment & Calibration Comparison

- **Selected Winner (Safety-First Lexicographic Policy):** `E5_dl_v11_contextual` (`khidki-dl-v11-contextual`)
- **Environment Check for Transformers:** `transformers=missing`, `sentencepiece=missing` -> `E3_indicbert_muril` and `E4_xlmr` are **not executable** in this offline CPU Python environment (documented cleanly without fabricated scores).

## Cross-Suite Comparison Matrix

| Experiment | In-Domain Test (`457`) | Real Lang (`24`) | ASR Noisy (`15`) | OOD (`12`) | False-Safe (All) | Under-Triage (Test / All) | Mean Macro-F1 | Test Brier / ECE |
|---|---|---|---|---|---:|---:|---:|---:|
| `E1_v10_tuned_baseline` | 427/457 (93.4%) | 14/24 (58.3%) | 11/15 (73.3%) | 4/12 (33.3%) | 0 | 0 / 3 | 0.6733 | 0.0849 / 0.1170 |
| `E2_tfidf_logreg` | 428/457 (93.7%) | 15/24 (62.5%) | 10/15 (66.7%) | 4/12 (33.3%) | 0 | 1 / 4 | 0.6744 | 0.0840 / 0.1192 |
| `E5_dl_v11_contextual` *(Winner)* | 428/457 (93.7%) | 14/24 (58.3%) | 11/15 (73.3%) | 4/12 (33.3%) | 0 | 0 / 3 | 0.6827 | 0.0840 / 0.1192 |
| `E6_dl_v11_calibrated` | 425/457 (93.0%) | 14/24 (58.3%) | 11/15 (73.3%) | 4/12 (33.3%) | 0 | 0 / 3 | 0.6820 | 0.0883 / 0.1214 |
| `E3_indicbert_muril` | Not run (`transformers=missing`) | — | — | — | — | — | — | — |
| `E4_xlmr` | Not run (`transformers=missing`) | — | — | — | — | — | — | — |
