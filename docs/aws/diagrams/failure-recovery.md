# Diagram 8 — Failure Handling & Recovery Flows

> **Status:** Planned Architecture (Not Yet Deployed). Covers all 8 critical failure modes defined in Module 3A/4.

```mermaid
flowchart TD
    F1["1. Bedrock Failure / Timeout (>20s)"] --> R1["ApiLambda / VoiceLambda builds failed_extraction -> NEEDS_CLARIFICATION_CAUTION + Static Emergency Help"]
    F2["2. Transcribe Job Failure / >80s Poll Timeout"] --> R2["VoiceLambda sets FAILED_TRANSCRIPTION or FAILED_TIMEOUT -> UI offers text fallback"]
    F3["3. Duplicate HTTP Request (Same Idempotency-Key / attempt_id)"] --> R3["ApiLambda returns cached 200/202 state; no second Bedrock, Transcribe, or SNS call"]
    F4["4. Expired / Stale Worker (attempt mismatch or deadline <= now)"] --> R4["Preflight aborts before ASR/LLM; DDB ConditionExpression rejects stale write; GET reconciles >105s -> FAILED_TIMEOUT"]
    F5["5. Failed Async Invocation / Unhandled Worker Crash (Retries=0)"] --> R5["Lambda OnFailure invokes VoiceFailureHandlerLambda -> DDB TRANSCRIBING -> FAILED_ASYNC_PROCESSING"]
    F6["6. Stranded DISPATCH_PENDING (Crash before SNS lock)"] --> R6["ASSESSED emergency preserved; Ward Dashboard highlights pending count for operator recovery"]
    F7["7. SNS Publish Error or Lock Expiry (Crash after SNS publish)"] --> R7["ClientError -> DISPATCH_FAILED; Expired 30s lock -> DISPATCH_UNKNOWN (emergency guidance stays visible)"]
    F8["8. DynamoDB ConditionalCheckFailedException / S3 409 or 412"] --> R8["API returns 409 Conflict cleanly; S3 409/412 prompts frontend to request fresh upload-url"]

    style F1 fill:#fef2f2,stroke:#dc2626
    style F2 fill:#fef2f2,stroke:#dc2626
    style F3 fill:#fffbeb,stroke:#d97706
    style F4 fill:#fffbeb,stroke:#d97706
    style F5 fill:#fef2f2,stroke:#dc2626
    style F6 fill:#fffbeb,stroke:#d97706
    style F7 fill:#fef2f2,stroke:#dc2626
    style F8 fill:#eff6ff,stroke:#2563eb
```
