# Antigravity Prompt — Phase V0

## Task
Create the Python project skeleton under ai/ (do not touch files that already exist there: conftest.py, tools/, tests/, dataset/, prompts/, lexicon/, khidki_rules/ are provided). Create: ai/pyproject.toml (project khidki-ai, python>=3.12), ai/requirements.txt (pytest, jsonschema, boto3, moto[s3,polly,transcribe]? only if installable else botocore stubber note, pydantic optional), package ai/khidki_ai/ with __init__.py and empty modules with one-line docstrings: parser.py, lexicon_backend.py, bedrock_backend.py, postprocess.py, schema.py, dataset.py, voice.py, telephony.py, eval.py. Add ai/evidence/.gitkeep. Add env handling module ai/khidki_ai/config.py reading: PARSER_BACKEND (default mock), BEDROCK_MODEL_ID (no default), BEDROCK_REGION, CONF_THRESHOLD (0.7), POLLY_VOICE_ID, POLLY_REGION, TRANSCRIBE_REGION, AUDIO_BUCKET, EMERGENCY_TEXT_ENABLED (default false), RUN_AWS_TESTS. No secrets, no defaults that call AWS. Do not implement parser logic yet.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/pyproject.toml, ai/requirements.txt, ai/khidki_ai/*.py, ai/evidence/.gitkeep`

## Verification Command
```
cd ai && python -m pytest -q
```

## Evidence Required
terminal output showing the provided tests pass (9 passed)
