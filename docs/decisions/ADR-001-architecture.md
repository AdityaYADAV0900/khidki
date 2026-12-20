# ADR-001: Core System Architecture & Hackathon Technology Decisions

**Status:** Approved by Hamzah (Codex Review: PASS — Verification Conditions & Module 3 Requirements Retained)  
**Date:** 17 December 2026 (Approved 19 December 2026)  
**Decision Owner:** Hamzah (Project Owner & Lead Architect)  

---

## Context

Khidki (Angithi Alert) must be built, integrated, and demonstrated by four students by 20 December 2026 without Docker/WSL dependencies, while upholding strict safety boundaries (single 4-tier deterministic precedence, emergency precedence, no LLM-generated safety advice, evacuation-first emergency guidance, and synthetic test data only).

---

## Approved Architectural Decisions

### Decision 1: API Gateway HTTP API (v2) — **Approved**
- **Selected Option:** **(A) HTTP API v2**.
- **Rationale:** Lower latency, lower cost, strict CORS and stage throttling configuration, and native SAM support (`AWS::Serverless::HttpApi`) with a **30-second maximum integration timeout**.

### Decision 2: Asynchronous S3-Based Browser Voice Processing — **Approved**
- **Selected Option:** **(A) Conditional Pre-Signed S3 PUT + Async Voice Processing with Explicit Failure Handler**.
- **Rationale:** Browser `MediaRecorder` -> conditional S3 pre-signed PUT (`If-None-Match: *`, unique server key, `<= 5 MB`) -> `HeadObject` metadata check (`s3:GetObject`) -> Async `VoiceProcessorLambda` (`120s`, actual audio byte/duration validation + Transcribe `<= 90s`) + `OnFailure` destination invoking `VoiceFailureHandlerLambda` + bounded frontend polling (`<= 90s`) + stale `135s` deadline recovery. Avoids the 30-second HTTP API integration timeout and eliminates PSTN telephony complexity.

### Decision 3: Two Explicit DynamoDB `PAY_PER_REQUEST` Tables — **Approved**
- **Selected Option:** **(A) Two explicit DynamoDB `PAY_PER_REQUEST` tables (`khidki_households`, `khidki_checkins`)** with GSIs, conditional writes, and assessment-before-SNS persistence (`NOT_REQUIRED`, `DISPATCH_PENDING`, `DISPATCH_IN_PROGRESS`, `DISPATCH_ATTEMPTED`, `DISPATCH_FAILED`, `DISPATCH_UNKNOWN`).
- **Rationale:** Easier for a SQL/Flask team to query, inspect in AWS Console, enforce `ConditionExpression` locks, persist emergency assessments prior to SNS calls, and reconcile stale locks to `DISPATCH_UNKNOWN`.

### Decision 4: Strict Core MVP First (Polly & EventBridge Scheduler Deferred) — **Approved**
- **Selected Option:** **(A) Core MVP first; Amazon Polly and EventBridge Scheduler deferred** until Core MVP passes end-to-end QA.
- **Core MVP Scope:** Operator-only manual cold-wave trigger + Hindi text/voice-in + Bedrock extraction + Deterministic Risk Engine (`EMERGENCY_PATHWAY` > `HIGH_RISK` > `NEEDS_CLARIFICATION_CAUTION` > `LOW_REPORTED_RISK_UNVERIFIED`) + reviewed Hindi/English templates + persistent UI Emergency Help Card + Idempotent SNS dispatch + Amplify Dashboard.

### Decision 5: Primary AWS Region (`ap-south-1`) — **Approved (Provisional)**
- **Selected Option:** **(A) `ap-south-1` (Mumbai)** as the provisional primary AWS region, **subject to actual AWS account verification** of Bedrock model availability, Lambda runtime support, and IAM permissions.
- **Rationale:** Lowest latency for India users and supports Hindi (`hi-IN`) Transcribe and India SMS routing rules.

### Decision 6: Python Lambda Runtime (`python3.14` Preferred, `python3.13` Fallback) — **Approved (Subject to Compatibility Verification)**
- **Verified Local Environment:** Local interpreter is **`Python 3.14.10`**, local AWS SAM CLI is **`1.175.0`** (lists `python3.14` and `python3.13`), and official AWS Lambda docs list both as Amazon Linux 2023 managed runtimes *(regional availability in `ap-south-1` pending account verification)*.
- **Selected Option:** **`python3.14` preferred; `python3.13` fallback only if SAM build, dependency, or regional compatibility verification requires it.**
- **Packaging Rule:** Lambda runtime code uses **pure-Python standard-library `dataclasses` and explicit validators in `shared/`** (`pydantic 2.14.1` remains strictly in local `.venv` dev/test tooling). Ruff `target-version` checks do not replace running tests on the target Python interpreter.

### Decision 7: Demo Escalation Channel (SNS Confirmed Email) — **Approved**
- **Selected Option:** **SNS Topic with confirmed email subscriber(s) as the primary demo escalation channel** (synthetic/test recipients only; optional 1–2 OTP-verified SNS SMS Sandbox test numbers if needed, never production India DLT SMS).
- **Rationale:** Avoids TRAI DLT and SMS sandbox blockers during the hackathon window while keeping `DISPATCH_ATTEMPTED` honesty and persistent UI emergency guidance regardless of SNS state.

### Decision 8: Minimal Authentication & Authorization (Option B) — **Approved**
- **Selected Option:** **(B) Scoped short-lived household tokens + authenticated operator sessions** for the controlled synthetic MVP *(no auth services provisioned in Module 2A)*.
- **Rationale:** API Gateway Lambda Authorizer (`TTL = 0` or strict per-resource `<= 60s`) validates revocable operator sessions (`HttpOnly; Secure; SameSite=Strict` cookie or short-lived in-memory JWT; credentials stored server-side—never in React) and HMAC-SHA256 household check-in tokens scoped to `(household_id, checkin_id, exp)`.

---

## Implementation Requirements Carried Forward to Module 3

The following implementation requirements must be addressed during Module 3 (API contracts, SAM infrastructure, and implementation):

1. **Reconcile Lambda retry timing with processing deadlines:** Ensure `VoiceProcessorLambda` execution timeout, `MaximumRetryAttempts: 1` async retry window, and DynamoDB `processing_deadline_at` (`135s`) align so a legitimate retry is not prematurely invalidated by stale-deadline recovery.
2. **Reject expired and stale worker attempts:** Enforce `active_attempt_id` and `ConditionExpression` checks so expired or superseded worker invocations cannot overwrite newer attempts or terminal states.
3. **Handle S3 conditional PUT errors `409` and `412`:** Ensure frontend upload error handling and backend/S3 contracts explicitly handle both `412 Precondition Failed` and `409 Conflict` from conditional `If-None-Match: *` PUT operations without silent failures.
4. **Define recovery for stranded `DISPATCH_PENDING` records:** Define a concrete recovery path (e.g., operator dashboard warning + manual re-dispatch trigger or scheduled/read-path reconciliation) if assessment persistence succeeds with `DISPATCH_PENDING` and the function fails before claiming `DISPATCH_IN_PROGRESS`.
5. **Verify browser authentication compatibility across domains:** Validate cross-origin cookie/token behavior (`SameSite`, `HttpOnly`, CORS `AllowCredentials`, or `Authorization: Bearer` header handling) between the Amplify origin and the API Gateway HTTP API domain.
6. **Validate Mermaid rendering when a renderer is available:** Run an external Mermaid renderer (`mmdc` or equivalent) against `docs/architecture/system-diagram.md` once available in a non-restricted environment.

---

## Consequences

- **Positive:** Single unambiguous 4-tier safety precedence, overwrite-proof S3 conditional PUTs, explicit `VoiceFailureHandlerLambda` recovery, idempotent assessment-before-SNS state machine, pure-Python ZIP packaging aligned with `Python 3.14.10`, and clear operator/household auth boundaries.
- **Trade-off:** Voice check-ins require bounded frontend polling (`202` -> `GET /checkins/{id}`) and explicit `If-None-Match: *` header/error handling (`409`/`412`) in the browser upload client.
