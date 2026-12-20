# Role and responsibilities - Developer 3 - Backend, Database & Serverless (AWS) Engineer
## You own (exactly one owner per module)
- Lambda handlers (Python 3.12)
- API Gateway HTTP API + Cognito authorizer
- DynamoDB single table
- EventBridge Scheduler check-in orchestration
- Notification outbox + SNS email + SIMULATED SMS
- Escalation orchestration
- Audit log
- Dashboard APIs
- Weather alert ingestion (+ manual fallback)
## You must NOT implement
- Safety decisions (must call khidki_rules.evaluate(); never re-implement)
- Parser logic
- UI
## You provide
- Deployed REST API implementing contracts v1.0
## You receive
- khidki_rules library + parser Lambda (Dev4)
- SAM root (Dev1)
## Team ownership matrix
| Module | Dev1 | Dev2 | Dev3 | Dev4 |
|---|---|---|---|---|
| Repo/CI/AWS root/IAM/contracts | A/R | C | C | C |
| Dashboard + Simulated Call Console UI | A | R | C | C |
| Lambda APIs, DynamoDB, scheduler, escalation, outbox | A | I | R | C |
| Parser, khidki_rules, registry, voice, evaluation | A | I | C | R |
| Integration & deployment & demo | R/A | C | C | C |
(R=responsible, A=accountable, C=consulted, I=informed)
