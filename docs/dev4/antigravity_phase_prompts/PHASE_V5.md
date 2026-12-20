# Antigravity Prompt — Phase V5

## Task
Implement ai/khidki_ai/voice.py and telephony.py. conversation_hi.json: convert ai/prompts/conversation_hi.md table into {id: text} JSON (copy Hindi text EXACTLY, UTF-8, do not rephrase). voice.synthesize_prompt(prompt_id, force=False)->s3 key 'audio/prompts/<id>.mp3': Polly synthesize_speech (OutputFormat mp3, VoiceId=POLLY_VOICE_ID, Engine neural unless config says otherwise, LanguageCode hi-IN, region POLLY_REGION), upload to AUDIO_BUCKET, skip if key exists unless force; refuse to synthesize EMERGENCY_LINE unless EMERGENCY_TEXT_ENABLED=true; refuse any text not present in conversation_hi.json (no free-text synthesis). voice.transcribe_audio(s3_uri)->{'text','asr_confidence','job_name'}: start_transcription_job LanguageCode hi-IN, unique job name khidki-<uuid8>, poll every 3s up to 120s, parse transcript JSON from output location, asr_confidence = mean word confidence (None if absent), raise VoiceTimeout/VoiceError (typed). telephony.py: abstract TelephonyAdapter with place_call(household_id, script_ids)->call_id and get_turns(call_id)->list of {prompt_id,text,audio_key,simulated:true}; SimulatedAdapter returns scripted turns from a provided fixture and marks every turn simulated=True and every log line 'SIMULATED'. NO telephone/PSTN/SMS code anywhere. Tests (tests/test_voice_mock.py) with botocore Stubber or moto: synthesize idempotency, refuse EMERGENCY_LINE when flag off, refuse unknown text, transcribe happy path + timeout + failed job, simulated adapter labelling. Optional tests/test_voice_aws.py guarded by RUN_AWS_TESTS=1 (skipped otherwise).
 Dataset facts: split='tune' may be used for development and prompt iteration; split='test' must NOT be used to tune anything. Gold labels and shared contracts are read-only.

## Expected Files
`ai/khidki_ai/voice.py, ai/khidki_ai/telephony.py, ai/prompts/conversation_hi.json, ai/tests/test_voice_mock.py, ai/tests/test_voice_aws.py`

## Verification Command
```
cd ai && python -m pytest -q tests/test_voice_mock.py
```

## Evidence Required
mock tests pass; (if run) real round-trip evidence file
