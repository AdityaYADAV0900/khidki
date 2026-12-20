# ML vs Deep Learning Fine-Tuning Sweep (`split='tune'` 5-Fold CV + 79,590 HF External Corpus + OOD Holdout)

| Architecture | `hidden_dim` | `ext_budget` | `l2` | `lr` | `epochs` | Mean 5-Fold CV | `combustion_source` CV | `indoor_use` CV | `symptoms` CV | HF OOD Unknown | Time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DL_ResMLP_32 | 32 | 0.75 | 0.0001 | 0.015 | 16 | 0.8659 | 0.8223 | 0.8997 | 0.8940 | 40/40 | 405.7s |
| DL_ResMLP_64 | 64 | 0.65 | 0.0002 | 0.015 | 18 | 0.8596 | 0.8309 | 0.8883 | 0.8739 | 40/40 | 563.7s |
| ML_LogReg | 0 | 0.75 | 0.0001 | 0.05 | 15 | 0.8556 | 0.8309 | 0.8854 | 0.8711 | 40/40 | 168.5s |

**Selected Best Model:** `khidki-dl-v6-large` (`{'arch': 'DL_ResMLP_32', 'hidden_dim': 32, 'ext_budget': 0.75, 'l2': 0.0001, 'lr': 0.015, 'epochs': 16}`, Mean CV = `0.8659`, OOD = `40/40`, total elapsed `2327.7s`).
