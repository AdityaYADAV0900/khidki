# Diagram 2 — Hindi Text Check-In Sequence

> **Status:** Planned Architecture (Not Yet Deployed). Covers synchronous `POST /api/v1/checkins/{checkin_id}/respond` (`input_mode: "text"`).

```mermaid
sequenceDiagram
    autonumber
    actor H as Household Browser (Bearer Token)
    participant APIGW as API Gateway HTTP API v2
    participant API as ApiLambda (Python 3.14)
    participant BR as Amazon Bedrock
    participant RE as Deterministic Risk Engine & Verifier
    participant DDB as DynamoDB (khidki_checkins)
    participant SNS as Amazon SNS (Confirmed Email)

    H->>APIGW: POST /api/v1/checkins/{id}/respond (text + Idempotency-Key)
    APIGW->>API: Proxy HTTP event (30s max integration)
    API->>API: Verify HouseholdBearerAuth + checkin_id ownership
    API->>DDB: GetItem (check idempotency & state != ASSESSED)
    alt Idempotent replay with matching key
        DDB-->>API: Existing ASSESSED record
        API-->>H: 200 OK (HouseholdCheckInView)
    else New submission
        API->>BR: Converse JSON extraction (<=20s guard, temp=0.0)
        alt Bedrock succeeds
            BR-->>API: ParsedExtraction JSON (facts only)
        else Bedrock error / timeout / invalid JSON
            API->>RE: Build failed_extraction fallback facts
        end
        API->>RE: Evaluate Precedence 1..4 + block unapproved advice
        RE-->>API: RiskAssessmentResult (tier, rule_ids, emergency_help, disclaimer)
        API->>DDB: Conditional Put ASSESSED + DISPATCH_PENDING (or NOT_REQUIRED)
        opt notification_state == DISPATCH_PENDING
            API->>DDB: Conditional lock DISPATCH_IN_PROGRESS (30s TTL)
            API->>SNS: Publish escalation alert (synthetic email target)
            alt SNS publish succeeds
                SNS-->>API: MessageId
                API->>DDB: Update DISPATCH_ATTEMPTED
            else SNS publish raises error
                API->>DDB: Update DISPATCH_FAILED
            end
        end
        API-->>H: 200 OK (HouseholdCheckInView + emergency_help + disclaimer)
    end
```
