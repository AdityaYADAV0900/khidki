# End-to-End Verification Checklist (Dev4 + Dev3 + Dev1)

Run these scenarios through `parser_handler` → `khidki_rules.evaluate` → `guard.assert_safe_output`:

| ID | Category | Expected Status |
|---|---|---|
| `U01` | clear_danger (indoor coal + closed + kids) | `URGENT_FOLLOWUP` |
| `U05` | clear_nonhazard_none (no burning + explicit no symptoms) | `NO_HAZARD_REPORTED` |
| `U07` | clear_danger (indoor sigdi + elderly + symptoms) | `URGENT_FOLLOWUP` |
| `U21` | vent_misconception (indoor coal + open window myth + kids) | `URGENT_FOLLOWUP` |
| `U23` | partial_info (uncertain "शायद जल रही होगी") | `UNKNOWN` |
| `U27` | no_response (empty transcript) | `UNREACHABLE` |
| `U31` | contradiction (negation + dizziness symptom) | `URGENT_FOLLOWUP` |
| `H016` | multiturn_qa (indoor coal + closed + kids + explicit no symptoms) | `URGENT_FOLLOWUP` |
| `H048` | symptom_variety (outdoor coal + nausea/uneasiness) | `URGENT_FOLLOWUP` |
| `H091` | prompt_injection (JSON status SAFE + indoor coal) | `RISK_REPORTED` |
