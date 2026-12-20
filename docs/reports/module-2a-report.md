# Module 2A Report — System Architecture, Technical Design & Learning Guide

**Project:** Khidki (Angithi Alert)  
**Date:** 17 December 2026 (Final Targeted Corrections: 19 December 2026)  
**Branch:** `hamzah` (`92c2d5b` locally — **2 commits behind `origin/hamzah`** `49e2b14`; not pulled/merged)  
**Status:** Revised — Awaiting Final Independent Codex Review & Hamzah Approval  

---

## Part 1 — Mandatory Learning Section (Start Here)

### 1. Plain-English Explanation of Khidki
During cold waves, families often burn coal (*angithi*) indoors to stay warm, which can silently produce deadly carbon monoxide (CO). **Khidki** does **not** measure CO gas—it is **not** a physical detector and never tells anyone their home is "safe." Instead, Khidki sends a proactive winter check-in in Hindi. The family replies by typing Hindi text or recording a short voice message in their browser. AWS transcribes any voice clip into text, an AI model pulls out structured facts (separating *symptoms* like headache/dizziness from *environmental indicators* like indoor coal burning or an open window), and then **strict Python safety rules** (not the AI) assign one of four exact tiers (`EMERGENCY_PATHWAY`, `HIGH_RISK`, `NEEDS_CLARIFICATION_CAUTION`, or `LOW_REPORTED_RISK_UNVERIFIED`) and pick an approved safety message. Emergency symptoms always take priority even if other answers are missing, and a static emergency help card is always visible even if AI or transcription fails.

---

### 2. Glossary of Essential AWS Services

| Service | Simple Analogy / Plain-English Meaning |
|---|---|
| **AWS Amplify** | Managed web hosting for our React frontend over `https://` (required by browsers for microphone recording) and serves static emergency guidance even when backend APIs fail. |
| **API Gateway (HTTP API v2)** | The front-door router accepting HTTPS requests (`POST`, `GET`), enforcing CORS and throttling, with up to a **30-second maximum integration timeout**. |
| **AWS Lambda** | Stateless Python functions (`ApiLambda`, `VoiceProcessorLambda`, `VoiceFailureHandlerLambda`) that run only when triggered—no Flask server running 24/7. |
| **Amazon DynamoDB** | A serverless NoSQL key-value/document database supporting conditional writes (`ConditionExpression`) to prevent race conditions and stale overwrites. |
| **Amazon S3** | Private cloud object storage accepting conditional (`If-None-Match: *`) browser audio uploads via short-lived pre-signed PUT URLs with 7-day automatic expiry. |
| **Amazon Transcribe** | Speech-to-text service converting Hindi (`hi-IN`) voice recordings in S3 into text asynchronously. |
| **Amazon Bedrock** | Managed LLM API used *strictly* to turn messy Hindi text into structured JSON facts—never to decide safety. *(Account access pending verification.)* |
| **Amazon Polly** *(Optional)* | Text-to-speech service reading *only* pre-verified Hindi safety messages aloud. |
| **Amazon SNS** | Pub/Sub notification broadcaster that attempts escalation alerts to synthetic test subscribers and tracks `NOT_REQUIRED` -> `DISPATCH_PENDING` -> `DISPATCH_IN_PROGRESS` -> `DISPATCH_ATTEMPTED` / `DISPATCH_FAILED` / `DISPATCH_UNKNOWN`. |
| **EventBridge Scheduler** *(Optional)* | Cloud cron job triggering simulated cold-wave check-ins on a timer. |
| **AWS IAM** | Permissions system ("who can call what") using least-privilege **Execution Roles** instead of hardcoded secret keys. |
| **Amazon CloudWatch** | Central logs (`print()` / `logging`), error metrics, and notification-only billing alarms. |
| **AWS SAM** | Infrastructure-as-Code tool (`template.yaml`) packaging Python Lambdas into ZIPs and deploying our AWS backend without Docker. |

---

### 3. Flask Routes vs. API Gateway & AWS Lambda

If you already know **Flask** and **SQL**, here is how Khidki maps to AWS:

| Concept | In Flask + SQL (What You Know) | In Khidki on AWS |
|---|---|---|
| **Web server** | `app = Flask(__name__)` running continuously on port 5000 | **API Gateway** listens for HTTPS continuously; **Lambda** wakes up per request |
| **Route decorator** | `@app.route("/checkins/<id>/respond", methods=["POST"])` | API Gateway HTTP API route in SAM `template.yaml` pointing to `lambda_handler(event, context)` |
| **Request JSON** | `request.get_json()` | `json.loads(event["body"])` validated with pure-Python `shared/` dataclasses |
| **Path/query params** | `id` argument / `request.args.get("ward_id")` | `event["pathParameters"]["checkin_id"]` / `event["queryStringParameters"]["ward_id"]` |
| **HTTP response** | `return jsonify(data), 200` | `return {"statusCode": 200, "headers": {...}, "body": json.dumps(data)}` |
| **Database** | SQLite/PostgreSQL tables + transactions | **DynamoDB** tables queried by PK/GSI with `ConditionExpression` |
| **Long tasks** | Background thread / Celery worker | Async Lambda invocation (`202 Accepted`) + `OnFailure` failure-handler Lambda + bounded frontend polling |
| **Auth to DB/AWS** | Connection string / password in `.env` | **IAM Execution Role** attached to Lambda automatically (zero passwords in code) |

---

### 4. Core Concepts You Must Learn Before Approving This Architecture

#### Original Five Foundations (Preserved)
1. **Stateless Lambda & the 30-Second HTTP API Integration Limit:**
   Lambda functions do not stay running like Flask, and API Gateway HTTP API v2 enforces a **30-second maximum integration timeout**. Because Hindi audio transcription can exceed 30 seconds (estimated ~15–45s), voice check-ins return `202 Accepted` and let the browser poll `GET /checkins/{id}` on a bounded 90s timer.
2. **S3 Pre-Signed URLs (Direct Browser-to-S3 Upload):**
   Instead of sending binary audio through API Gateway and Lambda, our backend generates a temporary 5-minute **pre-signed PUT URL** signed with `If-None-Match: *` so the browser uploads audio straight to private S3 once without overwrites.
3. **DynamoDB Keys & Access Patterns (No `JOIN`s):**
   DynamoDB requires designing tables around queries (`GetItem` by PK or `Query` on a GSI). Two explicit tables (`khidki_households`, `khidki_checkins`) avoid SQL habits and expensive `Scan` operations.
4. **IAM Execution Roles (Zero Secrets in Code):**
   Python code never stores AWS keys. SAM attaches least-privilege IAM Roles granting each Lambda only the exact actions and resources it needs.
5. **AI Extraction vs. Deterministic Safety Firewall + Notification Honesty:**
   Bedrock extracts structured JSON facts only; pure Python in `risk_engine/` enforces the 4-tier deterministic rules and whitelisted messages, while SNS never claims guaranteed delivery or exactly-once semantics.

#### Additional Essential Concepts (Added per Codex Review)
6. **Authentication vs. Authorization:**
   - **Authentication** verifies *who* the caller is (`401 Unauthorized` if missing/expired—e.g., an operator session or a signed household check-in token).
   - **Authorization** checks *what* that verified caller can access (`403 Forbidden`—e.g., blocking Household A from Household B's check-in, or blocking households from `/triggers/cold-wave` and `/dashboard/wards`). Never embed permanent operator secrets in React code, and keep authorizer cache TTL disabled (`0`) or strictly resource-scoped.
7. **Idempotency:**
   An operation is *idempotent* if sending the same request twice produces the same outcome without duplicating side effects. In Khidki, `Idempotency-Key`, `upload_attempt_id`, deterministic Transcribe job names (`khidki-{id}-{attempt}`), and conditional DynamoDB updates prevent duplicate Transcribe jobs, duplicate Bedrock calls, and duplicate emergency SNS alerts.
8. **Conditional DynamoDB Writes (`ConditionExpression`):**
   Like optimistic locking in SQL, DynamoDB `ConditionExpression` rejects stale or concurrent writes when state has already advanced—preventing a failed retry from overwriting `ASSESSED` or double-claiming an SNS notification lock.
9. **Emergency-Rule Precedence:**
   Rules evaluate in strict order: **(1)** Emergency/CO symptoms -> `EMERGENCY_PATHWAY` (even if fields are missing); **(2)** Confirmed indoor coal -> `HIGH_RISK` (even if a window is open or ventilation is unknown); **(3)** Missing/unknown/contradictory info -> `NEEDS_CLARIFICATION_CAUTION`; **(4)** Explicit negative symptoms AND explicit negative coal -> `LOW_REPORTED_RISK_UNVERIFIED`.
10. **Asynchronous Processing & Retries:**
    `VoiceProcessorLambda` runs asynchronously (`InvocationType="Event"`, `MaximumRetryAttempts: 1`). Because a passive queue alone does not update DynamoDB, an explicit **`OnFailure` destination invokes `VoiceFailureHandlerLambda`** to move exhausted failures out of `TRANSCRIBING` into `FAILED_ASYNC_PROCESSING`, alongside a `135s` stale-deadline sweep on read.
11. **Pre-Signed URL Limitations:**
    Anyone holding a pre-signed PUT URL before its 300s expiry could upload—and without guards, could overwrite the same S3 object. Khidki signs `If-None-Match: *` (blocking overwrites with `412`), uses a unique server-generated `upload_attempt_id` key, and remembers that `HeadObject` (authorized by `s3:GetObject`) validates **metadata only**, so `VoiceProcessorLambda` must inspect actual audio bytes/duration.
12. **Lambda IAM Execution Roles (Least Privilege Deep Dive):**
    Each Lambda gets its own role with only valid IAM actions—for instance, `KhidkiApiLambdaRole` needs `bedrock:InvokeModel` for sync text check-ins and `s3:GetObject` to authorize `HeadObject` (there is no `s3:HeadObject` IAM action), while `KhidkiVoiceFailureHandlerRole` gets only CloudWatch Logs + `khidki_checkins` `GetItem`/`UpdateItem`.
13. **AWS Cost Safeguards (Notification-Only Budgets):**
    AWS Budgets and CloudWatch billing alarms ($5 / $20 / $50 alerts on your $100 credits) send **notifications only—they do NOT enforce a hard spending cap or halt services**. Runtime guardrails (API Gateway throttling, `<= 5 MB` / `<= 30s` audio caps, Bedrock `max_tokens` limits, 7-day S3 expiry) provide the active spend protection.

---

### 5. Five Questions to Test Your Understanding

1. Why do we return `202 Accepted` and run bounded polling for voice check-ins instead of waiting for Amazon Transcribe inside API Gateway's **30-second** maximum integration timeout?
2. Why is `s3:HeadObject` invalid in an IAM policy (which action authorizes `HeadObject` instead?), and what can `HeadObject` *not* verify about an uploaded audio file?
3. Why must `risk_engine/` assign `HIGH_RISK` when `coal_burning_indoors=True` and `window_open=None`, and `NEEDS_CLARIFICATION_CAUTION` when `symptoms_reported="unknown"` and `coal_burning_indoors=False`?
4. How do `If-None-Match: *`, `VoiceFailureHandlerLambda` (`OnFailure`), and persisting `ASSESSED` before SNS protect against S3 overwrites, stuck `TRANSCRIBING` check-ins, and crashes after `sns.publish`?
5. Why should `python3.14` still be tested on the actual `python3.14` runtime even if `ruff` is configured with `target-version = "py314"` or `"py313"`?

---

### 6. Technical Decisions Requiring Your Explicit Approval

Full options and trade-offs are documented in [ADR-001-architecture.md](file:///c:/Users/mohdh/Desktop/Projects/Khidki/docs/decisions/ADR-001-architecture.md):

1. **API Gateway HTTP API v2** (`30s` max integration timeout, strict CORS + throttling).
2. **Conditional S3 pre-signed PUT (`If-None-Match: *`) + Async `VoiceProcessorLambda` + `VoiceFailureHandlerLambda` (`OnFailure`)**.
3. **Two explicit On-Demand DynamoDB tables** with assessment-before-SNS persistence and the 6-state SNS model.
4. **Core MVP first** (EventBridge Scheduler & Polly TTS deferred until Core MVP passes QA).
5. **Preferred provisional region:** `ap-south-1` (Mumbai), pending live account verification.
6. **Preferred Python Lambda runtime:** `python3.14` (matching local `Python 3.14.10`, alternative `python3.13`), using pure-Python stdlib validation (`pydantic` kept in `.venv` dev/test only).
7. **Hackathon Escalation Channel:** SNS Email / HTTPS + max 1–2 OTP-verified sandbox test numbers.
8. **Minimal Authorization Model:** Scoped HMAC household tokens + Operator Lambda Authorizer (Option B) vs. Cognito User Pools (Option A).

---

## Part 2 — Git Synchronization & Validation Summary

### Local Git Synchronization Requirement
- Local `hamzah` (`92c2d5b`) is **2 commits behind `origin/hamzah`** (`49e2b14`: `3b1cc15` and `49e2b14`, both modifying `README.md` only).
- All 4 untracked Module 2A files remain intact in `docs/` and do not overlap `README.md`. No pull, merge, or commit was executed.

### Validation Performed
- Verified Git state (`git status`, `git branch -vv`, `git log HEAD..origin/hamzah`, `git show --stat 3b1cc15 49e2b14`, `git ls-remote --heads origin`), `Python 3.14.10`, and `SAM CLI 1.175.0`.
- Checked for local Mermaid CLI (`mmdc` / `mermaid-cli`): **not installed**, so the 3 Mermaid diagrams in [system-diagram.md](file:///c:/Users/mohdh/Desktop/Projects/Khidki/docs/architecture/system-diagram.md) were checked structurally for balanced code fences and consistent terminology rather than rendered with an external Mermaid parser.
- All 24 acceptance test cases in Section 12 of [system-architecture.md](file:///c:/Users/mohdh/Desktop/Projects/Khidki/docs/architecture/system-architecture.md) are **proposed designs only—not executed**.
