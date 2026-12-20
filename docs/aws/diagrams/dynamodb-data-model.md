# Diagram 5 — DynamoDB Data Model & Access Patterns

> **Status:** Planned Architecture (Not Yet Deployed). Uses two explicit `PAY_PER_REQUEST` tables with GSIs and conditional state updates.

```mermaid
erDiagram
    KHIDKI_HOUSEHOLDS {
        string household_id PK "hh-synth-ward07-001"
        string ward_id "GSI: ward_id-index PK"
        string display_label "Synthetic label"
        string preferred_language "hi-IN | en-IN"
        string synthetic_contact_label "test-email-subscriber-01"
        string opt_in_status "OPTED_IN | OPTED_OUT"
        boolean is_synthetic "const true"
        string created_at "UTC ISO-8601"
        string updated_at "UTC ISO-8601"
    }

    KHIDKI_CHECKINS {
        string checkin_id PK "chk-..."
        string household_id "Owner check"
        string ward_id "GSI: ward_id-created_at-index PK"
        string created_at "GSI SK (UTC ISO-8601)"
        string processing_state "PENDING_RESPONSE | UPLOAD_READY | TRANSCRIBING | ASSESSED | FAILED_*"
        string active_attempt_id "att-..."
        string upload_state "NONE | URL_ISSUED | SUBMITTED | VALIDATED | REJECTED"
        string audio_s3_key "raw-audio/{hh}/{chk}/{att}.ext"
        string transcribe_job_name "khidki-{chk}-{att}"
        string processing_deadline_at "now + 105s"
        map extracted_facts "ParsedExtraction v1.0"
        map assessment "RiskAssessmentResult"
        string notification_state "NOT_REQUIRED | DISPATCH_PENDING | IN_PROGRESS | ATTEMPTED | FAILED | UNKNOWN"
        string sns_lock_expires_at "now + 30s"
        string sns_message_id "SNS MessageId"
        number ttl_epoch "Optional cleanup epoch"
    }

    KHIDKI_HOUSEHOLDS ||--o{ KHIDKI_CHECKINS : "ward_id-index -> Batch Check-Ins"
```

## Primary Access Patterns & Conditional Locks
1. **Trigger ward batch (`POST /triggers/cold-wave`):** `Query` `khidki_households` via `ward_id-index` -> `PutItem` into `khidki_checkins` with `attribute_not_exists(checkin_id)`.
2. **Issue upload URL / Submit response / Poll (`POST /upload-url`, `POST /respond`, `GET /checkins/{id}`):** `GetItem` on `khidki_checkins` by `checkin_id` -> `UpdateItem` with `ConditionExpression` verifying `processing_state`, `active_attempt_id`, and unexpired `processing_deadline_at`.
3. **Ward dashboard (`GET /dashboard/wards`):** `Query` `khidki_checkins` via `ward_id-created_at-index` (`ScanIndexForward=False`, newest first).
4. **Notification lock:** Conditional `UpdateItem` (`DISPATCH_PENDING -> DISPATCH_IN_PROGRESS`) with `sns_lock_expires_at` only after `ASSESSED` is persisted.
