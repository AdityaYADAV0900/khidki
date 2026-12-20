# Antigravity Prompt — Phase V3

## Task
Implement ai/khidki_ai/postprocess.py: apply(parsed: dict, conf_threshold: float|None=None, asr_confidence: float|None=None) -> dict (new dict, input not mutated). Rules, in order: R1 domain-normalise (unknown enum -> 'unknown'/null, strip keys not in schema, drop forbidden status-like keys). R2 effective_conf = min(confidence, asr_confidence if given). R3 no_response or unintelligible flag -> extraction_status 'failed' (facts left untouched; danger-direction facts are never nulled). R4 DANGER-DIRECTION facts are never nulled by R5/R6: symptoms_reported True; indoor_use True with a combustion source; occupants_at_risk True; combustion_source in {coal_brazier, wood_fire, charcoal, other_combustion}. R5 if effective_conf < threshold: SAFE-DIRECTION facts are nulled/unknown (symptoms_reported False, indoor_use False, occupants_at_risk False, combustion_source none/electric_heater) and listed in uncertain_fields. R6 if 'contradiction' in flags: safe-direction facts nulled (same list), danger-direction kept, and ventilation_reported set to 'unknown' (we cannot know which ventilation statement is right). R7 myth_belief/unsupported_request/dialect flags never change facts. R8 recompute extraction_status: 'complete' iff combustion_source!='unknown' and indoor_use is not None and symptoms_reported is not None, else 'partial' (or 'failed' per R3). R9 recompute uncertain_fields = sorted critical fields that are null/unknown plus any field nulled by R5/R6. Add tests: one test per rule; property tests over the full dataset gold (with random confidence 0..1 and random contradiction flag): (P1) apply never changes a danger-direction fact to null/safe; (P2) idempotent; (P3) severity(evaluate(apply(x))) >= severity(evaluate(x)) for every x (severity order URGENT_FOLLOWUP > RISK_REPORTED > UNKNOWN = UNREACHABLE > NO_HAZARD_REPORTED), i.e. post-processing can only make a result more cautious, never less. Do not modify parser.py except to call apply() at the end of parse().
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_ai/postprocess.py, ai/tests/test_postprocess.py, minimal call-site edit in ai/khidki_ai/parser.py`

## Verification Command
```
cd ai && python -m pytest -q tests/test_postprocess.py tests/test_parser.py
```

## Evidence Required
pytest output incl. property tests
