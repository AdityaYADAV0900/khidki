# Khidki (Angithi Alert) — Canonical API Contracts & Security Boundaries

**Status:** Proposed (Module 3A — Awaiting Hamzah Approval & Codex Review)  
**API Version:** `/api/v1` (OpenAPI 3.1.0 in [openapi.yaml](openapi.yaml))  
**Content-Type:** `application/json; charset=utf-8` (except direct browser-to-S3 audio PUT)  
**Timestamps & IDs:** Server-generated ULID/UUID-prefixed IDs (`chk-...`, `att-...`, `hh-synth-...`) and **UTC ISO 8601 timestamps** (`YYYY-MM-DDTHH:MM:SSZ`).

---

## 1. Authentication & Authorization Contract (ADR-001 Option B)

- **No Cognito Provisioning / No Hardcoded Frontend Secrets:** Operator credentials and HMAC signing secrets live strictly server-side (AWS Secrets Manager / SSM Parameter Store). React code never embeds passwords or signing keys.
- **Cross-Domain Browser Auth (Amplify vs. API Gateway):**
  - *Trade-off:* `*.amplifyapp.com` and `*.execute-api.ap-south-1.amazonaws.com` are cross-site origins. `SameSite=Strict` cookies are blocked cross-site; `SameSite=None; Secure` cookies require `Access-Control-Allow-Credentials: true` and careful CSRF defense.
  - *Selected Contract:* Use **in-memory short-lived `Authorization: Bearer <token>` headers** for both Operator sessions (`2–4h` TTL) and scoped Household check-in tokens (`15–60m` TTL) across domains. *(Never persist tokens in `localStorage`, query strings `?token=`, logs, or error bodies.)*
- **Controlled Synthetic Household Token Delivery:** `POST /api/v1/triggers/cold-wave` returns each `checkin_id` with a short-lived `household_token` scoped strictly to `(household_id, checkin_id, exp)` so the operator dashboard can open synthetic household check-in flows via URL fragment (`#token=...`), which the SPA reads into memory and clears from the address bar immediately.
- **Revocation & Authorizer Cache:** Tokens carry `jti` / `token_version` checked against server revocation state (`POST /api/v1/operator/logout` invalidates active `session_id`). API Gateway authorizer caching uses `TTL = 0` (or `<= 60s` strictly keyed on token + method + resource ARN—never shared across `checkin_id` paths).
- **CORS & Throttling:** API Gateway restricts `AllowOrigins` to the Amplify HTTPS origin (`http://localhost:5173` in `dev` only) and enforces stage throttling (`10` req/s rate, `20` burst) to protect Bedrock/Transcribe spend.

---

## 2. Canonical Endpoints Summary (7 MVP Endpoints)

### 1) `POST /api/v1/operator/login`
- **Caller & Auth:** Public (strictly throttled). Validates `username` + `password` server-side.
- **200 OK:** `OperatorSessionResponse` (`session_id`, `operator_id`, `role: "OPERATOR"`, `access_token`, `token_type: "Bearer"`, `expires_at`).
- **Errors:** `400`, `401` (`INVALID_CREDENTIALS`), `429`, `500`.

### 2) `POST /api/v1/operator/logout`
- **Caller & Auth:** `OPERATOR` Bearer token. Revokes `session_id` server-side.
- **200 OK:** `{"revoked": true, "session_id": "...", "revoked_at": "...Z"}`.
- **Errors:** `401`, `403`, `429`, `500`.

### 3) `POST /api/v1/triggers/cold-wave`
- **Caller & Auth:** `OPERATOR` only (`403` for household tokens). Supports `Idempotency-Key` header.
- **Request:** `{"ward_id": "ward-07", "simulated_temp_c": 4.2, "household_ids": ["hh-synth-ward07-001"]}` (`household_ids` optional; defaults to opted-in synthetic households in `ward_id`).
- **201 Created (200 on idempotent replay):** `ColdWaveTriggerResponse` containing `trigger_id` and `created_checkins[]` (`checkin_id`, `household_id`, `processing_state: "PENDING_RESPONSE"`, `household_token`, `token_expires_at`).
- **Errors:** `400`, `401`, `403`, `404` (unknown ward/households), `409` (idempotency key reused with different body), `429`, `500`.

### 4) `POST /api/v1/checkins/{checkin_id}/upload-url`
- **Caller & Auth:** Scoped Household token matching `checkin_id`'s `household_id` (or `OPERATOR`).
- **Request:** `{"content_type": "audio/webm", "content_length": 124500, "duration_seconds": 14.5}`.
  - Constraints: `content_type` in `[audio/webm, audio/ogg, audio/wav, audio/mp4]`; `1 <= content_length <= 5242880` (5 MB); `0 < duration_seconds <= 30`.
- **200 OK:** `UploadUrlResponse` with server-generated `upload_attempt_id` (`att-...`), 300s pre-signed PUT URL for `raw-audio/{household_id}/{checkin_id}/{upload_attempt_id}.<ext>`, and `required_headers: {"Content-Type": ..., "If-None-Match": "*"}`.
- **Errors:** `400`, `401`, `403`, `404`, `409` (already `ASSESSED` or `TRANSCRIBING`), `413` (`> 5 MB`), `429`, `500`.

### 5) `POST /api/v1/checkins/{checkin_id}/respond`
- **Caller & Auth:** Scoped Household token (or `OPERATOR`). Supports `Idempotency-Key` header.
- **Text Mode (`200 OK` Sync):** `{"input_mode": "text", "text": "..."}` (`1..2000` chars). Runs Bedrock extraction (with 20s timeout guard inside API Gateway's 30s limit) -> deterministic `risk_engine` -> assessment persistence -> idempotent SNS (`DISPATCH_PENDING` -> `DISPATCH_ATTEMPTED`/`DISPATCH_FAILED`) -> returns `HouseholdCheckInView` (for household tokens) or `CheckInRecord` (for operators). If Bedrock fails or nears timeout, falls back deterministically to `NEEDS_CLARIFICATION_CAUTION` + `emergency_help`.
- **Voice Mode (`202 Accepted` Async):** `{"input_mode": "voice", "upload_attempt_id": "att-..."}` (never accepts raw `audio_s3_key` from client). Server checks S3 `HeadObject` metadata (`s3:GetObject`), transitions `TRANSCRIBING` (`processing_deadline_at = now + 105s`, aligned with `MaximumRetryAttempts: 0` and `90s` worker timeout), invokes `VoiceProcessorLambda`, returns `RespondAsyncAcceptedResponse` (`poll_after_seconds: 3`, `max_poll_seconds: 90`).
- **S3 vs. Khidki API Error Distinction:** Direct browser-to-S3 PUT errors (`409 Conflict` / `412 Precondition Failed` on `If-None-Match: *`) occur between browser and S3; Khidki API returns `409` (duplicate/invalid state), `412` (missing/unmatched S3 object or upload precondition), `413` (oversized), `503` (downstream unavailable with static `emergency_help` still shown in UI).

### 6) `GET /api/v1/checkins/{checkin_id}`
- **Caller & Auth:** Scoped Household token matching record or `OPERATOR`.
- **200 OK:** Role-projected response (`HouseholdCheckInView` for household callers; full `CheckInRecord` for operators). Reconciles stale `TRANSCRIBING` past `105s` -> `FAILED_TIMEOUT`, and stale `DISPATCH_IN_PROGRESS` past `30s` -> `DISPATCH_UNKNOWN`.
- **Errors:** `401`, `403`, `404`, `429`, `500`.

#### Household API Response Boundary (`HouseholdCheckInView` Allowlist)
When the caller is authenticated with a `HOUSEHOLD` token, `POST /respond` (`200`) and `GET /checkins/{checkin_id}` serialize **only** `HouseholdCheckInView`:
- **Allowed fields:** `checkin_id`, `household_id`, `ward_id`, `processing_state`, `input_mode`, `assessment` (classification, flags, rule IDs/version, approved message text or `null`, source refs, `emergency_help`, disclaimer), `notification_state`, `user_retry_guidance`, `emergency_help`, `non_detector_disclaimer`, `created_at`, `updated_at`.
- **Excluded internal fields:** `audio_s3_key`, `transcribe_job_name`, `sns_lock_expires_at`, `sns_message_id`, `active_attempt_id`, `upload_state`, `processing_deadline_at`, `extracted_facts` internal transcript details, and unsanitized `failure_reason`.

### 7) `GET /api/v1/dashboard/wards`
- **Caller & Auth:** `OPERATOR` only (`403` for household tokens).
- **Query Params:** `ward_id` (optional), `limit` (`1..100`, default `25`), `cursor` (optional).
- **200 OK:** `WardDashboardResponse` with counts by all 4 `RiskClassification` values + `PENDING_OR_FAILED`, counts by all 6 `NotificationState` values, `active_emergencies`, `recent_checkins`, and `non_detector_disclaimer`.

---

## 3. Canonical Safety Classifications & Legacy Compatibility Bridge

### Four Canonical Classifications (Strict Precedence)
1. **`EMERGENCY_PATHWAY`:** Any emergency/CO symptom evidence (`symptoms_reported == true`). Overrides missing/unknown environmental fields.
2. **`HIGH_RISK`:** Confirmed indoor coal/solid-fuel burning (`combustion_source in {coal_brazier, wood_fire, charcoal, other_combustion}` AND `indoor_use == true`), **even if `ventilation_reported == "open"`** or unrelated fields are missing.
3. **`NEEDS_CLARIFICATION_CAUTION`:** Missing, `unknown`, `null`, contradictory, or failed extraction without stronger risk evidence (including `symptoms_reported == null` when `combustion_source == "none"`).
4. **`LOW_REPORTED_RISK_UNVERIFIED`:** Permitted **only** when `extraction_status == "complete"`, `symptoms_reported == false`, AND indoor solid-fuel combustion is explicitly false (`combustion_source in {none, electric_heater}` or `indoor_use == false`) with zero contradiction/unintelligible/no_response flags. Always includes `non_detector_disclaimer`.

### Compatibility Bridge for `origin/aditya-phase9-ai` (`khidki_rules`)
**Canonical Evaluation Order Rule:** Canonical emergency evidence (`symptoms_reported == true`) and approved deterministic risk precedence MUST be evaluated directly against `ParsedExtraction` **before** any legacy `khidki_rules` classification mapping. A legacy `NO_HAZARD_REPORTED`, `UNKNOWN`, or mismatched label must **never** suppress available emergency or confirmed indoor-combustion evidence.

| Legacy `khidki_rules` Output | Canonical Classification | Required Independent Validation Check |
|---|---|---|
| `URGENT_FOLLOWUP` | `EMERGENCY_PATHWAY` or `HIGH_RISK` | `EMERGENCY_PATHWAY` **only** if `symptoms_reported == true` (or acute emergency rule); `TP-003` (`coal + indoor + occupants_at_risk`, `symptoms_reported != true`) maps to `HIGH_RISK` unless symptoms exist. |
| `RISK_REPORTED` | `HIGH_RISK` | Confirm `combustion_source in COMB and indoor_use == true` (regardless of `ventilation_reported`). |
| `UNKNOWN` / `UNREACHABLE` | `NEEDS_CLARIFICATION_CAUTION` | Confirm neither `EMERGENCY_PATHWAY` nor `HIGH_RISK` evidence is present; if `symptoms_reported == true`, promote to `EMERGENCY_PATHWAY`; if `combustion_source in COMB and indoor_use == true`, promote to `HIGH_RISK`. |
| `NO_HAZARD_REPORTED` | `LOW_REPORTED_RISK_UNVERIFIED` | Never trusted alone: confirm `extraction_status == "complete"`, `symptoms_reported is False`, zero uncertain/contradiction flags, and explicit non-indoor-combustion evidence; otherwise override with `EMERGENCY_PATHWAY` / `HIGH_RISK` / `NEEDS_CLARIFICATION_CAUTION`. |

*Complex Deterministic Validator Invariants (Beyond JSON Schema):* The runtime validator in `risk_engine` must additionally verify that confirmed indoor coal without symptoms (`combustion_source in COMB and indoor_use == true and symptoms_reported != true`) always yields `HIGH_RISK`, that `matched_rule_ids` and `source_references` match the reviewed rule registry for `safety_message_id`, and that `safety_message_text` is populated verbatim from an `APPROVED` registry template (`null` when `PENDING_REVIEW` or `BLOCKED`). Unapproved advice remains blocked; no medical rules or advice are invented here.

---

## 4. Error Envelope Contract

All non-2xx responses return `ErrorResponse` (zero stack traces, AWS credentials, tokens, or real PII):
```json
{
  "error_code": "UPLOAD_PRECONDITION_FAILED",
  "message": "Human-readable guidance without internal secrets.",
  "request_id": "req-01jh000000000099",
  "retryable": true,
  "timestamp": "2026-12-19T18:31:00Z",
  "details": [{"field": "If-None-Match", "issue": "..."}]
}
```
Supported HTTP statuses: `200`, `202`, `400`, `401`, `403`, `404`, `409`, `412`, `413`, `429`, `500`, `503`.
