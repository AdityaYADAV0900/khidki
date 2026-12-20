# Khidki — Least-Privilege IAM & Security Architecture

> **Planning Only:** No IAM users, roles, or policies have been created. Never use `AdministratorAccess` as any Lambda's runtime execution role.

---

## 1. Least-Privilege IAM Permission Matrix

Notice how the 8 functional security concerns map cleanly onto **3 Lambda execution roles + 1 deploy identity + API Gateway route authorization**:

| Functional Scope | IAM Role / Boundary | Allowed AWS Actions | Resource Scope | Justification |
|---|---|---|---|---|
| **1. Text Processing & Bedrock**<br>**2. Upload Authorization (`upload-url`)**<br>**3. Operator Auth (`/login`, `/logout`)**<br>**4. Ward Dashboard Queries**<br>**5. Sync SNS Notification Dispatch** | `KhidkiApiLambdaRole` | `logs:CreateLogStream`, `logs:PutLogEvents`<br>`dynamodb:GetItem`, `PutItem`, `UpdateItem`, `Query`<br>`s3:PutObject`, `s3:GetObject`<br>`bedrock:InvokeModel`, `GetInferenceProfile`<br>`lambda:InvokeFunction`<br>`sns:Publish`<br>`ssm:GetParameter` | Log group `/aws/lambda/khidki-dev-api:*`<br>`khidki_households` + `/index/ward_id-index` & `khidki_checkins` + `/index/ward_id-created_at-index`<br>`arn:aws:s3:::<audio-bucket>/raw-audio/*`<br>Approved Bedrock model/profile ARN<br>`VoiceProcessorFunction` ARN<br>`KhidkiEscalationTopic` ARN<br>`arn:aws:ssm:ap-south-1:<acct>:parameter/khidki/dev/*` | Consolidated API Lambda handles HTTP endpoints, pre-signed PUT signing + `HeadObject` metadata checks (via `s3:GetObject` — **`s3:HeadObject` is not a valid IAM action**), sync Bedrock extraction, async voice trigger, and sync SNS alerts. |
| **6. Voice Processing Lambda** | `KhidkiVoiceProcessorRole` | `logs:CreateLogStream`, `logs:PutLogEvents`<br>`s3:GetObject`<br>`s3:PutObject`, `s3:GetObject`<br>`transcribe:StartTranscriptionJob`, `GetTranscriptionJob`<br>`bedrock:InvokeModel`, `GetInferenceProfile`<br>`dynamodb:GetItem`, `UpdateItem`<br>`sns:Publish`<br>`lambda:InvokeFunction` | Log group `/aws/lambda/khidki-dev-voice-processor:*`<br>`raw-audio/*` (read)<br>`transcripts/*` (read/write)<br>Transcribe `*` *(API requires `*`)*<br>Approved Bedrock model/profile ARN<br>`khidki_checkins` table ARN<br>`KhidkiEscalationTopic` ARN<br>`VoiceFailureHandlerFunction` ARN | Isolated async worker reads audio, runs `hi-IN` Transcribe, extracts JSON via Bedrock, updates `khidki_checkins`, dispatches SNS, and routes failures to `VoiceFailureHandlerFunction`. |
| **7. Voice Failure Handler** | `KhidkiVoiceFailureHandlerRole` | `logs:CreateLogStream`, `logs:PutLogEvents`<br>`dynamodb:GetItem`, `UpdateItem` | Log group `/aws/lambda/khidki-dev-voice-failure:*`<br>`khidki_checkins` table ARN **only** | Minimal `OnFailure` destination role updates stuck `TRANSCRIBING` records to `FAILED_ASYNC_PROCESSING`; has zero S3, Bedrock, Transcribe, or SNS permissions. |
| **8. Deployment Identity (Human / Future CI)** | `KhidkiDeployIdentity` | `cloudformation:*` (scoped to `khidki-*` stacks), S3 SAM bucket read/write, `apigateway:*`, `lambda:*`, `dynamodb:CreateTable`/`DescribeTable`, `sns:CreateTopic`/`Subscribe`, `logs:CreateLogGroup`/`PutRetentionPolicy`, `iam:CreateRole`/`PutRolePolicy`/`AttachRolePolicy`/`PassRole` | Scoped to `khidki-*` resources and `Khidki*Role` ARNs (`iam:PassRole` restricted to `lambda.amazonaws.com`) | Used only during `sam deploy` via `aws login` temporary creds (or future GitHub OIDC)—never used at runtime. |

*(Optional: If splitting `ApiFunction` into separate `AuthFunction`, `TriggerFunction`, `UploadUrlFunction`, and `DashboardFunction` later, partition `KhidkiApiLambdaRole` permissions per function using the exact same table/prefix scopes above.)*

---

## 2. Security & Safety Controls Checklist

- **Authentication & Authorization (Option B):** `POST /operator/login` validates server-side operator credentials stored in SSM `SecureString` / Secrets Manager and returns short-lived `Authorization: Bearer` tokens (`2–4h` operator; `15–60m` household).
- **Household Resource Isolation:** Every household call checks token `(household_id, checkin_id, exp)` against DynamoDB and returns `HouseholdCheckInView` (hiding internal S3 keys, Transcribe IDs, SNS lock timestamps, and raw failure reasons).
- **Operator Access & Revocation:** `/triggers/cold-wave` and `/dashboard/wards` reject household tokens (`403`). `/operator/logout` records revocation (`jti`/`token_version`); authorizer cache `TTL = 0` (or `<= 60s` strictly keyed on token + method + exact resource ARN).
- **Secrets Management:** Zero AWS keys, passwords, or HMAC signing keys in Git, React `VITE_*` variables, or Lambda `template.yaml` plain-text defaults.
- **Private S3 Access & Encryption:** `BlockPublicAccess` enabled on all 4 settings; SSE-S3 encryption; pre-signed PUTs enforce `If-None-Match: *`, `Content-Type`, and `Content-Length <= 5 MB`; 7-day lifecycle deletion.
- **CORS & Rate Limiting:** API Gateway & S3 restrict `AllowOrigins` strictly to the Amplify origin (`http://localhost:5173` in `dev` only); HTTP API throttling (`10` req/s, `20` burst) protects Bedrock/Transcribe spend.
- **Log Redaction:** CloudWatch logs mask `Authorization` headers, tokens, transcripts containing accidental PII, and raw errors.
- **Synthetic Data & Safety Boundaries:** Only `hh-synth-*` households and confirmed test email addresses; never claim Khidki detects CO or verifies safety; never display unapproved medical advice.
