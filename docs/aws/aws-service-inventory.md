# Khidki — AWS Service Inventory (Module 4)

> **Verification Disclaimer:** AWS CLI authentication is not yet configured on the development workstation (`aws sts get-caller-identity` returned `NoCredentials` in Module 4A). No AWS service below has been verified as enabled, permitted, or deployed in the live account.

No unnecessary services (such as EC2, EKS, ECS, Kubernetes, or RDS) are included.

---

## 1. Essential MVP Services

### 1. AWS Lambda
- **Purpose & Why Needed:** Runs stateless Python (`3.14` preferred; `3.13` fallback) compute for API routes, async voice processing, and async failure handling without managing EC2 or Flask servers.
- **Used By:** `backend/` (`ApiLambda`, `VoiceProcessorLambda`, `VoiceFailureHandlerLambda`), invoking `ai/` and `risk_engine/`.
- **Proposed Config:** `PackageType: Zip`, `x86_64`, `512 MB` (`ApiLambda`/`VoiceProcessorLambda`) & `128 MB` (`VoiceFailureHandlerLambda`), `28s` / `90s` / `30s` timeouts, `MaximumRetryAttempts: 0` on async `VoiceProcessorLambda`.
- **Permissions:** Function-specific IAM execution roles (`KhidkiApiLambdaRole`, `KhidkiVoiceProcessorRole`, `KhidkiVoiceFailureHandlerRole`).
- **Dependencies:** IAM, S3 (SAM ZIPs), API Gateway, DynamoDB, Bedrock, Transcribe, SNS, CloudWatch.
- **Input / Output:** HTTP proxy JSON events (`ApiLambda`), async `checkin_id`/`upload_attempt_id` event (`VoiceProcessorLambda`), Lambda `OnFailure` payload (`VoiceFailureHandlerLambda`).
- **Cost & Failure:** Pay per request & GB-second (Free Tier covers 1M requests + 400k GB-s/mo). Failure: timeout, cold start, or unhandled exception handled via 20s sync Bedrock guard and `OnFailure -> VoiceFailureHandlerLambda`.
- **Status & Verification:** **Essential** — Verify `python3.14` runtime support and `CreateFunction` permissions in `ap-south-1`.

### 2. Amazon API Gateway (HTTP API v2)
- **Purpose & Why Needed:** Managed public HTTPS front door routing all 7 `/api/v1` endpoints to `ApiLambda` with CORS and throttling.
- **Used By:** Household & operator browsers (`frontend/`).
- **Proposed Config:** `AWS::Serverless::HttpApi`, Amplify-restricted CORS, stage throttle (`10` req/s, `20` burst), **30-second max integration timeout**.
- **Permissions:** Resource-based invoke permission (`lambda:InvokeFunction`) granted to API Gateway principal.
- **Dependencies:** `ApiLambda`, Amplify origin URL.
- **Input / Output:** HTTPS JSON + `Authorization: Bearer` headers -> JSON `200`/`201`/`202`/`4xx`/`5xx` (`ErrorResponse`).
- **Cost & Failure:** ~$1.00/million HTTP API requests (unverified estimate; Free Tier 1M/mo first 12 mos). Failure: 30s timeout -> 503/504 mitigated by 20s Bedrock guard & async voice `202`.
- **Status & Verification:** **Essential** — Verify `apigateway:GET`/`POST` deploy permissions in `ap-south-1`.

### 3. Amazon DynamoDB
- **Purpose & Why Needed:** Serverless NoSQL storage for synthetic households and check-in state machines without RDS database administration.
- **Used By:** `ApiLambda`, `VoiceProcessorLambda`, `VoiceFailureHandlerLambda`.
- **Proposed Config:** Two `PAY_PER_REQUEST` tables: `khidki_households` (GSI `ward_id-index`) and `khidki_checkins` (GSI `ward_id-created_at-index`), optional TTL (`ttl_epoch`).
- **Permissions:** Table/GSI-scoped `GetItem`, `PutItem`, `UpdateItem`, `Query` (no `Scan`, no `DeleteTable`).
- **Dependencies:** Lambda execution roles.
- **Input / Output:** Conditionally updated JSON items (`ConditionExpression` on `processing_state`, `active_attempt_id`, `processing_deadline_at`, `notification_state`).
- **Cost & Failure:** Pay per WRU/RRU (Free Tier 25 GB storage + RCU/WCU equivalent). Failure: `ConditionalCheckFailedException` handled cleanly as `409 Conflict` or stale-worker abort.
- **Status & Verification:** **Essential** — Verify `dynamodb:CreateTable` and `ListTables` in `ap-south-1`.

### 4. Amazon S3
- **Purpose & Why Needed:** Private storage for browser-recorded Hindi audio (`raw-audio/`), Transcribe outputs (`transcripts/`), and SAM deployment ZIPs.
- **Used By:** Browser (conditional PUT), `ApiLambda` (sign PUT & `HeadObject`), `VoiceProcessorLambda`, `Transcribe`, `SAM`.
- **Proposed Config:** `BlockPublicAcls: true`, `BlockPublicPolicy: true`, SSE-S3 (`AES256`), CORS allowing `PUT` with `If-None-Match: *`, 7-day lifecycle expiry on audio & transcripts.
- **Permissions:** `s3:PutObject` & `s3:GetObject` (`HeadObject` uses `s3:GetObject`!) scoped to prefix `raw-audio/*` / `transcripts/*`.
- **Dependencies:** IAM, `ApiLambda`, `VoiceProcessorLambda`, `Transcribe`.
- **Input / Output:** Binary audio `<= 5 MB` -> `ETag` (`200`) or `412`/`409` on overwrite/conflict; transcript JSON.
- **Cost & Failure:** Fractions of a cent for demo MBs (7-day expiry). Failure: expired 300s URL or `412` handled by requesting a new `upload-url`.
- **Status & Verification:** **Essential** — Verify `s3:CreateBucket` and unique global bucket naming.

### 5. Amazon Bedrock
- **Purpose & Why Needed:** Extracts structured `ParsedExtraction` JSON facts from noisy Hindi text/transcripts without hosting ML GPUs.
- **Used By:** `ApiLambda` (sync text) and `VoiceProcessorLambda` (after Transcribe).
- **Proposed Config:** Converse API (`temperature: 0.0`, `maxTokens: 400`, `20s` sync timeout), strict JSON prompt ignoring untrusted speech instructions; **must never generate safety advice**.
- **Permissions:** `bedrock:InvokeModel` (and `bedrock:GetInferenceProfile` if needed) scoped to approved model/profile ARN.
- **Dependencies:** IAM execution roles, approved model access in `ap-south-1`.
- **Input / Output:** Untrusted Hindi text -> raw JSON validated into `ParsedExtraction`.
- **Cost & Failure:** Pay per 1K input/output tokens (lightweight models cost fractions of a cent per check-in, unverified estimate). Failure: timeout/invalid JSON -> deterministic fallback `NEEDS_CLARIFICATION_CAUTION` + static `emergency_help`.
- **Status & Verification:** **Essential** — **MUST verify** `bedrock list-foundation-models` & model invocation access in `ap-south-1` (do not assume any model is enabled!).

### 6. Amazon Transcribe
- **Purpose & Why Needed:** Converts browser-recorded Hindi (`hi-IN`) audio in S3 into text without telephone/PSTN infrastructure.
- **Used By:** `VoiceProcessorLambda`.
- **Proposed Config:** Batch `StartTranscriptionJob`, `LanguageCode: "hi-IN"`, job name `khidki-{checkin_id}-{upload_attempt_id}`, `OutputBucketName` -> `transcripts/`, bounded `<= 80s` poll.
- **Permissions:** `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob` (`*` resource scoping required by Transcribe API) + scoped S3 read/write.
- **Dependencies:** S3 audio bucket, `VoiceProcessorLambda`.
- **Input / Output:** S3 audio URI -> JSON transcript + per-word confidence.
- **Cost & Failure:** Standard batch ASR per audio minute (Free Tier 60 min/mo first 12 mos; ~$0.024/min thereafter, unverified). Failure: corrupt audio / job failure / >80s timeout -> `FAILED_INVALID_AUDIO` / `FAILED_TRANSCRIPTION` / `FAILED_TIMEOUT`.
- **Status & Verification:** **Essential** — Verify `transcribe:ListTranscriptionJobs` and `hi-IN` batch availability in `ap-south-1`.

### 7. Amazon SNS
- **Purpose & Why Needed:** Dispatches `EMERGENCY_PATHWAY` / `HIGH_RISK` alerts to confirmed synthetic/test email subscribers without TRAI DLT SMS registration blockers.
- **Used By:** `ApiLambda` & `VoiceProcessorLambda` (only *after* persisting `ASSESSED` + `DISPATCH_PENDING`).
- **Proposed Config:** Standard SNS Topic (`KhidkiEscalationTopic`) with **confirmed email subscription(s)** (no unverified citizen phone numbers).
- **Permissions:** `sns:Publish` scoped exclusively to topic ARN.
- **Dependencies:** DynamoDB conditional lock (`DISPATCH_IN_PROGRESS`), confirmed email subscription.
- **Input / Output:** Redacted JSON/text alert -> `MessageId` (`DISPATCH_ATTEMPTED` only, never guaranteed delivery).
- **Cost & Failure:** Email notifications are ~$2/100k or Free Tier 1,000 emails/mo. Failure: `ClientError` -> `DISPATCH_FAILED`; crash after publish -> `DISPATCH_UNKNOWN`.
- **Status & Verification:** **Essential** — Verify `sns:CreateTopic` and confirm subscriber email manually before testing.

### 8. AWS IAM
- **Purpose & Why Needed:** Enforces least-privilege Execution Roles for Lambdas and deploy identity without embedding static AWS keys in code.
- **Used By:** All Lambdas, API Gateway, CloudFormation/SAM, deployer.
- **Proposed Config:** 3 dedicated execution roles (`KhidkiApiLambdaRole`, `KhidkiVoiceProcessorRole`, `KhidkiVoiceFailureHandlerRole`) + scoped deploy identity.
- **Permissions:** Deployer needs `iam:CreateRole`, `PutRolePolicy`, `AttachRolePolicy`, **`iam:PassRole`** (scoped to Khidki roles).
- **Dependencies:** Core AWS control plane.
- **Input / Output:** STS temporary role credentials injected into Lambda runtime env.
- **Cost & Failure:** Free. Failure: missing `PassRole` or missing `bedrock:InvokeModel` causes deployment or runtime `AccessDeniedException`.
- **Status & Verification:** **Essential** — Verify `iam:ListRoles` & deploy `PassRole` permissions.

### 9. Amazon CloudWatch
- **Purpose & Why Needed:** Captures Lambda execution logs, API errors, and notification-only billing/error alarms.
- **Used By:** All 3 Lambdas, API Gateway, AWS Budgets/Billing.
- **Proposed Config:** Log groups `/aws/lambda/khidki-*` with **7-day retention**, structured JSON logging with **strict token/transcript/PII redaction**.
- **Permissions:** `logs:CreateLogStream`, `logs:PutLogEvents` scoped to each function's log group ARN.
- **Dependencies:** Lambda functions.
- **Input / Output:** Redacted JSON logs & error metrics.
- **Cost & Failure:** Free Tier 5 GB log ingestion/storage; 7-day retention prevents accumulation. Failure: logging unredacted tokens violates security boundary.
- **Status & Verification:** **Essential** — Verify `logs:DescribeLogGroups` in `ap-south-1`.

### 10. AWS CloudFormation & 11. AWS SAM
- **Purpose & Why Needed:** SAM (`template.yaml`) compiles serverless definitions into CloudFormation stacks and packages pure-Python Lambda ZIPs without Docker.
- **Used By:** Hamzah / deployment pipeline (`infrastructure/`).
- **Proposed Config:** SAM CLI `1.175.0`, `sam validate --lint`, `sam build`, `sam deploy --resolve-s3`.
- **Permissions:** `cloudformation:CreateStack`, `UpdateStack`, `CreateChangeSet`, `ExecuteChangeSet`, `DescribeStackEvents`, S3 artifact bucket access, IAM role creation.
- **Dependencies:** S3 deployment bucket, IAM, all stack resources.
- **Input / Output:** `template.yaml` + Python source -> deployed stack outputs (`ApiBaseUrl`, `AudioBucketName`, `EscalationTopicArn`).
- **Cost & Failure:** Free (pay only for created resources). Failure: invalid IAM/syntax rolls back stack atomically.
- **Status & Verification:** **Essential** — SAM `1.175.0` verified locally; CloudFormation stack creation pending AWS login.

### 12. AWS Amplify Hosting
- **Purpose & Why Needed:** Serves the React + Vite SPA over HTTPS (required by browsers for `MediaRecorder` microphone access).
- **Used By:** Shyam (`frontend/`) & Hamzah (deployment).
- **Proposed Config:** Connected to `syedhamzah-dev/khidki` (`demo` branch, app root `frontend/`), build command `npm ci && npm run build` (`dist/`), env var `VITE_API_BASE_URL`.
- **Permissions:** Amplify console/deploy role + GitHub website OAuth app authorization.
- **Dependencies:** Deployed API Gateway URL (`ApiBaseUrl`), `frontend/` relocated into `frontend/`.
- **Input / Output:** Git push to `demo` -> hosted HTTPS React SPA.
- **Cost & Failure:** Free Tier covers 1,000 build mins + 15 GB served/mo (first 12 mos). Failure: wrong `VITE_API_BASE_URL` or CORS mismatch blocks browser calls.
- **Status & Verification:** **Essential** — Verify Amplify app creation & GitHub connection in `ap-south-1`.

---

## 2. Optional / Governance & Deferred Services

### 13. AWS Budgets *(Recommended Governance — Optional/Operational)*
- **Purpose & Why Needed:** Tracks $100 promotional credit usage and emails alerts at $5, $10, $20, and $50.
- **Config & Caveat:** Monthly cost budget in Billing Console; **alerts are notification-only and do NOT enforce a hard spending cap**.
- **Status:** **Recommended Operational Control** (configured manually in AWS Billing Console).

### 14. Amazon Polly *(Deferred — Optional Enhancement)*
- **Purpose & Why Needed:** Would synthesize *only* `APPROVED` Hindi (`hi-IN`, e.g., `Kajal`) messages into MP3 audio in S3 for low-literacy playback.
- **Why Deferred (ADR-001 Decision 4):** Core MVP delivers verified Hindi/English text + persistent static Emergency Help Card; Polly is added only after Core MVP passes end-to-end QA and message templates are `APPROVED`.
- **Status:** **Deferred**.

### 15. Amazon EventBridge Scheduler *(Deferred — Optional Enhancement)*
- **Purpose & Why Needed:** Would trigger automated nightly cold-wave check-in batches on a cron schedule.
- **Why Deferred (ADR-001 Decision 4):** Core MVP uses operator-initiated `POST /api/v1/triggers/cold-wave` for deterministic judge demonstrations.
- **Status:** **Deferred**.
