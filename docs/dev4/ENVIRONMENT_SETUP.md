# Environment setup - Dev4
## Software (targets - run `--version`, tell Dev1 if different)
Python 3.12 | Git >= 2.40 | AWS CLI v2 | Google Antigravity (signed in) | VS Code optional | A microphone (to record 3 Hindi samples) | ffmpeg (optional, audio conversion).
## Setup (macOS/Linux)
```
git clone <repo-url> khidki && cd khidki
mkdir -p ai && cp -r <extracted-zip>/ai/* ai/ && cp -r <extracted-zip>/shared_contracts ./shared_contracts_ref   # compare with repo shared/contracts (Dev1 owns)
cd ai && python3.12 -m venv .venv && source .venv/bin/activate
pip install pytest jsonschema boto3 moto
python -m pytest -q          # expect 9 passed
python tools/validate_dataset.py
```
Windows PowerShell: `py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1; $env:PYTHONUTF8=1`.
## Environment variables (placeholders; real values from Dev1; NEVER commit .env)
| Var | Default | Meaning |
|---|---|---|
| AWS_PROFILE | khidki | CLI profile |
| PARSER_BACKEND | mock | mock \| bedrock |
| BEDROCK_MODEL_ID | (unset) | set only after Dev1 confirms access |
| BEDROCK_REGION | (region from Dev1) | |
| CONF_THRESHOLD | 0.7 | low-confidence cutoff |
| POLLY_VOICE_ID / POLLY_REGION | from Day-1 check | |
| TRANSCRIBE_REGION | same as primary | |
| AUDIO_BUCKET | (from Dev1) | S3 bucket for prompts/audio |
| EMERGENCY_TEXT_ENABLED | false | true only after EMG-001 approved |
| RUN_AWS_TESTS | (unset) | 1 enables real AWS tests |
`.env.example` contains placeholders only; `.gitignore` must include `.env`, `*.pem`, `.venv/`.
## Antigravity setup
Open the **repo root** as workspace. One conversation per phase. Paste the phase prompt unchanged. Keep terminal access on but review every command it proposes. Do not give it AWS credentials in prompts; it uses your local profile only when you run AWS tests.
## AWS permissions you need (ask Dev1 for a least-privilege role)
polly:SynthesizeSpeech, polly:DescribeVoices; transcribe:StartTranscriptionJob/GetTranscriptionJob/ListTranscriptionJobs; bedrock:InvokeModel (+ list for Day-1 check); s3:GetObject/PutObject on the audio bucket prefix.
