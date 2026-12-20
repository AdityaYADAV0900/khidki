# Khidki — Implementation-Ready AWS Infrastructure Blueprint

> **Documentation Blueprint Only:** No SAM templates, Terraform, or AWS resources are created in Module 4. Future Module 4B/5 implementation will translate these exact specifications into `infrastructure/template.yaml` after live AWS account verification.

**Target Region (Provisional):** `ap-south-1` (Mumbai) | **Stack Name:** `khidki-dev` | **Packaging:** AWS SAM ZIP (`PackageType: Zip`, no Docker)

---

## 1. AWS Lambda Functions

| Resource Logical ID | Proposed Name | Handler | Runtime | Memory / Timeout | Async / Retry Config | Execution Role |
|---|---|---|---|---|---|---|
| `ApiFunction` | `khidki-dev-api` | `backend.handlers.api.lambda_handler` | `python3.14` *(fallback `python3.13`)* | `512 MB` / `28s` *(stays inside HTTP API 30s limit)* | Sync proxy invoke | `KhidkiApiLambdaRole` |
| `VoiceProcessorFunction` | `khidki-dev-voice-processor` | `backend.handlers.voice_processor.lambda_handler` | `python3.14` *(fallback `python3.13`)* | `512 MB` / `90s` | `MaximumRetryAttempts: 0`, `OnFailure -> VoiceFailureHandlerFunction` | `KhidkiVoiceProcessorRole` |
| `VoiceFailureHandlerFunction` | `khidki-dev-voice-failure` | `backend.handlers.voice_failure.lambda_handler` | `python3.14` *(fallback `python3.13`)* | `128 MB` / `30s` | Invoked by Lambda `OnFailure` | `KhidkiVoiceFailureHandlerRole` |

### Required Environment Variable Names (No Secret Values Embedded)
- Common: `APP_ENV`, `AWS_REGION_TARGET` (`ap-south-1`), `LOG_LEVEL`, `HOUSEHOLDS_TABLE`, `CHECKINS_TABLE`, `AUDIO_BUCKET`, `ESCALATION_TOPIC_ARN`, `ALLOWED_ORIGIN`
- `ApiFunction`: `VOICE_PROCESSOR_FUNCTION_NAME`, `BEDROCK_MODEL_ID`, `BEDROCK_SYNC_TIMEOUT_SECONDS` (`20`), `OPERATOR_AUTH_PARAM_NAME`, `HMAC_SIGNING_KEY_PARAM_NAME`, `HOUSEHOLD_TOKEN_TTL_SECONDS` (`3600`), `OPERATOR_TOKEN_TTL_SECONDS` (`14400`), `PRESIGNED_PUT_TTL_SECONDS` (`300`), `PROCESSING_DEADLINE_SECONDS` (`105`)
- `VoiceProcessorFunction`: `BEDROCK_MODEL_ID`, `TRANSCRIBE_POLL_BUDGET_SECONDS` (`80`), `MAX_AUDIO_BYTES` (`5242880`), `MAX_AUDIO_SECONDS` (`30`)

*Pure-Python ZIP Rule:* `shared/`, `backend/`, `ai/`, and `risk_engine/` runtime code uses Python standard-library validation (`dataclasses`) and Lambda-provided `boto3`—no `pydantic`, `jsonschema`/`rpds-py`, `torch`, or `numpy` wheels in deployment ZIPs.

---

## 2. Amazon API Gateway (HTTP API v2)

| Method & Route | Mapped Lambda | Auth Requirement | Throttling / Timeout Notes |
|---|---|---|---|
| `POST /api/v1/operator/login` | `ApiFunction` | Public | Strictly rate-limited (`5` req/s burst `10` or stage limit `10`/`20`) |
| `POST /api/v1/operator/logout` | `ApiFunction` | `OPERATOR` Bearer token | Revokes `session_id` in server store |
| `POST /api/v1/triggers/cold-wave` | `ApiFunction` | `OPERATOR` Bearer token | Supports `Idempotency-Key` |
| `POST /api/v1/checkins/{checkin_id}/upload-url` | `ApiFunction` | `HOUSEHOLD` (scoped) or `OPERATOR` | Validates size `<= 5 MB`, duration `<= 30s` |
| `POST /api/v1/checkins/{checkin_id}/respond` | `ApiFunction` | `HOUSEHOLD` (scoped) or `OPERATOR` | Sync text (`20s` Bedrock budget < `30s` limit); Voice `202` |
| `GET /api/v1/checkins/{checkin_id}` | `ApiFunction` | `HOUSEHOLD` (scoped) or `OPERATOR` | Role-projected `HouseholdCheckInView` vs `CheckInRecord` |
| `GET /api/v1/dashboard/wards` | `ApiFunction` | `OPERATOR` Bearer token | Ward aggregates + active emergencies |

- **CORS Configuration:** `AllowOrigins`: `["https://<amplify-app-domain>", "http://localhost:5173"]` (remove `localhost` in `main` prod stage); `AllowMethods`: `["GET", "POST", "OPTIONS"]`; `AllowHeaders`: `["Authorization", "Content-Type", "Idempotency-Key"]`; `AllowCredentials`: `false` (using in-memory Bearer headers cross-domain).
- **Stage Throttling:** `ThrottlingRateLimit: 10`, `ThrottlingBurstLimit: 20`.
- **Error Envelope:** All 4xx/5xx Lambda errors return `ErrorResponse` (`error_code`, `message`, `request_id`, `retryable`, `timestamp`, optional `details`), never stack traces or tokens.

---

## 3. Amazon DynamoDB

| Table Name | Keys & GSIs | Billing & TTL | Core Access Patterns & Guards |
|---|---|---|---|
| `khidki_households` | PK: `household_id` (S)<br>GSI `ward_id-index`: PK `ward_id` (S) | `PAY_PER_REQUEST` | `Query` `ward_id-index` to trigger synthetic ward check-ins; `GetItem` by `household_id`. |
| `khidki_checkins` | PK: `checkin_id` (S)<br>GSI `ward_id-created_at-index`: PK `ward_id` (S), SK `created_at` (S) | `PAY_PER_REQUEST`<br>Optional `TimeToLiveSpecification` (`ttl_epoch`, e.g., 30 days) | `GetItem` by `checkin_id`; `Query` `ward_id-created_at-index` (`ScanIndexForward: false`); `ConditionExpression` locks on `processing_state`, `active_attempt_id`, `processing_deadline_at`, and `notification_state`. |

*(Idempotency keys are stored on the check-in record / trigger table entry to prevent duplicate Bedrock/Transcribe/SNS execution.)*

---

## 4. Amazon S3 (Private Audio & Transcript Bucket)

- **Proposed Bucket Name:** `khidki-dev-audio-<account-hash>-ap-south-1` (must be globally unique).
- **Public Access & Encryption:** `PublicAccessBlockConfiguration` all 4 flags `true`; `BucketEncryption` SSE-S3 (`AES256`).
- **Key Structure (Server-Generated Only):**
  - Input audio: `raw-audio/{household_id}/{checkin_id}/{upload_attempt_id}.{ext}`
  - Transcribe output: `transcripts/{checkin_id}/{upload_attempt_id}.json`
- **Conditional Upload & Pre-Signed PUT:**
  - `ApiFunction` signs `put_object` with `ContentType`, `ContentLength` (`<= 5242880`), `IfNoneMatch: "*"`, `ExpiresIn: 300`.
  - S3 rejects duplicate PUTs with `412 Precondition Failed` (or `409 Conflict`).
- **S3 Bucket CORS:**
  ```json
  [
    {
      "AllowedOrigins": ["https://<amplify-app-domain>", "http://localhost:5173"],
      "AllowedMethods": ["PUT"],
      "AllowedHeaders": ["Content-Type", "If-None-Match", "x-amz-*"],
      "ExposeHeaders": ["ETag"],
      "MaxAgeSeconds": 300
    }
  ]
  ```
- **Audio Validation & Retention:** `ApiFunction` checks metadata via `HeadObject` (`s3:GetObject`); `VoiceProcessorFunction` inspects real audio bytes/duration before Transcribe. S3 Lifecycle rule expires `raw-audio/` and `transcripts/` after **7 days**.

---

## 5. Amazon Bedrock

- **Selection Criteria (Do Not Assume Enabled):** Lightweight, low-latency multilingual model in `ap-south-1` supporting structured JSON output over Devanagari Hindi and Hinglish (e.g., evaluate Amazon Nova Micro/Lite or Anthropic Claude Haiku availability via `aws bedrock list-foundation-models --region ap-south-1` after login).
- **Invocation & Guardrails:** Converse API (`temperature=0.0`, `maxTokens=400`, `read_timeout=20`), prompt instructs JSON-only extraction (`ParsedExtraction` schema) and strips forbidden keys.
- **Safety Constraint:** Bedrock **never** generates safety advice or risk tiers; timeouts/errors fall back deterministically to `NEEDS_CLARIFICATION_CAUTION` + static `emergency_help`.

---

## 6. Amazon Transcribe

- **Language & Format:** `LanguageCode: "hi-IN"`; browser `MediaRecorder` formats `audio/webm` (`webm`), `audio/ogg` (`ogg`), `audio/wav` (`wav`), `audio/mp4` (`mp4`) — verify exact `MediaFormat` mapping during Module 5/6 integration.
- **Job Identity & Polling:** Deterministic `TranscriptionJobName = f"khidki-{checkin_id}-{upload_attempt_id}"`, output to `s3://<audio-bucket>/transcripts/...`. `VoiceProcessorFunction` polls `GetTranscriptionJob` with backoff up to `80s` inside a `90s` Lambda timeout (`processing_deadline_at = now + 105s`).
- **Failure Recovery:** Job `FAILED` -> `FAILED_TRANSCRIPTION`; poll timeout -> `FAILED_TIMEOUT`; worker unhandled error -> `OnFailure` -> `VoiceFailureHandlerFunction` -> `FAILED_ASYNC_PROCESSING`.

---

## 7. Amazon SNS

- **Topic:** `khidki-dev-escalations` (`KhidkiEscalationTopic`).
- **Subscription:** **Confirmed email subscription(s)** (synthetic/operator test inbox only) as primary demo escalation channel.
- **Reliability Protocol:** Persist `ASSESSED` + `DISPATCH_PENDING` in DynamoDB **first** -> claim `DISPATCH_IN_PROGRESS` (`30s` lock) -> `sns.publish` -> record `DISPATCH_ATTEMPTED` (`sns_message_id`) or `DISPATCH_FAILED` (stale lock -> `DISPATCH_UNKNOWN`). Never claim guaranteed delivery or exactly-once receipt.

---

## 8. Amazon CloudWatch

- **Log Groups:** `/aws/lambda/khidki-dev-api`, `/aws/lambda/khidki-dev-voice-processor`, `/aws/lambda/khidki-dev-voice-failure` with `RetentionInDays: 7`.
- **Alarms (Optional/Recommended):** Error-count metric alarms (`Errors >= 3` in 5m) and Billing/Budgets email notifications.
- **Redaction Rule:** Never log `Authorization` headers, Bearer tokens, HMAC secrets, operator passwords, or raw household PII.

---

## 9. AWS Amplify Hosting

- **App Source:** GitHub repository `syedhamzah-dev/khidki`, branch `demo` (after `frontend/` relocation is merged), app root `frontend/`.
- **Build Settings (`amplify.yml` concept):** `npm ci` -> `npm run build` (`baseDirectory: dist`).
- **Environment Variables:** `VITE_API_BASE_URL=https://<http-api-id>.execute-api.ap-south-1.amazonaws.com` (never store secrets in `VITE_*`!).
- **Deployment Requirement:** Backend SAM stack must be deployed first so `ApiBaseUrl` is known for `VITE_API_BASE_URL`, and Amplify's generated `https://*.amplifyapp.com` URL must be added to API Gateway and S3 `AllowedOrigins`.
