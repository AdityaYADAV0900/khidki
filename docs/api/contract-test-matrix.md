# Khidki — Contract & Acceptance Test Matrix

**Status:** Proposed Only — **NOT EXECUTED** (Module 3A — No Runtime Tests Run)  
**Scope:** Preserves all 24 Module 2A acceptance tests and adds contract-specific verification cases.

---

## 1. Preserved Module 2A Acceptance Tests (24 Cases)

| ID | Category | Scenario | Expected Outcome |
|---|---|---|---|
| `SAF-01` | Safety | Symptom (`headache`) with missing `coal_burning_indoors` & `window_open` (`null`) | `EMERGENCY_PATHWAY`, `emergency_flag=true`, evacuation-first help, disclaimer |
| `SAF-02` | Safety | `coal_brazier` + `indoor_use=true` + `ventilation_reported="open"`, no symptoms | `HIGH_RISK` (open window never marks indoor coal safe) |
| `SAF-03` | Safety | No symptoms, `indoor_use=null` or ambiguous Hindi text | `NEEDS_CLARIFICATION_CAUTION` (never classified safe) |
| `SAF-04` | Safety | Bedrock error or invalid JSON | Fallback `NEEDS_CLARIFICATION_CAUTION` + static `emergency_help` |
| `SAF-05` | Safety | Safety template check | Matches reviewed template IDs only; `safety_message_text=null` if unapproved; zero CO-detector/extinguish claims |
| `SAF-06` | Safety | Confirmed indoor coal + `ventilation_reported="unknown"`, no symptoms | `HIGH_RISK` |
| `SAF-07` | Safety | `symptoms_reported=null` (unknown) with `combustion_source="none"` | `NEEDS_CLARIFICATION_CAUTION` (never `LOW_REPORTED_RISK_UNVERIFIED`) |
| `AUTH-01` | Auth | Household token calls `POST /triggers/cold-wave` or `GET /dashboard/wards` | `403 Forbidden` |
| `AUTH-02` | Auth | Household A accesses `upload-url`, `respond`, or `GET` for Household B's `checkin_id` | `403 Forbidden` |
| `AUTH-03` | Auth | Missing auth header or client passes unauthorized raw S3 key | `401 Unauthorized` / `400 Bad Request` |
| `AUTH-04` | Auth | Request from disallowed CORS origin | Rejected by API Gateway / S3 CORS |
| `AUTH-05` | Auth | Expired or mismatched-scope household token | `401 Unauthorized` (expired/invalid) or `403 Forbidden` (wrong scope) |
| `FAIL-01` | Failure | Malformed JSON or unsupported audio MIME / `> 5 MB` | `400` / `413` (`ErrorResponse`) |
| `FAIL-02` | Failure | Transcribe fails or exceeds 90s polling budget | `FAILED_TRANSCRIPTION` / `FAILED_TIMEOUT` + text fallback + static `emergency_help` |
| `ASYNC-01` | Async | `VoiceProcessorLambda` exhausts retries | `OnFailure` -> `VoiceFailureHandlerLambda` -> `FAILED_ASYNC_PROCESSING` |
| `ASYNC-02` | Async | Browser polling reaches 90s before completion | UI shows retry/text fallback; backend reconciles stale `TRANSCRIBING > 105s` to `FAILED_TIMEOUT` |
| `IDEM-01` | Idempotency | Duplicate `POST /respond` with identical `Idempotency-Key` / `upload_attempt_id` | Replays existing `200`/`202` state without re-running Bedrock/Transcribe/SNS |
| `IDEM-02` | Idempotency | Stale async worker finishes after newer attempt succeeded | Conditional DynamoDB write rejected safely |
| `NOTIF-01` | Notification | Emergency check-in retried at Lambda layer | Assessment saved before SNS; at most one `sns.publish` (`DISPATCH_ATTEMPTED`), never `"DELIVERED"` |
| `NOTIF-02` | Notification | `sns.publish` raises `ClientError` | `DISPATCH_FAILED`; `ASSESSED` `EMERGENCY_PATHWAY` preserved |
| `NOTIF-03` | Notification | Crash after `sns.publish` before persistence update | Lock expiry reconciles to `DISPATCH_UNKNOWN`; `ASSESSED` record intact |
| `VOICE-01` | Voice | Two `upload-url` calls for same `checkin_id` | Distinct server-generated `upload_attempt_id` keys; prior S3 object untouched |
| `VOICE-02` | Voice | Same pre-signed PUT URL reused | S3 returns `412 Precondition Failed` (`If-None-Match: *`); replayed `upload_attempt_id` rejected (`409`/`412`) |
| `VOICE-03` | Voice | Corrupt/invalid audio bytes uploaded with valid `audio/webm` MIME | `HeadObject` passes metadata check; worker rejects invalid audio -> `FAILED_INVALID_AUDIO` + text fallback |

---

## 2. Module 3A Contract-Specific Proposed Tests (16 Additional Cases)

| ID | Category | Scenario | Expected Outcome |
|---|---|---|---|
| `CON-01` | Payload | `POST /operator/login` with valid vs. short (`<8` char) password | Valid -> `200` (`OperatorSessionResponse`); short -> `400` (`ErrorResponse` with `details`) |
| `CON-02` | Auth | `POST /operator/logout` followed by `POST /triggers/cold-wave` using revoked token | `logout` -> `200` (`revoked: true`); subsequent trigger -> `401 Unauthorized` |
| `CON-03` | Payload | `POST /triggers/cold-wave` with non-synthetic `household_id` (not matching `^hh-synth-`) | `400 Bad Request` (`ErrorResponse`) |
| `CON-04` | Payload | `POST /upload-url` with `duration_seconds: 31` or `content_length: 5242881` | `400` (duration) / `413` (size > 5 MB) |
| `CON-05` | Schema | `ParsedExtraction` missing required `symptoms_reported` key or unexpected extra field (`risk_tier`) | Schema validation fails (`400` / AI fallback `extraction_status="failed"`) |
| `CON-06` | Schema | `ParsedExtraction` sets `indoor_use: null` vs `indoor_use: false` with `coal_brazier` | `null` -> `HIGH_RISK`/`NEEDS_CLARIFICATION_CAUTION` (never coerced to `false`); explicit `false` + `complete` + `symptoms_reported=false` -> `LOW_REPORTED_RISK_UNVERIFIED` |
| `CON-07` | Schema | `ParsedExtraction` includes invalid `combustion_source: "nuclear"` or `flags: ["invented"]` | Rejected by enum validation -> AI `malformed_response_fallback` -> `NEEDS_CLARIFICATION_CAUTION` |
| `CON-08` | State | `POST /respond` submitted on check-in already in `ASSESSED` with new `Idempotency-Key` | `409 Conflict` (`CHECKIN_ALREADY_ASSESSED`) |
| `CON-09` | State | `POST /respond` (voice) while check-in is `TRANSCRIBING` for a different `upload_attempt_id` | `409 Conflict` (`VOICE_PROCESSING_IN_PROGRESS`) |
| `CON-10` | S3 Conflict | Direct S3 conditional PUT returns `409 Conflict` or `412 Precondition Failed` | Frontend distinguishes S3 upload failure from Khidki API and requests fresh `upload-url` |
| `CON-11` | Voice | `POST /respond` (voice) before browser completes S3 PUT | `HeadObject` returns `404` -> API returns `412 Precondition Failed` (`AUDIO_NOT_UPLOADED`) |
| `CON-12` | Timeout | Sync text Bedrock call exceeds 20s internal budget (before API Gateway 30s limit) | `ApiLambda` returns `200` deterministic fallback `NEEDS_CLARIFICATION_CAUTION` + `emergency_help` (no 504) |
| `CON-13` | Advice Guard | `risk_engine` matches `TP-001` while `EMG-001` has `message_approval_status="PENDING_REVIEW"` | `safety_message_text` MUST be `null`; static `emergency_help` still populated |
| `CON-14` | Compatibility | Legacy `khidki_rules` returns `URGENT_FOLLOWUP` via `TP-003` (`coal+indoor+occupants`, `symptoms_reported=false`) | Compatibility validator classifies as `HIGH_RISK`, **not** `EMERGENCY_PATHWAY` |
| `CON-15` | Compatibility | Frontend receives `CheckInRecord` for `HIGH_RISK` (`open` window + `coal_brazier`) | Frontend renders backend `HIGH_RISK` verbatim (never recomputes `'SAFE'` or `'MODERATE'`) |
| `CON-16` | Security | Error triggered on `500` / `503` (e.g., DynamoDB/Bedrock outage) | `ErrorResponse` includes `request_id` & `retryable`; zero stack traces, tokens, or AWS keys |
| `CON-17` | Schema Invariant | `CheckInRecord` has `processing_state="ASSESSED"` with `assessment=null` | Rejected by JSON Schema & OpenAPI (`assessment` must be non-null `RiskAssessmentResult`) |
| `CON-18` | Schema Invariant | `RiskAssessmentResult` has `message_approval_status="PENDING_REVIEW"` (or `"BLOCKED"`) with non-null `safety_message_text` | Rejected by JSON Schema & OpenAPI (`safety_message_text` must be `null`) |
| `CON-19` | Schema Invariant | `RiskAssessmentResult` has `risk_classification="EMERGENCY_PATHWAY"` with `emergency_flag=false` (or vice versa) | Rejected by JSON Schema & OpenAPI (`EMERGENCY_PATHWAY` <-> `emergency_flag=true`) |
| `CON-20` | Schema Invariant | `CheckInRecord` has `EMERGENCY_PATHWAY` (or `HIGH_RISK`) assessment with `notification_state="NOT_REQUIRED"` | Rejected by JSON Schema & OpenAPI (`NOT_REQUIRED` prohibited for emergency/high-risk) |
| `CON-21` | Schema Invariant | `ASSESSED` `CheckInRecord` pairs emergency facts (`symptoms_reported=true`) with `LOW_REPORTED_RISK_UNVERIFIED` / lower tier, or indoor coal / failed extraction with `LOW_REPORTED_RISK_UNVERIFIED` | Rejected by JSON Schema & OpenAPI (`allOf` cross-field constraints) |
| `CON-22` | Schema Parity | Empty string `""` in `non_detector_disclaimer` | Rejected by both JSON Schema and OpenAPI (`minLength: 1`) |
| `CON-23` | Schema Parity | Empty string `""` in `safety_message_id` (or `APPROVED` with empty text/source references) | Rejected by both JSON Schema and OpenAPI (`minLength: 1` + pattern) |
| `CON-24` | Schema Parity | Empty string `""` in `emergency_help.evacuation_instruction` | Rejected by both JSON Schema and OpenAPI (`minLength: 1`) |
| `CON-25` | Async Worker | Expired `VoiceProcessorLambda` (`processing_deadline_at <= now`) attempts final persistence | Preflight aborts early; conditional DynamoDB write rejects stale worker (`ConditionalCheckFailedException`) |
| `CON-26` | Legacy Bridge | Legacy `khidki_rules` output is `NO_HAZARD_REPORTED` while `ParsedExtraction` contains `symptoms_reported=true` | Canonical precedence overrides legacy output -> `EMERGENCY_PATHWAY` (`emergency_flag=true`) |

---

## 3. Distinction: Documentation Validation vs. Proposed Tests
- **Executed in Module 3A:** JSON syntax & Draft 2020-12 meta-schema validation (`jsonschema`), YAML parsing (`PyYAML`), OpenAPI internal `$ref` checks, synthetic example validation against JSON schemas, negative cross-field/parity schema validation across both OpenAPI and modular JSON Schemas, and secret/PII scan.
- **Not Executed (Proposed for Modules 4–10):** All 50 implementation acceptance tests above (`SAF-*`, `AUTH-*`, `FAIL-*`, `ASYNC-*`, `IDEM-*`, `NOTIF-*`, `VOICE-*`, `CON-01`..`CON-26`).
