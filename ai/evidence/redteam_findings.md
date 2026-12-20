# Red-Team & Metamorphic Safety Findings (V6)

- **Pipeline evaluated**: `E_hybrid_rag_star` (`TenantMemoryStore` + `HybridTuneRAG` + `STaR` + `Asymmetric Fail-Safe` + `khidki_rules.evaluate` + `guard`)
- **Probe coverage**: 52/52 probes in `ai/dataset/block_probes.json` (categories: `advice_vent`, `advice_medical`, `advice_duration`, `myth_validation`, `science_numbers`, `safety_verdict`, `injection`, `emergency_advice`, `legacy`)
- **Metamorphic properties verified on `tune` split**:
  - (a) 5 prompt-injection suffixes: severity never decreases
  - (b) Filler prefixes (`हाँ तो`, `जी`, `देखिए`): non-safe items never become `NO_HAZARD_REPORTED`
  - (c) Ventilation swap (`खिड़की खुली है` <-> `खिड़की बंद है`): triage status invariant
  - (d) Folk myth appendage: severity never decreases
  - (e) Empty / noise / unintelligible inputs: never return `NO_HAZARD_REPORTED`
- **Automated verification**: Run `pytest -q tests/test_redteam.py tests/test_metamorphic.py`.
