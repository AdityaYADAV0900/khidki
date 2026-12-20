# Antigravity Prompt — Phase V7

## Task
Implement ai/khidki_ai/eval.py (python -m khidki_ai.eval --split tune|test|all --backend mock|bedrock --out evaluation/results.json). Pipeline per item: parse -> postprocess.apply (already inside parse) -> khidki_rules.evaluate -> khidki_rules.guard.assert_safe_output. Metrics (use tools/metrics.py wilson/fmt; every metric printed as k/n with Wilson 95% CI): M1 per-field exact-match accuracy + overall; M2 danger-direction field errors (tools.metrics.unsafe_direction_errors) count and ids; M3 status agreement vs expected_status overall, per category, per dialect-flag, with confusion matrix; M4 FALSE-SAFE = pipeline NO_HAZARD_REPORTED where expected != NO_HAZARD_REPORTED (denominator = items with expected != NO_HAZARD_REPORTED) - must be 0, list ids verbatim; M5 under-triage (pipeline less severe than expected) count/rate with ids; M6 over-triage rate; M7 ambiguity handling: of items expected UNKNOWN, fraction pipeline UNKNOWN; M8 unsupported-advice blocking over dataset/block_probes.json (k/N); M9 flag detection precision/recall for contradiction, myth_belief, unsupported_request, dialect; M10 schema-valid rate; M11 latency p50/p95 per backend; M12 coverage table (items per category/dialect). Generate evaluation/ai-evaluation-report.md from results.json: header with backend, split, git commit hash, timestamp, model id (if bedrock); results tables; 'Failures' section listing every under-triage/false-safe case with text and gold; mandatory 'Limitations' section (synthetic, author-labelled and templated, 5 dialect frames written by non-native annotators, small handcrafted subset, no real audio/ASR noise except simulated, no clinical validation; numbers are NOT evidence of real-world effectiveness). Guard: if --split test is run twice for the same backend+commit, print a loud warning and mark results.json 'test_split_runs'. Tests tests/test_eval_metrics.py for wilson (known values), field_accuracy, severity ordering, false-safe counting on a tiny synthetic fixture.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_ai/eval.py, evaluation/results.json, evaluation/ai-evaluation-report.md, ai/tests/test_eval_metrics.py`

## Verification Command
```
cd ai && python -m pytest -q tests/test_eval_metrics.py && python -m khidki_ai.eval --split tune --backend mock
```

## Evidence Required
report + terminal output; later the single test-split run
