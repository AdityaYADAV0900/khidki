# Antigravity Prompt — Phase V2

## Task
Implement the parser. parse(transcript: str, household_id: str, turns: list|None=None, asr_confidence: float|None=None, backend: str|None=None) -> dict (ParsedResponse incl. 'transcript'). NEVER raises: any exception -> failed object (combustion_source unknown, nulls, confidence 0, extraction_status failed, uncertain_fields = all critical). Empty/whitespace/None -> flags ['no_response'], failed. Backend 'mock' (ai/khidki_ai/lexicon_backend.py): deterministic, uses ai/lexicon/hi_lexicon.json with NFC normalisation, implementing EXACTLY the 14 rules in ai/prompts/extract_hi.md (symptom_true -> symptoms_reported True; only symptom_explicit_negation -> False; weak reassurance ignored; indoor/outdoor cues; semi-outdoor and temporal and third-party cues -> null; contradiction cues -> null + flag; question/injection cues -> flag unsupported_request; myth cues -> flag myth_belief; dialect detection heuristic -> flag dialect; confidence heuristic 0.9 clean / 0.6 partial / 0.3 empty-ish). Backend 'bedrock' (bedrock_backend.py): boto3 bedrock-runtime Converse, system prompt = SYSTEM section of ai/prompts/extract_hi.md loaded from file, temperature 0, maxTokens 400, 20s timeout, 1 retry, model id from config.BEDROCK_MODEL_ID (raise ConfigError inside backend -> caught -> failed object), JSON-only parse (strip fences), schema validate, drop forbidden keys (status, risk, safe, unsafe, advice, recommendation, severity) and record dropped keys in a module-level debug log. Output must always include household_id (from argument), never a status/risk field. CLI: python -m khidki_ai.parser --split tune|test|all --backend mock|bedrock --out evidence/parser_<split>_<backend>.json (prints field accuracy k/n via tools.metrics.field_accuracy). Tests (tests/test_parser.py): schema-valid for all 539 inputs with mock; no forbidden keys; empty->no_response; exception injection (monkeypatch backend to raise)->failed object; bedrock backend tested with a stubbed client returning (1) valid JSON, (2) fenced JSON, (3) prose, (4) JSON with status key, (5) timeout. Use tune split for any tuning, never the test split.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_ai/parser.py, ai/khidki_ai/lexicon_backend.py, ai/khidki_ai/bedrock_backend.py, ai/tests/test_parser.py (prompt file ai/prompts/extract_hi.md may only be edited under its '## SYSTEM' text, with a comment of what changed)`

## Verification Command
```
cd ai && python -m pytest -q tests/test_parser.py && python -m khidki_ai.parser --split tune --backend mock
```

## Evidence Required
pytest output + printed field accuracy table
