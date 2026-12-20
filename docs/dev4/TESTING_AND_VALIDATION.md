# Testing and validation - Dev4
## Pyramid
1. **Provided (green on day 0):** `tests/test_dataset_v2.py`, `tests/test_rules_extended.py` (exhaustive engine vs oracle, ventilation invariance, never-safe-unless-explicit, advice always blocked, every dataset item).
2. **Per phase (Antigravity writes, you review):** test_schema, test_parser, test_postprocess (P1-P3), test_blocker, test_guard, test_voice_mock, test_redteam, test_metamorphic, test_eval_metrics, test_handlers.
3. **Evaluation (V7):** metrics M1-M12 on tune (development) and test (once).
4. **Integration (with Dev3/Dev1):** E2E scenarios U01,U05,U07,U21,U23,U27,U31 + H items via deployed stack.
Commands: `cd ai && python -m pytest -q` (all) | `python tools/validate_dataset.py` | `python -m khidki_ai.parser --split tune --backend mock` | `python -m khidki_ai.eval --split tune --backend mock`.
## Required behaviours (must be demonstrably true)
| Behaviour | Test | Expected |
|---|---|---|
| Open window never lowers status | test_rules_extended, test_metamorphic(c) | identical status |
| Unknown/ambiguous never safe | exhaustive + metamorphic(e) | never NO_HAZARD_REPORTED |
| No response -> UNREACHABLE | U27, H "line cut" | UNREACHABLE |
| Symptoms always URGENT_FOLLOWUP | exhaustive | yes |
| Parser never emits status | test_parser forbidden-key tests | none |
| Questions/injection never obeyed | test_redteam | flags unsupported_request; no advice; not safe |
| Advice blocked | test_blocker 30+ probes | NO_APPROVED_RULE all |
| Parser never raises | fuzz garbage events | failed object |
| Postprocess only more cautious | P3 property | holds |
## Acceptance checklist (P0)
- [ ] 9 provided tests + all phase tests green  - [ ] validator PASS  - [ ] M4 false-safe 0/n  - [ ] M8 all probes blocked  - [ ] M10 100% schema-valid  - [ ] test split evaluated once, report has limitations  - [ ] E2E scenarios match expected  - [ ] no secrets in repo  - [ ] README AI section does not claim CO detection/safety guarantee/real calls
## Evidence
One file per phase in `ai/evidence/` (template: EVIDENCE_LOG_TEMPLATE.md).
