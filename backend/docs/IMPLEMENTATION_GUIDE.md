# Implementation guide - Developer 3 - Backend, Database & Serverless (AWS) Engineer
Implementation is organised by phase; see PHASE_WISE_EXECUTION_PLAN.md for exact steps/files/tests.

## Task table
| Task ID | Task | Priority | Dependency | Est. h | Output | Acceptance |
|---|---|---|---|---|---|---|
| B0-T1 | Create backend/template.yaml (or nested) | P0 | SAM CLI | 1.0 | backend/template.yaml | Health 200 locally and deployed |
| B0-T2 | Table `khidki-main` PK/SK + GSI1 | P0 | SAM CLI | 1.0 | backend/template.yaml | Health 200 locally and deployed |
| B0-T3 | `GET /api/v1/health` Lambda | P0 | SAM CLI | 1.0 | backend/template.yaml | Health 200 locally and deployed |
| B0-T4 | Seed script (synthetic households only) | P1 | SAM CLI | 1.0 | backend/template.yaml | Health 200 locally and deployed |
| B1-T1 | Pydantic models from contracts | P0 | B0 | 1.2 | backend/src/households.py | Contract examples pass validation; masked phone |
| B1-T2 | Consent fields mandatory on create | P0 | B0 | 1.2 | backend/src/households.py | Contract examples pass validation; masked phone |
| B1-T3 | Mask phone in responses | P0 | B0 | 1.2 | backend/src/households.py | Contract examples pass validation; masked phone |
| B1-T4 | Write AUDIT items | P1 | B0 | 1.2 | backend/src/households.py | Contract examples pass validation; masked phone |
| B2-T1 | State machine in code | P0 | B1 | 1.7 | backend/src/checkins.py | Illegal transitions rejected 409 |
| B2-T2 | Scheduler schedule per household or ward-batch Lambda | P0 | B1 | 1.7 | backend/src/checkins.py | Illegal transitions rejected 409 |
| B2-T3 | attempts counter; after 3 -> flags no_response to parser path | P0 | B1 | 1.7 | backend/src/checkins.py | Illegal transitions rejected 409 |
| B3-T1 | Validate parser JSON with jsonschema; invalid -> status UNKNOWN (TP-004 via extraction_status=failed) | P0 | B2 | 1.5 | backend/src/responses.py | 31 gold cases through API give expected statuses |
| B3-T2 | Import khidki_rules from Lambda layer | P0 | B2 | 1.5 | backend/src/responses.py | 31 gold cases through API give expected statuses |
| B3-T3 | Persist matched_rule_ids + evidence | P0 | B2 | 1.5 | backend/src/responses.py | 31 gold cases through API give expected statuses |
| B3-T4 | Never write status from parser output | P1 | B2 | 1.5 | backend/src/responses.py | 31 gold cases through API give expected statuses |
| B4-T1 | Escalation levels: URGENT->ASHA+neighbour(if consented); UNKNOWN/UNREACHABLE->dashboard follow-up | P0 | B3 | 1.2 | backend/src/escalations.py | No contact when consent false; no duplicate sends |
| B4-T2 | Check consent flags first | P0 | B3 | 1.2 | backend/src/escalations.py | No contact when consent false; no duplicate sends |
| B4-T3 | Outbox idempotency key | P0 | B3 | 1.2 | backend/src/escalations.py | No contact when consent false; no duplicate sends |
| B4-T4 | Message text from approved templates only; no medical advice text | P1 | B3 | 1.2 | backend/src/escalations.py | No contact when consent false; no duplicate sends |
| B5-T1 | GSI1 queries per ward/date | P0 | B4 | 1.7 | backend/src/dashboard.py | Matches contract examples byte-for-key |
| B5-T2 | Cold-wave ingest Lambda (manual admin POST is the MVP fallback; feed unverified) | P0 | B4 | 1.7 | backend/src/dashboard.py | Matches contract examples byte-for-key |
| B5-T3 | GET /rules reads registry JSON | P0 | B4 | 1.7 | backend/src/dashboard.py | Matches contract examples byte-for-key |
| B6-T1 | CloudWatch alarms + metric filters | P1 | B5 | 1.5 | backend/tests/ | All P0 API tests pass |
| B6-T2 | Auth negative tests | P1 | B5 | 1.5 | backend/tests/ | All P0 API tests pass |
| B6-T3 | Timeouts/retries | P1 | B5 | 1.5 | backend/tests/ | All P0 API tests pass |
| B6-T4 | Deploy + smoke test | P1 | B5 | 1.5 | backend/tests/ | All P0 API tests pass |

## Backend rules
Never compute or override status. Parser output never writes status. Failed schema validation => extraction_status=failed => rules return UNKNOWN. Check consent before any notification. Audit every write.
```python
# skeleton: backend/src/responses.py
from khidki_rules import evaluate
def handle(event):
    parsed = call_parser(transcript)          # Dev4
    validate(parsed)                          # jsonschema; on error set extraction_status='failed'
    assessment = evaluate(parsed)             # ONLY source of status
    persist(assessment); maybe_escalate(assessment)
```