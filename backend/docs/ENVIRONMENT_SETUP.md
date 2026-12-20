# Environment setup - Developer 3 - Backend, Database & Serverless (AWS) Engineer
Git >= 2.40, GitHub account, VS Code or Google Antigravity, AWS CLI v2 with profile `khidki` (credentials from Dev1 - NEVER commit them).
Versions below are targets; run `--version` and tell Dev1 if different.

Python 3.12, SAM CLI, Docker Desktop (for sam local), pytest, moto, boto3, pydantic, jsonschema.
```
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```
Env: TABLE_NAME=khidki-main, STAGE=dev, PARSER_FUNCTION_NAME, SNS_TOPIC_ARN, ALLOWED_ORIGIN.

## Shared .env.example (placeholders only)
```
AWS_PROFILE=khidki
AWS_REGION=ap-south-1
TABLE_NAME=khidki-main
API_BASE_URL=<from Dev1>
```
No secrets in repo. CI runs a secret scan.