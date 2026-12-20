# Antigravity Prompt — Phase V1

## Task
Implement ai/khidki_ai/schema.py: load shared_contracts/parsed_response.schema.json (path relative to the repo; do NOT edit the schema), expose validate_parsed(obj)->None/raises ValueError with readable message, and make_parsed(household_id, **fields) that fills defaults (confidence 0.0, uncertain_fields [], flags []). Implement ai/khidki_ai/dataset.py: load_items(split=None, category=None), gold_as_parsed(item) -> full ParsedResponse (household_id=item id, confidence=1.0, uncertain_fields computed from null critical fields). Add ai/tests/test_schema.py: all 539 gold_as_parsed objects validate; invalid objects (bad enum, missing key, confidence 1.5, extra status key) are rejected. Do not modify dataset or provided tests.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_ai/schema.py, ai/khidki_ai/dataset.py, ai/tests/test_schema.py`

## Verification Command
```
cd ai && python tools/validate_dataset.py && python -m pytest -q tests/test_schema.py tests/test_dataset_v2.py
```

## Evidence Required
validator PASS + pytest output
