# Khidki — Team Integration Guide (Module 3A)

**Status:** Proposed (Module 3A — Do Not Modify Teammate Branches Without Approval)  
**Target Architecture Reference:** [system-architecture.md](../architecture/system-architecture.md), [ADR-001-architecture.md](../decisions/ADR-001-architecture.md)  

> **Preflight Reality Note (19 Dec 2026):** On live `origin`, `main`, `demo`, `hamzah`, and `shyam` exist; `origin/aditya`, `origin/aditya-2`, and `origin/aditya-phase9-ai` are no longer listed on remote `origin` (though cached in local remote-tracking refs from earlier fetches), and no backend branch from Aditya Pratap Singh exists yet.

---

## 1. Aditya Yadav — AI/ML & Deterministic Safety Engine (`ai/`, `risk_engine/`)

- **Reusable Components (Keep):**
  - `ai/khidki_ai/bedrock_backend.py` (Bedrock Converse JSON-only extractor, `temperature=0.0`, forbidden-key guard).
  - `ai/khidki_ai/schema.py` (`_validate_fallback` pure-Python validation matching `ParsedExtraction`).
  - `ai/khidki_ai/voice.py` (`_parse_transcript_payload`, `start_transcription`, `get_transcription_status`, `synthesize_prompt` — keep Polly deferred for MVP).
  - `ai/khidki_rules/blocker.py`, `guard.py`, `rag.py`, `star.py`, `lexicon_backend.py`, and existing `ai/tests/*`.
- **Required Changes:**
  1. **Restore canonical schema path:** Ensure `shared/contracts/parsed_response.schema.json` is used cleanly (do not depend on `origin/aditya-2`).
  2. **Align deterministic safety classifications:** Evaluate canonical emergency evidence (`symptoms_reported == true`) and approved deterministic risk precedence directly against `ParsedExtraction` **before** mapping any legacy `khidki_rules` labels (`URGENT_FOLLOWUP`, `RISK_REPORTED`, `UNKNOWN`, `UNREACHABLE`, `NO_HAZARD_REPORTED`) into the 4 canonical classifications (`EMERGENCY_PATHWAY`, `HIGH_RISK`, `NEEDS_CLARIFICATION_CAUTION`, `LOW_REPORTED_RISK_UNVERIFIED`). A legacy `NO_HAZARD_REPORTED` or `UNKNOWN` must never suppress available emergency or confirmed indoor-coal evidence, and `TP-003` without symptoms maps to `HIGH_RISK`.
  3. **Keep unapproved advice blocked:** Populate official public-health citations and obtain review approval for `ADV-001`, `ADV-002`, `EMG-001` before setting `message_approval_status = "APPROVED"`. Until approved, `safety_message_text` stays `null`.
  4. **Adapt voice interfaces:** Use deterministic Transcribe job IDs (`khidki-{checkin_id}-{upload_attempt_id}`), bounded `<= 90s` polling, and actual audio byte/duration validation.
  5. **Lambda ZIP packaging hygiene:** Remove `jsonschema`/`rpds-py` (compiled Rust) and `torch`/`numpy`/`pandas` from Lambda runtime ZIPs; rely on `_validate_fallback` pure-Python validation for `python3.14` compatibility.
  6. **Synthetic test data hygiene:** Replace the realistic 10-digit `+91...` phone number at `ai/tests/test_inference_adapter.py:70` with an obvious fictional placeholder (e.g., `+91 90000 10001`).
- **Acceptance Criteria & Blockers:** `pytest` passes offline on `risk_engine` & `ai`; `blocker.py` blocks unapproved advice. *Blocker:* `aditya-phase9-ai` needs re-confirmation/push from Aditya Yadav since it is absent from live `origin`.

---

## 2. Aditya Pratap Singh — Backend APIs & DynamoDB (`backend/`)

- **Pre-Check:** Verify if any local/unpushed backend work exists with Aditya Pratap Singh before writing code so nothing is duplicated.
- **Required Changes (From Scratch Against `docs/api/` & `shared/contracts/`):**
  1. Implement all 7 OpenAPI endpoints (`/operator/login`, `/operator/logout`, `/triggers/cold-wave`, `/checkins/{id}/upload-url`, `/checkins/{id}/respond`, `/checkins/{id}`, `/dashboard/wards`).
  2. Implement server-side Option B authorization (scoped household HMAC tokens + revocable operator sessions, `401`/`403` enforcement, zero tokens in logs/URLs) and serialize **`HouseholdCheckInView`** (excluding `audio_s3_key`, `transcribe_job_name`, `sns_lock_expires_at`, `sns_message_id`, `active_attempt_id`, `upload_state`, `processing_deadline_at`, and raw `failure_reason`) for household callers.
  3. Implement DynamoDB repositories (`khidki_households`, `khidki_checkins`) with `ConditionExpression` state locks and `Idempotency-Key` support.
  4. Implement conditional S3 pre-signed PUT generation (`If-None-Match: *`, unique `upload_attempt_id` key, `<= 5 MB`, `<= 30s`) and `HeadObject` metadata check.
  5. Integrate `ai/` extraction + `risk_engine/` deterministic evaluation with 20s sync Bedrock timeout fallback (`NEEDS_CLARIFICATION_CAUTION`).
  6. Persist `ASSESSED` + `DISPATCH_PENDING` before SNS `publish`, implement `DISPATCH_IN_PROGRESS` lock & stale `DISPATCH_UNKNOWN` / `FAILED_TIMEOUT` recovery, plus `VoiceFailureHandlerLambda` (`OnFailure`).
- **Dependencies & Acceptance Criteria:** Standard-library Python validation (`python3.14`), `boto3` (Lambda-provided). Must pass all 24 Module 2A + contract acceptance tests locally with mocked AWS boundaries and in AWS dev integration.

---

## 3. Shyam — Frontend & Ward Dashboard (`frontend/`)

- **Reusable Components (Keep):** React 19 + Vite 8 UI layouts, charts, `LandingPage`, `Dashboard`, `AshaDashboard`, `FamilyDashboard`, `VoiceCheckins`, `RiskAssessment`, `ProtectedRoute`.
- **Required Changes:**
  1. **Relocate into `frontend/`:** Move root `package.json`, `index.html`, `vite.config.js`, `src/`, `public/` into `frontend/` during the integration phase (never pollute repo root).
  2. **Remove browser safety engines & demo secrets:** Delete/disable `src/utils/riskEngine.js`, `src/utils/familySafetyEngine.js` (which compute `'SAFE'`/`'LOW'` and mention extinguishing angithi), and remove hardcoded `Admin@123`/`Asha@123` from `AuthContext.jsx`.
  3. **Adopt canonical API client:** Replace `localStorage` stubs and `localhost:8000/api` placeholders with `VITE_API_BASE_URL` calling the 7 `/api/v1` endpoints using in-memory `Authorization: Bearer` tokens (reading launch `#token=` from URL fragment and clearing it immediately).
  4. **Implement real browser voice flow:** Add `MediaRecorder` (`<= 30s`, `<= 5 MB`) -> `POST /upload-url` -> direct `PUT` to S3 sending `Content-Type` + `If-None-Match: *` (handling `409`/`412`) -> `POST /respond` -> bounded `3s` polling up to `90s`.
  5. **Keep static Emergency Help Card always visible** regardless of API, Bedrock, Transcribe, or SNS state, and display `non_detector_disclaimer` + `DISPATCH_ATTEMPTED` honesty.

---

## 4. Hamzah — Architecture, AWS Infra, CI/CD & Final QA (`infrastructure/`, `shared/`, `docs/`)

- Review and approve `docs/api/` and `shared/contracts/` (Module 3A -> Module 3B Codex review).
- Author SAM `infrastructure/template.yaml` and least-privilege IAM roles in Module 4 against frozen interfaces (with `python3.14` / `ap-south-1` live verification).
- Coordinate PR integration into `demo`, run final QA, and lead hackathon presentation.
