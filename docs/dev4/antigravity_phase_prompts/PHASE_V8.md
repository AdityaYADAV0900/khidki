# Antigravity Prompt — Phase V8

## Task
Create deployment artefacts WITHOUT modifying any earlier module. ai/deploy/parser_handler.py: lambda_handler(event, ctx) with event {household_id, transcript, turns?, asr_confidence?} -> returns exactly the ParsedResponse dict (HTTP-agnostic; errors -> failed object, never raise). ai/deploy/voice_handler.py: event {action: 'synthesize'|'start_transcription'|'get_transcription', ...} -> JSON result; reject unknown actions. ai/deploy/build_layer.sh: builds dist/khidki_rules_layer.zip (python/khidki_rules + registry json) and dist/khidki_ai_layer.zip (python/khidki_ai + prompts + lexicon; boto3 excluded because Lambda provides it) and prints sizes. ai/deploy/snippet.yaml: SAM resources for ParserFunction (python3.12, 512MB, 30s) and VoiceFunction (60s) with environment variables from config (no secrets), least-privilege policies (bedrock:InvokeModel on the named model only; polly:SynthesizeSpeech; transcribe:StartTranscriptionJob,GetTranscriptionJob; s3 get/put on AUDIO_BUCKET prefix), plus the two layers; comments marking values Dev1 must fill. ai/tests/test_handlers.py: handlers return schema-valid output for 10 dataset items, never raise on garbage events, reject unknown voice actions. Also write ai/deploy/E2E_CHECKLIST.md listing scenarios U01,U05,U07,U21,U23,U27,U31 and expected statuses from the dataset.
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/deploy/parser_handler.py, ai/deploy/voice_handler.py, ai/deploy/build_layer.sh, ai/deploy/snippet.yaml, ai/deploy/E2E_CHECKLIST.md, ai/tests/test_handlers.py`

## Verification Command
```
cd ai && bash deploy/build_layer.sh && python -m pytest -q
```

## Evidence Required
layer zips + full pytest output
