# Khidki (Angithi Alert) — System Architecture Diagrams

**Status:** Proposed — Final Targeted Corrections Applied (Module 2A — Awaiting Final Codex Review & Hamzah Approval)

---

## 1. High-Level AWS Component & Trust-Boundary Diagram

```mermaid
flowchart LR
    User["Household Browser (Text / MediaRecorder + Static Emergency Card)"] -->|"HTTPS Static UI"| Amplify["AWS Amplify Hosting"]
    User -->|"Conditional PUT (If-None-Match: *, <=5MB, Unique Key)"| S3["Amazon S3 (Private raw-audio & transcripts)"]
    User -->|"HTTPS + Scoped Household Token"| APIGW["API Gateway HTTP API v2 (CORS + Throttling)"]
    Operator["Operator Dashboard"] -->|"HTTPS + Operator Session Auth"| APIGW

    APIGW -->|"Proxy Invoke (30s Max)"| ApiLambda["Lambda: ApiHandler (Python, Stdlib Validation)"]
    EB["EventBridge Scheduler (Optional)"] -.->|"Scheduled Trigger"| ApiLambda

    ApiLambda -->|"Conditional Put/Get/Query"| DDB[("Amazon DynamoDB: households & checkins")]
    ApiLambda -->|"Sign Conditional PUT & HeadObject (s3:GetObject)"| S3
    ApiLambda -->|"Sync Text Extraction (bedrock:InvokeModel)"| Bedrock["Amazon Bedrock (Fact Extraction Only)"]
    ApiLambda -->|"Async Invoke (Event)"| VoiceLambda["Lambda: VoiceProcessor (Python, 120s)"]

    VoiceLambda -->|"OnFailure Destination"| FailLambda["Lambda: VoiceFailureHandler"]
    FailLambda -->|"Mark FAILED_ASYNC_PROCESSING"| DDB

    VoiceLambda -->|"Start/Get ASR (hi-IN, <=90s)"| Transcribe["Amazon Transcribe"]
    Transcribe -->|"Read Audio / Write Transcript"| S3
    VoiceLambda -->|"Extract Facts JSON"| Bedrock
    VoiceLambda -->|"Evaluate Rules"| Risk["Deterministic Risk Engine & Message Verifier"]
    ApiLambda -->|"Evaluate Rules"| Risk

    Risk -->|"1. Persist ASSESSED + DISPATCH_PENDING"| DDB
    Risk -->|"2. Lock DISPATCH_IN_PROGRESS -> Publish"| SNS["Amazon SNS Escalation Topic"]
    SNS -->|"DISPATCH_ATTEMPTED / FAILED / UNKNOWN"| Sub["Test Email / Sandbox Phone"]

    ApiLambda -->|"Logs & Metrics"| CW["Amazon CloudWatch + Billing Alerts"]
    VoiceLambda -->|"Logs & Metrics"| CW
    FailLambda -->|"Logs & Metrics"| CW
```

---

## 2. End-to-End Check-In Flow (Sync Text vs. Async Browser Voice)

```mermaid
sequenceDiagram
    autonumber
    actor H as Household Browser (Token Scoped)
    participant API as API Gateway + ApiLambda
    participant S3 as Amazon S3 (Private)
    participant VP as VoiceProcessor Lambda
    participant FH as VoiceFailureHandler Lambda
    participant TR as Amazon Transcribe (hi-IN)
    participant BR as Amazon Bedrock (Extractor)
    participant RE as Deterministic Risk Engine
    participant DB as DynamoDB (Conditional)
    participant SNS as Amazon SNS

    alt Fast Path: Hindi Text Check-In
        H->>API: POST /checkins/{id}/respond (text + Idempotency-Key)
        API->>API: Verify household token + stdlib schema
        API->>BR: Extract symptoms vs. environment JSON
        alt Bedrock succeeds
            BR-->>API: Structured facts JSON
        else Bedrock fails or times out
            API->>RE: Fallback unknown facts (safe caution + static emergency help)
        end
        API->>RE: Precedence 1..4 -> verified template
        RE-->>API: risk_tier, emergency_flag, verified_message
        API->>DB: Conditional update ASSESSED + DISPATCH_PENDING (or NOT_REQUIRED)
        opt sns_dispatch_status == DISPATCH_PENDING
            API->>DB: Conditional lock DISPATCH_IN_PROGRESS
            API->>SNS: Publish escalation alert (synthetic target)
            alt Publish succeeds
                SNS-->>API: MessageId
                API->>DB: Update DISPATCH_ATTEMPTED
            else Publish fails
                API->>DB: Update DISPATCH_FAILED
            end
        end
        API-->>H: 200 OK (verified_message + emergency help + disclaimer)
    else Async Path: Browser Voice Check-In
        H->>API: POST /checkins/{id}/upload-url (type, size <= 5MB)
        API->>DB: Store server key raw-audio/{hh}/{id}/{attempt}.webm
        API-->>H: 200 OK (pre-signed PUT URL + If-None-Match: *, 300s)
        H->>S3: PUT audio (If-None-Match: *, Content-Type, Content-Length)
        H->>API: POST /checkins/{id}/respond (input_mode=voice, attempt_id)
        API->>S3: HeadObject metadata check (s3:GetObject)
        API->>DB: Conditional update TRANSCRIBING (deadline +135s)
        API-)VP: Async invoke (OnFailure -> VoiceFailureHandlerLambda)
        API-->>H: 202 Accepted (status=TRANSCRIBING)
        VP->>VP: Validate actual audio bytes & duration
        VP->>TR: StartTranscriptionJob (khidki-{id}-{attempt_id})
        alt Transcribe succeeds within 90s budget
            TR-->>VP: Hindi transcript text
            VP->>BR: Extract symptoms vs. environment JSON
            VP->>RE: Precedence 1..4 -> verified template
            VP->>DB: Conditional update ASSESSED + DISPATCH_PENDING (or NOT_REQUIRED)
            opt sns_dispatch_status == DISPATCH_PENDING
                VP->>DB: Conditional lock DISPATCH_IN_PROGRESS -> SNS -> DISPATCH_ATTEMPTED/FAILED
            end
        else Invalid audio / Transcribe fails / Timeout / Exhausted retries
            VP-->>FH: OnFailure destination (if worker retries exhausted)
            FH->>DB: Conditional update FAILED_ASYNC_PROCESSING / FAILED_*
        end
        H->>API: GET /checkins/{id} (bounded poll <= 90s; stale > 135s -> FAILED_TIMEOUT)
        API-->>H: 200 OK (terminal/retry state + text fallback + static emergency card)
    end
```

---

## 3. Deterministic Safety Precedence & Trust Boundary

```mermaid
flowchart TD
    In["Input / Extracted Facts (Symptoms + Environment) or AI/ASR Failure"] --> P1{"1. Any Emergency / CO Symptom Evidence?"}
    P1 -->|"Yes (Even if env fields missing/unknown)"| E1["EMERGENCY_PATHWAY + Evacuate to Fresh Air"]
    P1 -->|"No / Unknown"| P2{"2. Confirmed Indoor Coal / Angithi?"}
    P2 -->|"Yes (Even if window open or env missing)"| E2["HIGH_RISK (Never Safe)"]
    P2 -->|"No / Unknown"| P3{"3. Symptoms Explicitly Negative AND Coal Explicitly Negative AND Complete?"}
    P3 -->|"No (Any missing, unknown, or contradictory)"| E3["NEEDS_CLARIFICATION_CAUTION + Static Emergency Card"]
    P3 -->|"Yes (Sufficient negative evidence)"| E4["LOW_REPORTED_RISK_UNVERIFIED + CO Disclaimer"]

    E1 --> Verifier["Message Verifier (Approved Citations & Templates Only)"]
    E2 --> Verifier
    E3 --> Verifier
    E4 --> Verifier
```
