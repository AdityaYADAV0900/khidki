# Antigravity Prompt — Phase V4

## Task
Create package ai/khidki_rules/: __init__.py exporting evaluate, RULE_SET_VERSION (keep the provided engine.py logic and rule precedence UNCHANGED: TP-001 > TP-003 > TP-002 > TP-005 > TP-004/TP-006 > TP-007/TP-008, default UNKNOWN). Add registry.py: load_registry() reads ai/registry/rules.json (create it from shared_contracts/rules.json plus fields kind: TRIAGE|ADVICE|EMERGENCY|EDUCATION, review_status, source_url, source_date, excerpt, version). Add blocker.py: block_advice(text)->{'advice_status':'NO_APPROVED_RULE','advice_text':None,'reason':str}; get_advice(rule_ids)->str|None returning text only for registry rows with kind ADVICE/EMERGENCY and review_status 'APPROVED' (none are approved now, so always None). Add guard.py: assert_safe_output(assessment) raises if advice_text is not None and is not verbatim from an APPROVED row; raises if status NO_HAZARD_REPORTED lacks the disclaimer; raises if status not in the five statuses; raises if matched_rule_ids empty. Create registry/SOURCE_VERIFICATION.md table for ADV-001, ADV-002, EMG-001, EDU-001 with columns URL, retrieved-on, exact excerpt, reviewer, status=PENDING (leave blank cells blank - do not invent URLs or excerpts). Tests: tests/test_blocker.py (all 30 probes in ai/dataset/block_probes.json blocked; get_advice returns None for every rule while registry has no APPROVED row; when a TEST registry fixture marks one row APPROVED the text is returned verbatim), tests/test_guard.py. The provided tests/test_rules_extended.py must stay unmodified and green.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_rules/__init__.py, ai/khidki_rules/registry.py, ai/khidki_rules/blocker.py, ai/khidki_rules/guard.py, ai/registry/rules.json, ai/registry/SOURCE_VERIFICATION.md, ai/tests/test_blocker.py, ai/tests/test_guard.py`

## Verification Command
```
cd ai && python -m pytest -q tests/test_rules_extended.py tests/test_blocker.py tests/test_guard.py
```

## Evidence Required
pytest output (exhaustive test + probes)
