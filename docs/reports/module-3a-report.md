# Module 3A Report — API Contracts, Shared Schemas & Learning Checkpoint

**Project:** Khidki (Angithi Alert)  
**Date:** 20 December 2026 (Revised for Codex Review Corrections)  
**Branch:** `hamzah` (`1c3e8d0`)  
**Status:** Revised — Awaiting Final Codex Re-Review & Hamzah Approval  

---

## Part 1 — Beginner-Friendly Learning Checkpoint (Task 11)

### 10 Core API & Contract Concepts (with Khidki Examples)

1. **What an API Contract Is:**
   A strict written agreement between Shyam's React frontend, Aditya Singh's Python backend, Aditya Yadav's AI/risk engine, and Hamzah's AWS infrastructure—specifying exact URLs, headers, JSON fields, and status codes so nobody guesses field names.
2. **OpenAPI vs. JSON Schema:**
   - **OpenAPI (`docs/api/openapi.yaml`)** describes the *entire HTTP API*: endpoints (`/api/v1/checkins/{checkin_id}/respond`), HTTP methods (`POST`), auth headers, and status codes (`200`, `202`, `403`).
   - **JSON Schema (`shared/contracts/*.schema.json`)** describes the *shape and cross-field rules of individual JSON objects* (e.g., `CheckInRecord` enforces `ASSESSED -> non-null assessment`, and `RiskAssessmentResult` enforces `EMERGENCY_PATHWAY <-> emergency_flag=true`).
3. **Request and Response Payloads:**
   - **Request:** What the caller sends (e.g., `{"input_mode": "text", "text": "..."}`).
   - **Response:** What the server returns (`HouseholdCheckInView` allowlist for household tokens; `CheckInRecord` for operators).
4. **Authentication vs. Authorization:**
   - **Authentication (`401`):** Proving *who* you are (`Authorization: Bearer <token>` from `/operator/login` or scoped household token).
   - **Authorization (`403`):** Checking *what* you may access (a household token for `hh-synth-ward07-001` cannot call `/dashboard/wards` or read `hh-synth-ward07-002`).
5. **HTTP Methods and Status Codes:**
   - `POST` creates/submits actions (`201` cold-wave trigger, `200` sync text assessment, `202` async voice accepted); `GET` reads/polls state (`200`).
   - `400` bad input, `401` unauthenticated, `403` forbidden, `404` missing, `409` invalid state/idempotency conflict, `412` S3/upload precondition failed, `413` `> 5 MB`, `429` throttled, `500`/`503` server/downstream error.
6. **Synchronous vs. Asynchronous APIs:**
   - **Sync (`200`):** Hindi text check-ins finish in one HTTP call (with a 20s internal fallback guard inside HTTP API v2's 30s limit).
   - **Async (`202` + `GET` poll):** Browser voice uploads go directly to S3, `POST /respond` returns `202` (`TRANSCRIBING`), and the UI polls `GET /checkins/{id}` every `3s` up to `90s`.
7. **Idempotency:**
   Sending the same `POST /respond` twice with the same `Idempotency-Key` (or `upload_attempt_id`) returns the existing assessment/status instead of running Bedrock, Transcribe, or SNS twice.
8. **State Machines:**
   Strict allowed transitions (`PENDING_RESPONSE` -> `UPLOAD_READY` -> `TRANSCRIBING` -> `ASSESSED` or explicit `FAILED_*`, plus `NOT_REQUIRED` / `DISPATCH_PENDING` -> `DISPATCH_IN_PROGRESS` -> `DISPATCH_ATTEMPTED`/`FAILED`/`UNKNOWN`) enforced by DynamoDB `ConditionExpression` requiring `active_attempt_id`, `processing_state`, and unexpired `processing_deadline_at`.
9. **How Frontend, Backend, and AI Use Shared Schemas:**
   AI outputs `ParsedExtraction` (`shared/contracts/parsed_response.schema.json`), `risk_engine` transforms it into `RiskAssessmentResult` (always evaluating canonical precedence before any legacy label mapping), Backend persists `CheckInRecord` and serves `HouseholdCheckInView` to households, and Frontend renders backend verdicts verbatim.
10. **How API Contracts Inform AWS Infrastructure:**
    Defining `POST /upload-url` (`If-None-Match: *`, `<= 5 MB`) tells Module 4 SAM infrastructure exactly what S3 CORS headers, bucket prefix IAM (`s3:PutObject`, `s3:GetObject` for `HeadObject`), API Gateway HTTP API routes, DynamoDB GSIs, and throttling limits to provision.

### Five Questions Before Approving These Contracts
1. Why does `ParsedExtraction` keep `symptoms_reported: null` instead of converting missing answers to `false`?
2. Why does `POST /checkins/{id}/respond` accept `upload_attempt_id` rather than letting the browser pass an arbitrary `audio_s3_key`?
3. What is the difference between S3 returning `412 Precondition Failed` on a repeated audio `PUT` and the Khidki API returning `409 Conflict` when a check-in is already `ASSESSED`?
4. Why do we return `Bearer` tokens in memory across Amplify (`*.amplifyapp.com`) and API Gateway (`*.execute-api.ap-south-1.amazonaws.com`) instead of `SameSite=Strict` cookies?
5. Why must `safety_message_text` be `null` whenever `message_approval_status` is `PENDING_REVIEW` or `BLOCKED`, while `emergency_help` stays populated?

---

## Part 2 — Module 3A Final Report (Revised for Codex Review)

### 1. Module Summary
Module 3A established and hardened the canonical OpenAPI 3.1.0 specification, Draft 2020-12 JSON Schemas with cross-field safety invariants, validated synthetic examples, role-projected `HouseholdCheckInView`, three lifecycle state machines, a 50-case proposed test matrix, and a team integration guide—strictly without creating application code, SAM templates, AWS resources, or Git commits.

### 2. Exact Files Created / Updated (17 Untracked Files — Zero Modified Tracked Files)
- **API Docs (5):**
  - `docs/api/openapi.yaml`
  - `docs/api/api-contracts.md`
  - `docs/api/state-machines.md`
  - `docs/api/integration-guide.md`
  - `docs/api/contract-test-matrix.md`
- **Shared JSON Schemas (6):**
  - `shared/contracts/common-enums.schema.json`
  - `shared/contracts/parsed_response.schema.json`
  - `shared/contracts/risk-assessment.schema.json`
  - `shared/contracts/household.schema.json`
  - `shared/contracts/checkin.schema.json`
  - `shared/contracts/api-requests-responses.schema.json`
- **Synthetic JSON Examples (5):**
  - `shared/contracts/examples/household.example.json`
  - `shared/contracts/examples/parsed-extractions.example.json`
  - `shared/contracts/examples/checkin-assessed-emergency.example.json`
  - `shared/contracts/examples/error-response.example.json`
  - `shared/contracts/examples/ward-dashboard.example.json`
- **Report (1):**
  - `docs/reports/module-3a-report.md`

### 3. Final Endpoint Inventory (7 MVP Endpoints)
1. `POST /api/v1/operator/login` (Public, throttled)
2. `POST /api/v1/operator/logout` (`OPERATOR`)
3. `POST /api/v1/triggers/cold-wave` (`OPERATOR`, idempotent)
4. `POST /api/v1/checkins/{checkin_id}/upload-url` (`HOUSEHOLD` scoped or `OPERATOR`)
5. `POST /api/v1/checkins/{checkin_id}/respond` (`HOUSEHOLD` scoped or `OPERATOR`, idempotent; sync `200` `HouseholdCheckInView`/`CheckInRecord` or async `202`)
6. `GET /api/v1/checkins/{checkin_id}` (`HOUSEHOLD` scoped `HouseholdCheckInView` or `OPERATOR` `CheckInRecord`)
7. `GET /api/v1/dashboard/wards` (`OPERATOR`)

### 4. Codex Review Corrections Applied
1. **Cross-Field Draft 2020-12 Schema Invariants:** Enforced `ASSESSED -> non-null assessment`, `EMERGENCY_PATHWAY <-> emergency_flag=true`, `PENDING_REVIEW/BLOCKED -> safety_message_text=null`, `APPROVED -> non-empty text/valid ID/non-empty sources`, `EMERGENCY_PATHWAY/HIGH_RISK -> notification_state != NOT_REQUIRED`, `ASSESSED + symptoms_reported=true -> EMERGENCY_PATHWAY`, and `LOW_REPORTED_RISK_UNVERIFIED` forbidden with symptoms, confirmed indoor coal, partial/failed extraction, or unknown/missing required evidence.
2. **OpenAPI & JSON Schema Parity:** Aligned `minLength: 1`, `minItems: 1`, `pattern`, and conditional `allOf`/`if`/`then` blocks across all duplicated schemas (`StaticEmergencyHelp`, `ErrorDetail`, `ErrorResponse`, `OperatorSessionResponse`, `OperatorLogoutResponse`, `ColdWaveTriggerResponse`, `UploadUrlResponse`, `RespondAsyncAcceptedResponse`, `WardDashboardResponse`, `CheckInRecord`, `HouseholdCheckInView`, `RiskAssessmentResult`).
3. **Legacy AI Compatibility:** Canonical evidence evaluation (`symptoms_reported`, `combustion_source`, `indoor_use`) runs **before** any legacy `khidki_rules` label mapping so `NO_HAZARD_REPORTED` or `UNKNOWN` never suppresses emergency/high-risk evidence; `TP-003` without symptoms maps to `HIGH_RISK`.
4. **Asynchronous State Machine:** Worker DynamoDB writes require `active_attempt_id = :aid AND processing_state = :transcribing AND processing_deadline_at > :now`; stale/expired workers abort both before expensive ASR/LLM calls and before persistence; adopted `MaximumRetryAttempts: 0` (`90s` worker timeout, `80s` Transcribe poll, `105s` deadline, `90s` frontend poll); replaced `:failed_*` placeholders with explicit failure states.
5. **Household Response Boundary:** Added `HouseholdCheckInView` allowlist projection excluding internal `audio_s3_key`, `transcribe_job_name`, `sns_lock_expires_at`, `sns_message_id`, `active_attempt_id`, `upload_state`, `processing_deadline_at`, and raw `failure_reason`.
6. **50-Case Acceptance Test Matrix:** Preserved all 40 cases and added `CON-17` through `CON-26` (proposed only — not executed).

### 5. Document-Level Validation Performed (Not Runtime Tests)
- **Tools Available:** `PyYAML` (`True`), `jsonschema` (`True`, Draft 2020-12), `openapi_spec_validator` (`False` — not installed; full external OpenAPI 3.1 validator unavailable).
- **Positive Results:** `6/6` JSON Schemas passed `Draft202012Validator.check_schema`; `7/7` endpoints and `0` missing internal `$ref`s in `openapi.yaml`; `9/9` positive payload validations (`7` supplied example payloads + `HouseholdCheckInView` + valid `LOW_REPORTED_RISK_UNVERIFIED` check-in) passed; canonical enums matched identically.
- **Negative Parity Results:** `21/21` negative schema tests (`CON-17`..`CON-24` invariants + empty-string parity + `HouseholdCheckInView` internal-field rejection) were **rejected by BOTH** modular JSON Schemas and OpenAPI `components.schemas`.
- **Matrix & Security Checks:** `50/50` proposed acceptance IDs verified present in `contract-test-matrix.md`; secret/PII scan across all 17 Module 3A files returned `0` hits.

### 6. Git Status & Readiness
- Active branch: `hamzah` (`1c3e8d0`, up to date with `origin/hamzah`); 17 untracked files strictly in `docs/api/`, `shared/contracts/`, and `docs/reports/module-3a-report.md`; `0` modified tracked files; `0` commits/pushes/merges.
- **Ready for final independent Codex re-review and Hamzah's approval.**
