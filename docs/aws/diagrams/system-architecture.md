# Diagram 1 — Complete AWS System Architecture

> **Status:** Planned Architecture (Not Yet Deployed). Solid arrows denote synchronous HTTPS/SDK calls; dashed arrows denote asynchronous invocation, logging, or planned trust-boundary flows.

```mermaid
flowchart LR
    subgraph ClientZone["Browser Trust Boundary (Untrusted Client)"]
        Household["Household User Browser (Hindi Text / MediaRecorder + Static Emergency Card)"]
        Operator["Operator Browser (Ward Dashboard)"]
    end

    subgraph FrontendZone["AWS Amplify Hosting (HTTPS Static SPA)"]
        Amplify["AWS Amplify Hosting (React + Vite UI)"]
    end

    subgraph EdgeZone["AWS Edge & Upload Boundary"]
        APIGW["Amazon API Gateway HTTP API v2 (CORS + Throttling, 30s Max)"]
        S3[("Amazon S3 Private Bucket (raw-audio & transcripts, 7-day TTL)")]
    end

    subgraph ComputeZone["Serverless Compute & Safety Boundary (AWS Lambda + IAM Execution Roles)"]
        ApiLambda["Lambda: ApiLambda (Auth, Triggers, Upload-URL, Sync Text, Polling, Dashboard)"]
        VoiceLambda["Lambda: VoiceProcessorLambda (90s Timeout, MaxRetries=0)"]
        FailLambda["Lambda: VoiceFailureHandlerLambda (OnFailure Target)"]
        Risk["Deterministic Safety Engine & Message Verifier (Pure Python in Lambda ZIP)"]
    end

    subgraph DataAndAIServices["AWS Managed Data, AI & Alert Services"]
        DDB[("Amazon DynamoDB (khidki_households & khidki_checkins, PAY_PER_REQUEST)")]
        Secrets["SSM Parameter Store / Secrets Manager (Operator Creds & HMAC Key)"]
        Transcribe["Amazon Transcribe (hi-IN Batch ASR)"]
        Bedrock["Amazon Bedrock (Structured JSON Extraction Only)"]
        SNS["Amazon SNS Topic (Confirmed Email Escalation)"]
        CW["Amazon CloudWatch (Logs 7-day Retention & Notification-Only Alerts)"]
    end

    Household -->|"1. HTTPS Static App"| Amplify
    Operator -->|"1. HTTPS Static App"| Amplify
    Household -->|"2. Conditional PUT (If-None-Match: *, <=5MB)"| S3
    Household -->|"3. HTTPS + Household Bearer Token"| APIGW
    Operator -->|"3. HTTPS + Operator Bearer Token"| APIGW

    APIGW -->|"Sync Proxy Invoke"| ApiLambda
    ApiLambda -->|"Read Auth Secrets"| Secrets
    ApiLambda -->|"Conditional Put/Get/Query"| DDB
    ApiLambda -->|"Sign PUT & HeadObject (s3:GetObject)"| S3
    ApiLambda -->|"Sync Text Fact Extraction"| Bedrock
    ApiLambda -->|"Evaluate Rules & Verify Template"| Risk
    ApiLambda -.->|"Async Invoke (Event)"| VoiceLambda

    VoiceLambda -.->|"OnFailure Destination"| FailLambda
    FailLambda -.->|"Mark FAILED_ASYNC_PROCESSING"| DDB
    VoiceLambda -->|"Start/Poll ASR (<=80s)"| Transcribe
    Transcribe -->|"Read Audio / Write Transcript"| S3
    VoiceLambda -->|"Extract JSON Facts"| Bedrock
    VoiceLambda -->|"Evaluate Rules & Verify Template"| Risk
    VoiceLambda -->|"Conditional ASSESSED + DISPATCH_PENDING"| DDB

    ApiLambda -->|"Idempotent Publish (DISPATCH_IN_PROGRESS -> ATTEMPTED)"| SNS
    VoiceLambda -->|"Idempotent Publish (DISPATCH_IN_PROGRESS -> ATTEMPTED)"| SNS
    SNS -.->|"Test Email Notification"| Operator

    ApiLambda -.->|"Redacted Logs"| CW
    VoiceLambda -.->|"Redacted Logs"| CW
    FailLambda -.->|"Redacted Logs"| CW

    style ClientZone fill:#f8fafc,stroke:#64748b,stroke-width:2px
    style FrontendZone fill:#eff6ff,stroke:#2563eb,stroke-width:2px
    style EdgeZone fill:#fefce8,stroke:#ca8a04,stroke-width:2px
    style ComputeZone fill:#ecfdf5,stroke:#059669,stroke-width:2px
    style DataAndAIServices fill:#fdf2f8,stroke:#db2777,stroke-width:2px
```

## Legend & Trust Boundaries
- **Untrusted Client (`#f8fafc`):** Browser never holds AWS keys, HMAC signing secrets, or safety-rule authority.
- **Amplify (`#eff6ff`):** Serves HTTPS React bundle including the persistent static Emergency Help Card.
- **Edge (`#fefce8`):** Enforces Amplify-origin CORS, API throttling, 30s HTTP integration limit, and `If-None-Match: *` S3 conditional uploads.
- **Compute (`#ecfdf5`):** Enforces Option B Bearer token verification, DynamoDB `ConditionExpression` locks, deterministic safety precedence, and `HouseholdCheckInView` projection.
- **Managed Services (`#fdf2f8`):** Pay-per-use AWS services isolated behind least-privilege IAM Execution Roles.
