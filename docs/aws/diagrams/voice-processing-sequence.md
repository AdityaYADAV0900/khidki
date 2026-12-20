# Diagram 3 — Browser Voice-Processing Sequence

> **Status:** Planned Architecture (Not Yet Deployed). Covers browser recording, conditional S3 upload, `202 Accepted`, async worker execution, bounded polling, and explicit failure states.

```mermaid
sequenceDiagram
    autonumber
    actor H as Household Browser (MediaRecorder <=30s)
    participant API as API Gateway + ApiLambda
    participant S3 as Amazon S3 (Private Bucket)
    participant VP as VoiceProcessorLambda (90s, Retries=0)
    participant FH as VoiceFailureHandlerLambda
    participant TR as Amazon Transcribe (hi-IN)
    participant BR as Amazon Bedrock
    participant RE as Risk Engine & Verifier
    participant DDB as DynamoDB (khidki_checkins)
    participant SNS as Amazon SNS

    H->>H: Record Hindi audio (<=30s, <=5MB)
    H->>API: POST /api/v1/checkins/{id}/upload-url (type, size, duration)
    API->>API: Verify HouseholdBearerAuth + ownership
    API->>DDB: Conditional update UPLOAD_READY + active_attempt_id=att-...
    API-->>H: 200 OK (pre-signed PUT URL + If-None-Match: *, 300s)

    H->>S3: PUT audio (If-None-Match: *, Content-Type, Content-Length)
    alt Repeated PUT or conflict
        S3-->>H: 412 Precondition Failed / 409 Conflict (request fresh upload-url)
    else Upload succeeds
        S3-->>H: 200 OK (ETag)
    end

    H->>API: POST /api/v1/checkins/{id}/respond (input_mode=voice, upload_attempt_id)
    API->>S3: HeadObject metadata check (via s3:GetObject)
    API->>DDB: Conditional update TRANSCRIBING (deadline = now + 105s, upload_state=SUBMITTED)
    API-)VP: Async invoke (InvocationType=Event, OnFailure -> FH)
    API-->>H: 202 Accepted (poll_after=3s, max_poll=90s, emergency_help)

    VP->>DDB: Preflight check (attempt_id, TRANSCRIBING, deadline > now)
    VP->>VP: Validate actual audio bytes & duration
    alt Invalid audio bytes
        VP->>DDB: Conditional update FAILED_INVALID_AUDIO
    else Valid audio
        VP->>TR: StartTranscriptionJob (khidki-{id}-{att}, hi-IN)
        loop Bounded poll (<=80s)
            VP->>TR: GetTranscriptionJob
        end
        alt Transcribe COMPLETED
            TR-->>VP: Transcript JSON in S3
            VP->>BR: Extract ParsedExtraction JSON
            VP->>RE: Evaluate Precedence 1..4 + Verifier
            VP->>DDB: Conditional update ASSESSED + DISPATCH_PENDING (deadline > now)
            opt notification_state == DISPATCH_PENDING
                VP->>DDB: Conditional lock DISPATCH_IN_PROGRESS -> SNS -> ATTEMPTED/FAILED
            end
        else Transcribe FAILED / Timeout / Worker Crash
            VP->>DDB: Conditional update FAILED_TRANSCRIPTION / FAILED_TIMEOUT
            VP--)FH: OnFailure async destination (if worker crashed/timed out)
            FH->>DDB: Conditional update FAILED_ASYNC_PROCESSING
        end
    end

    loop Bounded Frontend Poll (every 3s <=90s)
        H->>API: GET /api/v1/checkins/{id}
        API->>DDB: GetItem (reconcile stale >105s -> FAILED_TIMEOUT)
        API-->>H: 200 OK (HouseholdCheckInView: ASSESSED or FAILED_* + text fallback)
    end
```
