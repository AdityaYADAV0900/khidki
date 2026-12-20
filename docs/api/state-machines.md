# Khidki — State Machines, Idempotency & Notification Contracts

**Status:** Proposed (Module 3A — Revised for Codex Review Findings)

---

## 1. Check-In Lifecycle State Machine (`processing_state`)

### Allowed States
- **Non-terminal:** `PENDING_RESPONSE`, `UPLOAD_READY`, `TRANSCRIBING`
- **Terminal (for assessment):** `ASSESSED` *(immutable once reached; emergency cannot be downgraded)*
- **Retryable Failure States:** `FAILED_INVALID_AUDIO`, `FAILED_TRANSCRIPTION`, `FAILED_ASYNC_PROCESSING`, `FAILED_TIMEOUT`, `FAILED_EXTRACTION` *(user may submit text or request a fresh `upload-url` attempt)*

### Valid Transitions & DynamoDB `ConditionExpression`
*(Actual DynamoDB expressions enumerate every permitted failure state explicitly—no wildcard placeholders.)*

| Transition | Trigger | Required DynamoDB Condition |
|---|---|---|
| *(create)* -> `PENDING_RESPONSE` | `POST /triggers/cold-wave` | `attribute_not_exists(checkin_id)` |
| `PENDING_RESPONSE` / `UPLOAD_READY` / `FAILED_*` -> `UPLOAD_READY` | `POST /upload-url` | `attribute_exists(checkin_id) AND processing_state IN (:pending, :upload_ready, :failed_invalid_audio, :failed_transcription, :failed_async_processing, :failed_timeout, :failed_extraction)` |
| `PENDING_RESPONSE` / `UPLOAD_READY` / `FAILED_*` -> `ASSESSED` | Sync text `POST /respond` | `attribute_exists(checkin_id) AND processing_state IN (:pending, :upload_ready, :failed_invalid_audio, :failed_transcription, :failed_async_processing, :failed_timeout, :failed_extraction)` |
| `UPLOAD_READY` / `FAILED_*` -> `TRANSCRIBING` | Voice `POST /respond` | `attribute_exists(checkin_id) AND processing_state IN (:upload_ready, :failed_invalid_audio, :failed_transcription, :failed_async_processing, :failed_timeout, :failed_extraction) AND active_attempt_id = :aid AND upload_state = :url_issued` |
| `TRANSCRIBING` -> `ASSESSED` | `VoiceProcessorLambda` | `processing_state = :transcribing AND active_attempt_id = :aid AND processing_deadline_at > :now` |
| `TRANSCRIBING` -> `FAILED_INVALID_AUDIO` / `FAILED_TRANSCRIPTION` / `FAILED_EXTRACTION` | `VoiceProcessorLambda` | `processing_state = :transcribing AND active_attempt_id = :aid AND processing_deadline_at > :now` |
| `TRANSCRIBING` -> `FAILED_ASYNC_PROCESSING` | `VoiceFailureHandlerLambda` (`OnFailure`) | `processing_state = :transcribing AND active_attempt_id = :aid` |
| `TRANSCRIBING` -> `FAILED_TIMEOUT` | `GET /checkins/{id}` or new `POST /respond` past `processing_deadline_at` | `processing_state = :transcribing AND processing_deadline_at <= :now` |

### Stale & Expired Worker Behavior
1. **Preflight Guard (Before Expensive Processing):** At `VoiceProcessorLambda` startup, before calling S3 download, Amazon Transcribe, or Bedrock, the worker reads `khidki_checkins` and aborts immediately if `active_attempt_id != event.upload_attempt_id`, `processing_state != "TRANSCRIBING"`, or `now >= processing_deadline_at`.
2. **Persistence Guard (Before Final Write):** Every terminal/failure write from `VoiceProcessorLambda` requires `processing_state = :transcribing AND active_attempt_id = :aid AND processing_deadline_at > :now`. If the deadline expired mid-flight, DynamoDB rejects the stale write cleanly (`ConditionalCheckFailedException`) and the worker aborts without triggering SNS.

### Invalid Transitions (Rejected with `409 Conflict` or Ignored on Stale Workers)
- `ASSESSED -> *`: Rejected (`409 CHECKIN_ALREADY_ASSESSED`).
- `TRANSCRIBING -> TRANSCRIBING` (for a *different* `upload_attempt_id` while `now < processing_deadline_at`): Rejected (`409 VOICE_PROCESSING_IN_PROGRESS`).

---

## 2. Voice Upload Attempt Lifecycle (`upload_state`) & Retry Policy

- **States:** `NONE` -> `URL_ISSUED` -> `SUBMITTED` -> `VALIDATED` (or `REJECTED`)
- **Pre-signed S3 PUT (`If-None-Match: *`):** Browser uploads directly to `raw-audio/{household_id}/{checkin_id}/{upload_attempt_id}.<ext>`. A duplicate PUT against the same key fails at S3 with `412 Precondition Failed` (or `409 Conflict`).
- **`SUBMITTED` Claim:** `POST /respond` conditionally updates `upload_state: URL_ISSUED -> SUBMITTED`; identical `Idempotency-Key` returns `202 Accepted` idempotently.
- **Reconciled MVP Retry & Deadline Policy:**
  - `VoiceProcessorLambda` async retry policy: **`MaximumRetryAttempts: 0`** (no automatic background Lambda retries that could collide with the deadline; user/client retries cleanly via a new upload attempt or text fallback).
  - `VoiceProcessorLambda` execution timeout: **`90s`**; internal Transcribe polling budget: **`<= 80s`**.
  - Server `processing_deadline_at`: **`now + 105s`** (`90s` worker budget + `15s` async invocation/clock-skew buffer).
  - Frontend polling budget: **`<= 90s`** (`3s` intervals); `OnFailure` destination immediately invokes `VoiceFailureHandlerLambda` on any unhandled worker error or timeout.
  - Deterministic Transcribe job name: `khidki-{checkin_id}-{upload_attempt_id}`.
  - Actual audio bytes/duration are validated inside `VoiceProcessorLambda` (`HeadObject` checks metadata only).

---

## 3. Notification Dispatch Lifecycle (`notification_state`)

### Approved Enumeration
- `NOT_REQUIRED` *(permitted ONLY for `NEEDS_CLARIFICATION_CAUTION` and `LOW_REPORTED_RISK_UNVERIFIED`)*
- `DISPATCH_PENDING` *(persisted atomically alongside `ASSESSED` when `EMERGENCY_PATHWAY` or `HIGH_RISK`)*
- `DISPATCH_IN_PROGRESS` *(short-lived 30s lock during `sns.publish`)*
- `DISPATCH_ATTEMPTED` *(terminal best-effort state; stores `sns_message_id`)*
- `DISPATCH_FAILED` *(SNS returned error; retryable by operator)*
- `DISPATCH_UNKNOWN` *(lock expired—Lambda crashed after or around `sns.publish` before persistence)*

### Mandatory Ordering & Recovery Rules
1. **Persist Assessment First:** DynamoDB `ASSESSED` record + `DISPATCH_PENDING` MUST succeed before calling `sns.publish`.
2. **Claim Lock:** Conditionally update `DISPATCH_PENDING -> DISPATCH_IN_PROGRESS` (or `DISPATCH_FAILED -> DISPATCH_IN_PROGRESS` on explicit operator retry) with `sns_lock_expires_at = now + 30s`.
3. **Expired Notification Lock (`DISPATCH_IN_PROGRESS` -> `DISPATCH_UNKNOWN`):** On `GET /checkins/{id}` or dashboard reconciliation, if `notification_state == "DISPATCH_IN_PROGRESS"` and `now > sns_lock_expires_at`, transition conditionally to `DISPATCH_UNKNOWN` (never `NOT_REQUIRED`, never auto-retried blindly to avoid duplicate emergency blasts).
4. **Stranded `DISPATCH_PENDING` Recovery:** If assessment succeeded with `DISPATCH_PENDING` and the Lambda died before claiming `DISPATCH_IN_PROGRESS`, `GET /dashboard/wards` surfaces it under `notification_counts.DISPATCH_PENDING` for immediate operator visibility and safe recovery dispatch.
5. **Notification Honesty:** `DISPATCH_ATTEMPTED` does **not** prove delivery or exactly-once receipt. Static `emergency_help` remains visible regardless of `notification_state`.

---

## 4. Idempotency Scopes

| Endpoint | Key | Scope | Replay Behavior |
|---|---|---|---|
| `POST /triggers/cold-wave` | `Idempotency-Key` | `(operator_id, ward_id, key)` | Same payload -> `200` with existing `created_checkins`; different payload -> `409` |
| `POST /checkins/{id}/respond` (text) | `Idempotency-Key` | `(checkin_id, key)` | Already `ASSESSED` with same key -> `200` cached assessment; different key after `ASSESSED` -> `409` |
| `POST /checkins/{id}/respond` (voice) | `Idempotency-Key` / `upload_attempt_id` | `(checkin_id, upload_attempt_id)` | Same attempt while `TRANSCRIBING` -> `202`; once terminal -> `200` role-projected response |
