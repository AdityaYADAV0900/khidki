# Khidki (Angithi Alert) — System Architecture & Technical Design

**Status:** Proposed — Final Targeted Corrections Applied (Module 2A — Awaiting Final Codex Review & Hamzah Approval)  
**Repository:** `syedhamzah-dev/khidki` (`hamzah` branch)  
**Preferred Provisional AWS Region:** `ap-south-1` (Mumbai) — *pending live AWS account verification*  
**Preferred Python Lambda Runtime:** `python3.14` (alternative: `python3.13`) — *pending SAM build, dependency, and regional verification; final approval with Hamzah*  
**Target Window:** AWS Winter Hackathon (17–20 December 2026)  

> **Mandatory Safety Boundary:** Khidki is **not** a carbon monoxide (CO) detector and must **never** claim to verify household safety. It is a proactive winter safety check-in, structured triage, and escalation platform using synthetic test data during development.

---

## 1. Core MVP vs. Optional Enhancements

To ensure four students can build, integrate, and verify an end-to-end working system within the hackathon window, scope is split strictly into **Core MVP** and **Optional Enhancements**.

| Capability | Core MVP (Build First) | Optional Enhancement (If Time Permits) |
|---|---|---|
| **Cold-Wave Trigger** | Operator-only simulated cold-wave trigger via `POST /api/v1/triggers/cold-wave` creating synthetic household check-ins | Automated **EventBridge Scheduler** cron trigger invoking the same trigger handler |
| **User Check-In Input** | Hindi text input + browser-recorded Hindi voice (`MediaRecorder` -> `If-None-Match: *` S3 pre-signed PUT -> **Amazon Transcribe** `hi-IN`) | Real-time streaming transcription or multi-turn voice follow-up |
| **Fact Extraction** | **Amazon Bedrock** strictly extracting JSON facts separating symptom indicators from environmental indicators (zero safety advice generation) | Few-shot dialect normalization tuning |
| **Risk Engine & Verifier** | Pure-Python deterministic rules + whitelisted, officially sourced safety message lookup (`risk_engine/`) + static UI emergency fallback | Multi-language (regional dialect) verified template expansion |
| **Voice Output** | Verified Hindi/English text response + static Emergency Help Card always visible in UI | **Amazon Polly** (`hi-IN`) audio synthesis of *only* pre-verified messages saved to S3 |
| **Escalation Alerts** | **Amazon SNS** topic publish for `EMERGENCY_PATHWAY` / `HIGH_RISK` to synthetic test email/HTTPS/verified sandbox phone (`DISPATCH_ATTEMPTED` logged; assessment persisted first) | Automated dashboard volunteer acknowledgement workflow |
| **Dashboard & Hosting** | Operator-only ward-level React dashboard on **AWS Amplify** displaying check-ins, risk tiers, and alert dispatch state | Historical ward heatmaps & CSV export |

---

## 2. AWS Service Mapping & Purpose

| AWS Service | Role in Khidki | Why Needed Specifically for Khidki |
|---|---|---|
| **AWS Amplify** | Hosts the React + Vite frontend over HTTPS | Zero-ops frontend deployment with automatic HTTPS (required for browser microphone access via `navigator.mediaDevices.getUserMedia`) and serves static emergency guidance even if backend APIs fail. |
| **Amazon API Gateway (HTTP API v2)** | Public HTTPS front door (`/api/v1/...`) | Routes browser requests to Python Lambdas, enforces strict CORS and route throttling, and supports up to a **30-second maximum integration timeout**. |
| **AWS Lambda (Python)** | `ApiLambda`, `VoiceProcessorLambda`, and `VoiceFailureHandlerLambda` | Runs stateless Python handlers without managing EC2/Flask servers; scales to zero when idle. |
| **Amazon DynamoDB** | NoSQL persistence (`khidki_households`, `khidki_checkins`) | Stores synthetic households, check-in state machine, conditional updates, extracted facts, deterministic outcomes, and notification dispatch states. |
| **Amazon S3** | Private object storage for audio clips & transcripts | Accepts browser voice uploads directly via short-lived, conditional (`If-None-Match: *`) pre-signed PUT URLs and stores Transcribe output with 7-day expiry. |
| **Amazon Transcribe** | Hindi (`hi-IN`) automatic speech recognition | Converts recorded browser voice responses in S3 into Hindi transcript text asynchronously. |
| **Amazon Bedrock** | Managed LLM inference for structured JSON extraction | Extracts structured symptom and environmental facts from noisy Hindi text/transcripts; strictly isolated from making safety decisions. *(Availability & model access pending account verification.)* |
| **Amazon Polly** *(Optional)* | Hindi (`hi-IN`) text-to-speech | Reads *only* pre-verified safety messages aloud for accessibility. |
| **Amazon SNS** | Pub/Sub escalation dispatch | Fans out high-risk/emergency alerts to synthetic test subscribers; records `MessageId` strictly as `DISPATCH_ATTEMPTED`. |
| **EventBridge Scheduler** *(Optional)* | Cron/rate event trigger | Triggers simulated periodic cold-wave check-in batches without running a background daemon. |
| **Amazon CloudWatch** | Structured logs, error metrics, billing alarms | Centralizes Lambda tracebacks, audit logs (no PII/secrets), and notification-only spend alarms. |
| **AWS IAM & AWS SAM** | Least-privilege roles & ZIP-based IaC deployment | Isolates Lambda permissions per function and deploys infrastructure repeatably without Docker. |

---

## 3. End-to-End Data Flow

### Path A — Cold-Wave Trigger (Operator-Only)
1. Authenticated operator clicks **Simulate Cold Wave** in the dashboard (or EventBridge Scheduler fires), calling `POST /api/v1/triggers/cold-wave` with a synthetic `ward_id` and simulated temperature drop.
2. `ApiLambda` verifies operator authorization, queries `khidki_households` by `ward_id`, creates idempotent `PENDING_RESPONSE` check-in records in `khidki_checkins` (with short-lived signed household check-in tokens for synthetic test distribution), and returns the generated `checkin_id` list.

### Path B — Fast Hindi Text Check-In (Synchronous)
1. Authorized household UI submits Hindi text (with `Idempotency-Key`) to `POST /api/v1/checkins/{checkin_id}/respond`.
2. `ApiLambda` validates caller ownership of `checkin_id` and input schema via standard-library Python validation in `shared/`.
3. `ApiLambda` calls the **AI Extractor** (`ai/` -> Amazon Bedrock) to obtain a strict JSON fact object separating **symptom indicators** from **environmental indicators**.
4. `ApiLambda` passes those extracted facts to the **Deterministic Risk Engine** (`risk_engine/`) and **Message Verifier**.
   - If Bedrock fails or times out, `ApiLambda` evaluates any deterministic fallback signals or returns `NEEDS_CLARIFICATION_CAUTION` alongside the static **Emergency Help Pathway**.
5. **Persist Assessment Before Notification:** `ApiLambda` conditionally writes the complete `ASSESSED` record (`risk_tier`, `emergency_flag`, `verified_message_id`, and `sns_dispatch_status = "DISPATCH_PENDING"` if escalation is required, else `"NOT_REQUIRED"`) to `khidki_checkins` **before** calling SNS.
6. If `sns_dispatch_status == "DISPATCH_PENDING"`, `ApiLambda` conditionally claims the lock (`DISPATCH_PENDING -> DISPATCH_IN_PROGRESS` with `sns_lock_expires_at`), calls `sns.publish(...)`, and updates `sns_dispatch_status` to `DISPATCH_ATTEMPTED` (with `sns_message_id`) or `DISPATCH_FAILED` (keeping emergency guidance visible regardless of SNS outcome).
7. `ApiLambda` returns the verified message, emergency guidance (when applicable), and non-detector disclaimer synchronously (`200 OK`).

### Path C — Browser Voice Check-In (Asynchronous — Avoids 30s HTTP API Integration Timeout)
1. Browser records Hindi audio via `MediaRecorder` (`audio/webm` or `audio/ogg`, UI auto-stops at `<= 30s` and enforces `<= 5 MB`).
2. Authorized household frontend calls `POST /api/v1/checkins/{checkin_id}/upload-url` with `{"content_type": "audio/webm", "content_length": 123456}`.
3. `ApiLambda` validates ownership, `content_type`, and size (`<= 5 MB`), generates a **unique server-controlled S3 key** `raw-audio/{household_id}/{checkin_id}/{upload_attempt_id}.webm`, stores `active_attempt_id` in DynamoDB (`status = "UPLOAD_READY"`), and returns a 5-minute pre-signed PUT URL signed with exact `Content-Type`, `Content-Length`, and **`If-None-Match: *`**.
4. Browser uploads audio directly to private S3 (`PUT` sending `If-None-Match: *`). Any second PUT against the same URL fails with S3 `412 Precondition Failed`.
5. Frontend calls `POST /api/v1/checkins/{checkin_id}/respond` with `{"input_mode": "voice", "upload_attempt_id": "..."}` (server resolves `audio_s3_key` from DynamoDB—never trusting a raw client S3 key).
6. `ApiLambda` verifies `upload_attempt_id` is unused (`SUBMITTED` transition), calls S3 `HeadObject` (authorized via `s3:GetObject`) to verify **metadata only** (object existence, `ContentLength <= 5 MB`, `ContentType`), sets `processing_deadline_at = now + 135s`, conditionally transitions DynamoDB to `TRANSCRIBING`, invokes `VoiceProcessorLambda` asynchronously (`InvocationType="Event"`), and immediately returns `202 Accepted`. *(If async invoke fails synchronously, `ApiLambda` marks `FAILED_ASYNC_PROCESSING` immediately.)*
7. `VoiceProcessorLambda` (`120s` timeout) downloads/inspects actual audio bytes & duration, starts **Amazon Transcribe** (`LanguageCode="hi-IN"`, deterministic job ID `khidki-{checkin_id}-{upload_attempt_id}`), polls within a `<= 90s` budget, retrieves the transcript, runs **Bedrock Extractor -> Deterministic Risk Engine -> Verifier -> Conditional DynamoDB (`ASSESSED` + `DISPATCH_PENDING`/`NOT_REQUIRED`) -> Idempotent SNS**, or marks `FAILED_INVALID_AUDIO` / `FAILED_TRANSCRIPTION` / `FAILED_TIMEOUT`.
8. If `VoiceProcessorLambda` exhausts async retries (`MaximumRetryAttempts: 1`), Lambda's **`OnFailure` destination invokes `VoiceFailureHandlerLambda`**, which conditionally transitions `TRANSCRIBING -> FAILED_ASYNC_PROCESSING`.
9. Frontend polls `GET /api/v1/checkins/{checkin_id}` on a bounded schedule (every `3s` up to `90s`). If still `TRANSCRIBING` past `processing_deadline_at` (`135s`), `ApiLambda` reconciles stale state to `FAILED_TIMEOUT` on read.

---

## 4. Trust Boundary & Deterministic Safety Classification

Khidki enforces a strict architectural firewall between probabilistic AI and deterministic safety logic:

```text
[Hindi Text / Transcript]
          │
          ▼
┌───────────────────────────────────────────┐
│  ai/ (Bedrock Extractor)                  │  <-- Probabilistic: outputs ONLY structured JSON facts
│  Separates Symptoms vs. Environment       │      NO safety advice or classification allowed
└─────────┬─────────────────────────────────┘
          │ Explicit Stdlib Schema Validation (shared/)
          ▼
┌───────────────────────────────────────────┐
│  risk_engine/ (Pure Python, 0 AWS/LLM)    │  <-- Single Deterministic Precedence Hierarchy:
│  1. Emergency evidence -> EMERGENCY_PATHWAY│
│  2. Confirmed coal     -> HIGH_RISK       │
│  3. Missing/unknown    -> NEEDS_CLARIFICATION_CAUTION
│  4. Sufficient neg.    -> LOW_REPORTED_RISK_UNVERIFIED
└─────────┬─────────────────────────────────┘
          │ message_id + risk_tier
          ▼
┌───────────────────────────────────────────┐
│  Message Verifier (Approved Whitelist)    │  <-- Static reviewed Hindi/English templates only
└───────────────────────────────────────────┘
```

### Single Deterministic Precedence Hierarchy (`risk_engine/`)
1. **Priority 1 — `EMERGENCY_PATHWAY`:** Any identified emergency evidence or CO **symptom indicator** (`headache`, `dizziness`, `nausea_or_vomiting`, `confusion_or_drowsiness`, `shortness_of_breath`, `loss_of_consciousness`, or acute smoke-illness report) immediately classifies as `EMERGENCY_PATHWAY`—**even if** environmental fields (`coal_burning_indoors`, `window_open`) are missing, unknown, or contradictory. Missing information must never suppress an identified emergency.
2. **Priority 2 — `HIGH_RISK`:** Absent emergency symptoms, **confirmed indoor coal/`angithi` burning** (`coal_burning_indoors == True`) always classifies as `HIGH_RISK` **regardless** of open windows (`window_open == True`) or unrelated missing/unknown ventilation details. *(No `ELEVATED_RISK` alternative exists.)*
3. **Priority 3 — `NEEDS_CLARIFICATION_CAUTION`:** Absent emergency evidence and without confirmed indoor coal burning, **any** missing, `unknown`, `null`, unparseable, or contradictory required indicator (including `symptoms_reported == "unknown"` even when `coal_burning_indoors == False`!) classifies as `NEEDS_CLARIFICATION_CAUTION`—never safe.
4. **Priority 4 — `LOW_REPORTED_RISK_UNVERIFIED`:** Permitted **only** when there is **explicitly sufficient negative evidence**: symptom indicators are explicitly negative/absent (`symptoms_reported == False`) **AND** indoor coal/solid-fuel burning is explicitly negative/absent (`coal_burning_indoors == False`) **AND** no required field is missing, unknown, or contradictory. Always carries the disclaimer that Khidki is not a CO detector and cannot verify household safety.

### Additional Mandatory Safety Rules
- **Distinguish Environmental Indicators from Symptoms:** Schemas and prompts strictly separate **symptoms** (human physical effects) from **environment** (`coal_burning_indoors`, `window_open`, `enclosed_sleeping_area`, `visible_smoke_or_soot`). Never blend `unknown` symptoms with negative environmental answers to produce low risk.
- **Independent Emergency-Help Pathway:** The Amplify UI renders a persistent, static **Emergency Help Card** (evacuate outdoors to fresh air immediately, seek urgent medical care, local emergency numbers) completely independent of Bedrock, Transcribe, and backend APIs. Backend failure fallbacks also include static emergency guidance.
- **Evacuation-First Guidance:** Never display instructions that could encourage a symptomatic person to remain inside to extinguish or handle the fuel source.
- **Official Citations Mandatory:** Aditya Main must document verifiable official public-health citations (WHO / ICMR / NDMA / CDC) and obtain review approval for all Hindi/English templates in `risk_engine/` before safety-rule implementation.

---

## 5. Minimal Authentication & Authorization Architecture

*(Design only — Cognito or other auth services are **not** provisioned in Module 2A.)*

### Access Control Matrix
| Operation / Endpoint | Allowed Principal | Server-Side Enforcement |
|---|---|---|
| `POST /api/v1/triggers/cold-wave` | **Operator only** | Reject household/anonymous callers with `401` / `403`. |
| `GET /api/v1/dashboard/wards` | **Operator only** | Reject household/anonymous callers with `401` / `403`. |
| `POST /api/v1/checkins/{id}/upload-url` | **Assigned Household** (or operator) | Validate household token `(household_id, checkin_id, exp)` against DynamoDB record (`401`/`403`); generate server-owned S3 key. |
| `POST /api/v1/checkins/{id}/respond` | **Assigned Household** (or operator) | Validate token scope matches `checkin_id` owner (`401`/`403`); resolve `audio_s3_key` from DynamoDB by `upload_attempt_id`. |
| `GET /api/v1/checkins/{id}` | **Assigned Household** or **Operator** | Validate household token matches record's `household_id`/`checkin_id` or caller holds verified `operator` session (`401`/`403`). |

### Operator Authentication Lifecycle & Secret Handling
- **No Secrets in Frontend:** Never embed permanent operator credentials, API keys, or HMAC signing secrets inside React code or `VITE_*` variables.
- **Session Issuance & Storage:** Operators authenticate against an operator auth boundary (Cognito Hosted UI JWT in Option A, or dedicated backend `/api/v1/operator/login` verifying credentials stored in AWS Secrets Manager/SSM and issuing short-lived `HttpOnly; Secure; SameSite=Strict` cookie or short-lived in-memory bearer JWT in Option B).
- **Expiration & Revocation:** Operator sessions expire in **2–4 hours**; household check-in tokens expire in **15–60 minutes**. Both carry a `token_version` / `jti` checked against server-side revocation state (`revoked` / `min_token_version`) so compromised or logged-out tokens can be revoked immediately.
- **Authorization Cache Boundaries:** API Gateway authorizer caching must either be **disabled (`TTL = 0`)** or scoped strictly per `(token, method, exact resource ARN)` with short TTL (`<= 60s`) so revocation takes effect promptly and cached decisions **never** bleed across different `checkin_id` paths.
- **Secure Household Token Distribution:** During simulated cold-wave triggers, synthetic check-in links are returned only to the authenticated operator dashboard (or sent to synthetic test recipients). The React client moves any launch token from URL fragment (`#token=...`, avoiding server/Referer logs) into an in-memory `Authorization: Bearer` header and clears the URL bar immediately; tokens are never logged to CloudWatch.
- **CORS & Throttling:** API Gateway HTTP API CORS `AllowOrigins` restricted strictly to the Amplify HTTPS origin (plus `http://localhost:5173` in `dev` only); route throttling enabled (e.g., rate `10` req/s, burst `20`).

---

## 6. S3 Upload Integrity, Voice Pipeline Reliability & SNS State Machine

### S3 Upload Integrity
1. **Unique Server-Generated S3 Keys:** `raw-audio/{household_id}/{checkin_id}/{upload_attempt_id}.webm` (UUID/ULID `upload_attempt_id`).
2. **Conditional PUT (`If-None-Match: *`):** Pre-signed PUT signs `If-None-Match: "*"`, `Content-Type`, and exact `Content-Length` (`<= 5 MB`). Browser must send `If-None-Match: *`. S3 rejects any repeated PUT to the same URL/key with `412 Precondition Failed`, preventing overwrites.
3. **S3 CORS Requirements:** Allow `PUT` only from the Amplify origin (plus `localhost` in `dev`), `AllowedHeaders: ["Content-Type", "If-None-Match", "x-amz-*"]`, `ExposeHeaders: ["ETag"]`, `MaxAgeSeconds: 300`.
4. **`HeadObject` Metadata-Only Boundary:** `ApiLambda` calls S3 `HeadObject` (authorized via `s3:GetObject` IAM permission) to confirm object existence, `ContentLength <= 5 MB`, and `ContentType` before queuing voice processing. `HeadObject` checks **metadata only**—it cannot verify real audio headers or duration.
5. **Actual Audio Byte & Duration Validation:** `VoiceProcessorLambda` inspects the uploaded audio stream/header (rejecting empty, non-audio, or malformed bytes immediately as `FAILED_INVALID_AUDIO` without wasting Transcribe calls) and handles Transcribe duration/codec rejection cleanly (`FAILED_TRANSCRIPTION`). UI `MediaRecorder` enforces a `30s` stop timer.
6. **Retention:** S3 Lifecycle rule expires `raw-audio/` and `transcripts/` after **7 days** (Block Public Access ON, SSE-S3 encryption).

### Async Failure Recovery & Stale-State Prevention
- **Explicit Recovery Mechanism:** `VoiceProcessorLambda` uses `EventInvokeConfig` (`MaximumRetryAttempts: 1`) with an **`OnFailure` destination invoking `VoiceFailureHandlerLambda`** (alternatively, an SQS DLQ *explicitly consumed by* `VoiceFailureHandlerLambda`—a queue alone never updates DynamoDB).
- **Deadlines & Stale Recovery:**
  - `VoiceProcessorLambda` timeout: **`120s`**; internal Transcribe polling budget: **`<= 90s`**.
  - Frontend polling budget: **`<= 90s`** (`30` polls x `3s`).
  - Server-side `processing_deadline_at`: **`now + 135s`** stored when entering `TRANSCRIBING`.
  - If `VoiceFailureHandlerLambda` triggers—or if `GET /checkins/{id}` / a new `POST /respond` observes `status == "TRANSCRIBING"` past `processing_deadline_at`—DynamoDB conditionally transitions `TRANSCRIBING -> FAILED_ASYNC_PROCESSING` or `FAILED_TIMEOUT`, preventing permanent `TRANSCRIBING` states.
- **Explicit Check-In States:**
  - In-flight: `PENDING_RESPONSE`, `UPLOAD_READY`, `TRANSCRIBING`
  - Terminal / Retryable: `ASSESSED`, `FAILED_INVALID_AUDIO`, `FAILED_TRANSCRIPTION`, `FAILED_ASYNC_PROCESSING`, `FAILED_TIMEOUT`, `FAILED_EXTRACTION` *(sticky `EMERGENCY_PATHWAY` cannot be downgraded by later retries)*.

### SNS Reliability & Notification State Enumeration
Consistent 6-state enumeration for `sns_dispatch_status`:
- `NOT_REQUIRED`
- `DISPATCH_PENDING`
- `DISPATCH_IN_PROGRESS`
- `DISPATCH_ATTEMPTED`
- `DISPATCH_FAILED`
- `DISPATCH_UNKNOWN`

**Ordering & Crash Handling:**
1. **Persist Assessment First:** Conditionally save `status = "ASSESSED"`, `risk_tier`, `emergency_flag`, `verified_message_id`, and `sns_dispatch_status = "DISPATCH_PENDING"` (for `EMERGENCY_PATHWAY` / `HIGH_RISK`, else `"NOT_REQUIRED"`) **before** calling SNS.
2. **Claim Lock & Publish:** Conditionally update `DISPATCH_PENDING -> DISPATCH_IN_PROGRESS` with `sns_lock_expires_at = now + 30s`, then call `sns.publish(...)`.
3. **Record Outcome:** Update `DISPATCH_ATTEMPTED` (with `sns_message_id`) on success, or `DISPATCH_FAILED` on `ClientError`.
4. **Stale Lock / Crash-After-Publish Recovery:** If a Lambda crashes after `sns.publish` before updating DynamoDB (`DISPATCH_IN_PROGRESS` past `sns_lock_expires_at`), reconciliation transitions the record to **`DISPATCH_UNKNOWN`** (never falsely `NOT_REQUIRED` or `DELIVERED`, and avoiding blind automatic duplicate publishes).
5. **No Delivery/Exactly-Once Claim:** Khidki never claims exactly-once publication or guaranteed citizen delivery; emergency guidance remains visible in the UI and API regardless of `sns_dispatch_status`.

---

## 7. Team Module Ownership & Integration Boundaries

| Teammate | Owned Folders | Responsibilities & Integration Boundary |
|---|---|---|
| **Hamzah** | `infrastructure/`, `docs/api/`, `docs/architecture/`, `shared/`, `.github/` | SAM `template.yaml`, IAM roles, API contract lock-in, GitHub PR merges, CI/CD, QA, AWS deployment |
| **Aditya Main** | `ai/`, `risk_engine/`, `data/synthetic/` | Bedrock extraction prompts/parser, Transcribe/Polly adapters, deterministic rules, official-source registry, verifier, `risk_engine` unit tests |
| **Aditya Singh** | `backend/`, `tests/` (backend) | API Gateway Lambda handlers, auth/ownership checks, DynamoDB conditional repositories, S3 pre-signed URLs, SNS publisher, `VoiceFailureHandlerLambda`, backend unit tests |
| **Shyam** | `frontend/` | React + Vite check-in UI, persistent Emergency Help Card, browser `MediaRecorder` conditional upload flow, bounded polling UI, operator ward dashboard, Amplify config |

*Boundary rule:* `backend/` calls `ai/` and `risk_engine/` through standard-library typed `dataclasses` and pure-Python validators in `shared/`. Neither `ai/` nor `risk_engine/` writes directly to DynamoDB, S3, SNS, or API Gateway.

---

## 8. Proposed DynamoDB Entities & Access Patterns

Two explicit On-Demand (`PAY_PER_REQUEST`) tables:

### Table 1: `khidki_households` (Synthetic Only)
- **PK:** `household_id` (String, e.g., `hh-synth-001`)
- **GSI (`ward_id-index`):** PK `ward_id` (String)
- **Attributes:** `ward_id`, `preferred_language` (`hi-IN`), `synthetic_contact_label` (never real PII/phone numbers), `opt_in_status`, `created_at`

### Table 2: `khidki_checkins`
- **PK:** `checkin_id` (String, ULID/UUID)
- **GSI (`ward_id-created_at-index`):** PK `ward_id` (String), SK `created_at` (ISO-8601 String)
- **Attributes:**
  - `household_id`, `ward_id`, `trigger_source`, `created_at`, `updated_at`, `processing_deadline_at`
  - `status` (`PENDING_RESPONSE` | `UPLOAD_READY` | `TRANSCRIBING` | `ASSESSED` | `FAILED_*`)
  - `active_attempt_id`, `upload_state`, `processed_idempotency_keys`, `input_mode`, `audio_s3_key`, `transcript_text`
  - `extracted_facts` (Map strictly separating `symptoms` and `environment`), `risk_tier`, `emergency_flag`, `matched_rule_ids`, `verified_message_id`
  - `sns_dispatch_status` (`NOT_REQUIRED` | `DISPATCH_PENDING` | `DISPATCH_IN_PROGRESS` | `DISPATCH_ATTEMPTED` | `DISPATCH_FAILED` | `DISPATCH_UNKNOWN`), `sns_lock_expires_at`, `sns_message_id`, `failure_reason`

---

## 9. Proposed Core REST API Endpoints (Not Yet Implemented)

1. **`POST /api/v1/triggers/cold-wave`** *(Operator-only)*
   - Request: `{"ward_id": "ward-07", "simulated_temp_c": 4.2, "idempotency_key": "..."}`
   - Response (`201`): `{"ward_id": "ward-07", "created_checkins": [{"checkin_id": "chk-01", "household_token": "..."}]}`
2. **`POST /api/v1/checkins/{checkin_id}/upload-url`** *(Household-scoped)*
   - Request: `{"content_type": "audio/webm", "content_length": 124500}`
   - Response (`200`): `{"upload_attempt_id": "att-01", "upload_url": "https://...", "required_headers": {"Content-Type": "audio/webm", "If-None-Match": "*"}, "expires_in_seconds": 300}`
3. **`POST /api/v1/checkins/{checkin_id}/respond`** *(Household-scoped)*
   - Text Request: `{"input_mode": "text", "text": "...", "idempotency_key": "..."}` -> `200 OK` with `risk_tier`, `emergency_flag`, `verified_message`, `emergency_help` (when applicable), `sns_dispatch_status`, and `disclaimer`.
   - Voice Request: `{"input_mode": "voice", "upload_attempt_id": "att-01", "idempotency_key": "..."}` -> `202 Accepted` (`{"checkin_id": "...", "status": "TRANSCRIBING"}`).
4. **`GET /api/v1/checkins/{checkin_id}`** *(Household-scoped or Operator)*
   - Response (`200`): Status, structured facts (no raw PII), `risk_tier`, `emergency_flag`, `verified_message`, `sns_dispatch_status`, `disclaimer`.
5. **`GET /api/v1/dashboard/wards?ward_id=ward-07`** *(Operator-only)*
   - Response (`200`): Ward aggregates by `risk_tier`, active `EMERGENCY_PATHWAY` items, and `sns_dispatch_status`.

---

## 10. Least-Privilege IAM Roles & Pure-Python Packaging Consistency

### IAM Roles & Scoped Permissions
*(Note: S3 `HeadObject` is an API operation authorized by the **`s3:GetObject`** IAM action; `s3:HeadObject` is not a valid IAM policy action and is excluded.)*

- **`KhidkiApiLambdaRole`:**
  - **CloudWatch Logs:** `logs:CreateLogStream`, `logs:PutLogEvents` on `/aws/lambda/<api-fn>` log group ARN.
  - **DynamoDB:** `dynamodb:GetItem`, `dynamodb:PutItem`, `dynamodb:UpdateItem` on `khidki_households` & `khidki_checkins` ARNs; `dynamodb:Query` on those table ARNs and `.../index/ward_id-index`, `.../index/ward_id-created_at-index`.
  - **S3:** `s3:PutObject` and `s3:GetObject` (authorizing `HeadObject` metadata checks) scoped strictly to `arn:aws:s3:::<audio-bucket>/raw-audio/*`.
  - **Bedrock (Sync Text Path):** `bedrock:InvokeModel` (and `bedrock:GetInferenceProfile` if using cross-region inference profiles) scoped to the approved model/profile ARN(s).
  - **Lambda:** `lambda:InvokeFunction` scoped exclusively to `KhidkiVoiceProcessorFunction` ARN.
  - **SNS:** `sns:Publish` scoped exclusively to `KhidkiEscalationTopic` ARN.
- **`KhidkiVoiceProcessorRole`:**
  - **CloudWatch Logs:** `logs:CreateLogStream`, `logs:PutLogEvents` on `/aws/lambda/<voice-fn>` log group ARN.
  - **S3:** `s3:GetObject` on `arn:aws:s3:::<audio-bucket>/raw-audio/*`; `s3:GetObject`, `s3:PutObject` on `arn:aws:s3:::<audio-bucket>/transcripts/*`.
  - **Transcribe:** `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob` *(AWS Transcribe job actions require `*` resource scoping; S3 bucket prefix permissions remain strictly scoped)*.
  - **Bedrock:** `bedrock:InvokeModel` (and `bedrock:GetInferenceProfile` if needed) scoped to approved model/profile ARN(s).
  - **DynamoDB:** `dynamodb:GetItem`, `dynamodb:UpdateItem` on `khidki_checkins` ARN.
  - **SNS:** `sns:Publish` scoped exclusively to `KhidkiEscalationTopic` ARN.
  - **Async Failure Destination:** `lambda:InvokeFunction` scoped exclusively to `KhidkiVoiceFailureHandlerFunction` ARN.
- **`KhidkiVoiceFailureHandlerRole`:**
  - **CloudWatch Logs:** `logs:CreateLogStream`, `logs:PutLogEvents` on `/aws/lambda/<failure-handler-fn>` log group ARN.
  - **DynamoDB:** `dynamodb:GetItem`, `dynamodb:UpdateItem` scoped exclusively to `khidki_checkins` ARN (no S3, Bedrock, Transcribe, or SNS permissions).
- **`KhidkiDeployRole`:** Scoped CloudFormation, SAM artifact S3 bucket, IAM role creation/PassRole for Khidki roles only, Lambda, HTTP API, DynamoDB, SNS, CloudWatch Logs.

### Runtime Validation & Pure-Python Packaging Consistency
- Lambda runtime code (`shared/`, `backend/`, `ai/`, `risk_engine/`) uses **Python standard-library `dataclasses` and explicit pure-Python validators**—never bundling `pydantic` (`pydantic-core`) into Windows ZIP deployments. `pydantic 2.14.1`, `pytest`, `ruff`, and `moto` remain local `.venv` dev/test tools only.
- **Python Runtime Target:** `python3.14` is preferred to match the verified local `Python 3.14.10` interpreter (with `python3.13` retained as the alternative), subject to `sam build` / dependency compatibility and live `ap-south-1` Lambda verification. Note that **Ruff syntax/target settings do not replace executing tests on the target Python interpreter**.

---

## 11. Unverified Estimates, Cost Safeguards & Risks

- **Latency & Cost Figures Are Unverified Estimates:**
  - *Unverified latency estimates:* Sync text path ~1–3s; Amazon Transcribe batch job ~15–45s.
  - *Unverified cost estimate:* **~$1–$8 USD** total over 3–4 hackathon days, **assuming** ~100–300 test check-ins, audio clips `<= 30s`, lightweight Bedrock model token limits (`max_tokens <= 400`), On-Demand DynamoDB, and S3 7-day expiry.
- **Budget Safeguards (Notification-Only — Not a Hard Cap):**
  - Configure **AWS Budgets** alerts at **$5, $20, and $50** against the $100 promotional credits.
  - **Critical Clarification:** AWS Budgets and CloudWatch billing alarms send **notifications only**—they **do not enforce a hard spending cap** or stop Bedrock, Transcribe, or Lambda calls. Application controls (API Gateway throttling, `<= 5 MB` audio limit, `max_tokens`, `90s` polling cap) are the active runtime guardrails.
- **Pending Account Verification:** Bedrock model access, `ap-south-1` `python3.14` / `python3.13` runtime availability, and IAM permissions remain **unverified** until live AWS account checks in Module 3.
- **SNS India SMS Restrictions:** New AWS accounts start in the SNS SMS Sandbox, and production Indian SMS requires TRAI DLT registration in `ap-south-1`/`ap-south-2`. Use email/HTTPS + max 1–2 OTP-verified synthetic test numbers; always report `DISPATCH_ATTEMPTED`.

---

## 12. Proposed Acceptance Test Matrix *(Proposed — Not Executed)*

| Category | Test Case ID & Scenario | Expected Outcome |
|---|---|---|
| **Safety** | `SAF-01`: Symptom (`headache`) reported, `coal_burning_indoors` & `window_open` missing (`null`) | `EMERGENCY_PATHWAY`, `emergency_flag=True`, evacuation-first message, non-detector disclaimer |
| **Safety** | `SAF-02`: `coal_burning_indoors=True`, `window_open=True`, no symptoms | `HIGH_RISK` (open window never marks indoor coal safe) |
| **Safety** | `SAF-03`: No symptoms, `coal_burning_indoors=null` or ambiguous Hindi text | `NEEDS_CLARIFICATION_CAUTION` (never classified safe) |
| **Safety** | `SAF-04`: Bedrock throws error / returns invalid JSON | Fallback `NEEDS_CLARIFICATION_CAUTION` + static Emergency Help Pathway displayed |
| **Safety** | `SAF-05`: Verified template check | All returned safety guidance matches reviewed template IDs; zero instructions to stay inside & extinguish; zero "CO detector" claims |
| **Safety** | `SAF-06`: Confirmed indoor coal (`coal_burning_indoors=True`) with unknown ventilation (`window_open=null`), no symptoms | `HIGH_RISK` (confirmed coal never downgraded to `NEEDS_CLARIFICATION_CAUTION` or low risk) |
| **Safety** | `SAF-07`: Unknown symptoms (`symptoms_reported="unknown"`) with negative environmental fields (`coal_burning_indoors=False`) | `NEEDS_CLARIFICATION_CAUTION` (never `LOW_REPORTED_RISK_UNVERIFIED` without explicitly negative symptoms) |
| **Auth** | `AUTH-01`: Household token calls `POST /triggers/cold-wave` or `GET /dashboard/wards` | `403 Forbidden` |
| **Auth** | `AUTH-02`: Household A calls `POST /upload-url`, `POST /respond`, or `GET /checkins/{B}` | `403 Forbidden` |
| **Auth** | `AUTH-03`: Client sends unauthorized `audio_s3_key` or unauthenticated request | `401 Unauthorized` / `403 Forbidden` |
| **Auth** | `AUTH-04`: Request from disallowed CORS origin | Preflight/origin rejected by API Gateway & S3 |
| **Auth** | `AUTH-05`: Expired or incorrectly scoped household token | `401 Unauthorized` (expired/invalid) or `403 Forbidden` (mismatched `household_id`/`checkin_id`) |
| **Failure** | `FAIL-01`: Malformed JSON body or unsupported `content_type` / `> 5 MB` audio | `400 Bad Request` (`upload-url` / `respond` rejected cleanly) |
| **Failure** | `FAIL-02`: Amazon Transcribe job fails or exceeds 90s polling budget | `status = "FAILED_TRANSCRIPTION"` or `"FAILED_TIMEOUT"`, UI offers text fallback + Emergency Help Card |
| **Async** | `ASYNC-01`: Background worker exhausts retries | `OnFailure` invokes `VoiceFailureHandlerLambda`; transitions `TRANSCRIBING -> FAILED_ASYNC_PROCESSING` (never stuck) |
| **Async** | `ASYNC-02`: Browser polling expires before processing completes | Frontend stops at 90s, shows retry/text fallback + static Emergency Help Card; backend reconciles stale `TRANSCRIBING -> FAILED_TIMEOUT` past `135s` |
| **Idempotency** | `IDEM-01`: Duplicate `POST /respond` with same `upload_attempt_id` / `Idempotency-Key` | Returns existing `202`/`200` state; no second Transcribe job, Bedrock call, or SNS publish |
| **Idempotency** | `IDEM-02`: Stale async `VoiceProcessorLambda` finishes after newer attempt succeeded | Conditional DynamoDB update rejects stale write cleanly |
| **Notification** | `NOTIF-01`: Emergency check-in retried at Lambda layer | Assessment persisted before SNS; at most one `sns.publish` (`DISPATCH_ATTEMPTED`), never `"DELIVERED"` |
| **Notification** | `NOTIF-02`: `sns.publish` raises `ClientError` | `sns_dispatch_status = "DISPATCH_FAILED"`, `EMERGENCY_PATHWAY` still persisted and shown |
| **Notification** | `NOTIF-03`: Crash after `sns.publish` before persistence update | Lock expires and state resolves to `DISPATCH_UNKNOWN` (never `NOT_REQUIRED` or `DELIVERED`); `ASSESSED` emergency record intact |
| **Voice** | `VOICE-01`: Two `upload-url` calls for same `checkin_id` | Two distinct server-generated `upload_attempt_id` S3 keys; prior S3 object never overwritten |
| **Voice** | `VOICE-02`: Same pre-signed URL reused for second PUT | S3 rejects overwrite (`412 Precondition Failed` via `If-None-Match: *`) and server rejects replayed `upload_attempt_id` |
| **Voice** | `VOICE-03`: Invalid audio bytes with valid MIME metadata (`audio/webm`) | `HeadObject` passes metadata check; `VoiceProcessorLambda` rejects corrupt audio cleanly -> `FAILED_INVALID_AUDIO` + text fallback + Emergency Help Card |

---

## 13. Minimal Demo Sequence & Module 2 Acceptance Criteria

### Minimal 3-Minute Demo Sequence
1. Operator logs in and triggers simulated cold wave (`POST /triggers/cold-wave`) on `ward-07` synthetic households.
2. Household submits Hindi text or browser voice reporting indoor `angithi` + open window -> `HIGH_RISK` + verified Hindi guidance + non-detector disclaimer.
3. Household submits Hindi text reporting dizziness near `angithi` -> immediate **`EMERGENCY_PATHWAY`**, evacuation-first guidance, and **`DISPATCH_ATTEMPTED`** on the operator dashboard.
4. Household submits ambiguous text -> `NEEDS_CLARIFICATION_CAUTION` + persistent Emergency Help Card visible.

### Module 2 Acceptance Criteria
- [ ] Final independent Codex review passes on all four revised Module 2A documents.
- [ ] Hamzah completes the learning review and explicitly approves ADR-001 decisions (including `python3.14` vs. `python3.13` and auth model).
- [ ] Local `hamzah` is synchronized with `origin/hamzah` (`3b1cc15`, `49e2b14`) upon Hamzah's authorization before committing Module 2A.
