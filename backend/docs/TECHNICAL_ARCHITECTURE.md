# Architecture
```mermaid
flowchart LR
 EB[EventBridge Scheduler] --> L1[Lambda: checkin scheduler]
 WX[Cold-wave alert (manual/admin fallback)] --> L2[Lambda: weather]
 L2 --> DDB[(DynamoDB khidki-main)]
 L1 --> DDB
 SIM[Simulated Call Console / TelephonyAdapter] --> API[API Gateway HTTP API + Cognito]
 API --> L3[Lambda: responses]
 L3 --> PAR[Parser (Bedrock LLM or mock) -> ParsedResponse]
 L3 --> RULES[khidki_rules.evaluate() Lambda layer]
 L3 --> DDB
 L3 --> ESC[Escalation + outbox Lambda] --> SNS[SNS email / SMS SIMULATED]
 POLLY[Polly hi-IN] --> S3[(S3 audio)] --> TR[Transcribe hi-IN] --> L3
 WEB[React dashboard on Amplify] --> API
 L3 --> CW[CloudWatch logs/alarms]
```
Data flow: check-in -> transcript -> parser (facts) -> schema validation -> rules (status) -> persist assessment+audit -> escalation if URGENT/UNREACHABLE (consent checked) -> dashboard.
Region: ap-south-1 primary; Polly/Bedrock/Transcribe per Day-1 verification (cross-region client allowed, documented).
Security: Cognito JWT roles (ward_admin, asha, neighbour, viewer); least-privilege IAM per Lambda; S3 private + SSE; phones masked; audit append-only; synthetic data only.
Cost: not invented. Dev1 must record real estimates from AWS pricing pages in docs/feasibility.md; budget alarm set. Telephony/SMS third parties are NOT covered by AWS credits.

## Your slice
See ROLE_AND_RESPONSIBILITIES.md. Boundaries: Dev3 never computes status; Dev4's khidki_rules is the only decision point; Dev2 only displays backend status.