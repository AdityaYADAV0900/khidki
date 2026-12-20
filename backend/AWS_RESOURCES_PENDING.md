# AWS Resources & Integrations Pending Provisioning (Dev3)

Per instructions, everything requiring live AWS resources or infrastructure provisioning has been **deferred** and cleanly abstracted behind local/in-memory adapters (`InMemoryKhidkiStore`, `local_dev` auth headers, `default_mock_parser`, and `outbox` notifications) so all business logic, contracts, state transitions, and safety gates work and are tested offline right now.

## Pending AWS Items (Complete After AWS Account & Dev1 Stack Ready)

| Phase | AWS Resource / Integration | Current Local Placeholder | What to Wire Later |
|---|---|---|---|
| **B0** | AWS SAM `backend/template.yaml` + API Gateway HTTP API (`ap-south-1`) | `backend/src/local_server.py` + `backend/src/router.py` | Define SAM `AWS::Serverless::HttpApi`, Lambda functions, and deploy to `dev` stage (with Dev1 approval). |
| **B0** | DynamoDB single table `khidki-main` (`PK`, `SK`, `GSI1` with `GSI1PK`/`GSI1SK`) | `InMemoryKhidkiStore` in `backend/src/storage.py` | Add `DynamoDBKhidkiStore` using `boto3.resource("dynamodb").Table(TABLE_NAME)` matching the exact `PK`/`SK`/`GSI1` keys already emitted by `storage.py`. |
| **B0 / B6** | Amazon Cognito User Pool + JWT Authorizer (`ward_admin`, `asha`, `neighbour`, `viewer`) | `X-Khidki-Role` header in `KHIDKI_AUTH_MODE=local_dev` (`backend/src/auth.py`) | Attach Cognito JWT authorizer on API Gateway and set `KHIDKI_AUTH_MODE=strict_jwt` in deployed Lambda env. |
| **B2** | Amazon EventBridge Scheduler (`schedule` at household `bedtime_local`) | `backend/src/scheduler_handler.py` (`schedule_ward_checkins`) | Create EventBridge Scheduler rule/target invoking `scheduler_handler` + retry timers (3 attempts, 10 min apart). |
| **B2 (Nami Multi-Slot)** | **Server-Side Background Check-In Scheduler** (Morning/Night Mandatory + Custom Slots when browsers are closed) | Browser `setInterval` poller (`/api/v1/checkin-flow/check-due`) in `ui.py` | Deploy EventBridge Scheduler cron + Step Functions wait-30s state machine triggering outbound Twilio calls + 4-tier escalation ladder server-side even when all web tabs are closed. |
| **B3** | AWS Lambda invoke to Dev4 `khidki-parser` + shared `KhidkiRulesLayer` | `default_mock_parser` + bundled `backend/layers/khidki_rules/` | Set `PARSER_LAMBDA_ARN` env var and invoke `boto3.client("lambda").invoke(...)` (35s timeout); attach Dev4's `khidki_rules` layer in SAM. |
| **B4** | Amazon SNS Topic + Verified SMS / Web Push (`confirm-ok?token=...` Deep Links) | `backend/src/notify.py` + `/api/v1/checkin-flow/confirm-ok?token=...` | Publish signed one-tap Confirm-OK SMS/Push/email notifications via SNS + Firebase/APNs Web Push so locked mobile phones receive alerts immediately. |
| **B5** | Automated Weather / Cold-Wave Feed (if verified) | Manual admin `POST /api/v1/weather-alerts` in `backend/src/weather.py` | Keep manual admin fallback; optionally wire scheduled IMD/verified feed triggering dynamic extra mid-night check-ins. |
| **B6** | Amazon CloudWatch Log Groups, Metric Filters & Alarms + IoT Sensor Partition (`SENSOR#<id>`) | Structured `AUDIT` items + `POST /api/v1/sensors/reading` in `sensors.py` | Add CloudWatch alarms for failed check-ins, 5xx errors, parser timeouts, and AWS IoT Core MQTT ingestion into `SENSOR#<id>`. |
| **Day-1** | AWS Budget & Cost Feasibility Verification | N/A | Record real pricing URLs/dates in `docs/` per `TECHNICAL_ARCHITECTURE.md` before hackathon submission. |
