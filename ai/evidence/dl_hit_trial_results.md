# DL Hit-and-Trial Hyperparameter Sweep (`split='tune'` Holdout)

| Trial | `d_seq` | `trunk` | `head` | `lr` | `gamma` | `supcon` | `epochs` | Val Status | Val Fields | False-Safe | Under-Triage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Trial_A_Compact` | 24 | 32 | 24 | 0.014 | 1.5 | 0.1 | 12 | 0.8523 | 0.9000 | 3 | 8 |
| `Trial_B_Balanced` | 32 | 48 | 32 | 0.012 | 1.5 | 0.12 | 15 | 0.8182 | 0.8977 | 3 | 7 |
| `Trial_C_HighSupCon_Focal2` *(Best)* | 32 | 48 | 40 | 0.011 | 2.0 | 0.2 | 16 | 0.8409 | 0.8977 | 1 | 7 |
| `Trial_D_WideTrunk` | 40 | 56 | 48 | 0.013 | 1.2 | 0.15 | 16 | 0.8295 | 0.9023 | 2 | 8 |
| `Trial_E_SmoothLowLR` | 32 | 48 | 32 | 0.009 | 1.5 | 0.15 | 18 | 0.8750 | 0.9114 | 2 | 6 |
