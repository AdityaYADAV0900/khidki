# Phase-wise execution plan - Developer 3 - Backend, Database & Serverless (AWS) Engineer
| Day | Dev1 | Dev2 | Dev3 | Dev4 | Evening checkpoint |
|---|---|---|---|---|---|
| 1 | P0,P1,P2 | F0,F1 | B0,B1 | V0,V1,V2 | CP1: skeletons run vs mocks; contracts frozen |
| 2 | P3 (CP2) | F2,F3,F4 | B2,B3 | V3,V4,V5 | CP2: backend imports khidki_rules; dashboard on mock+real |
| 3 | P4,P5 | F5 | B4,B5 | V6 | CP3: full SIMULATED check-in E2E on AWS |
| 4 | P6 | F6 | B6 | V7 | CP4: freeze noon; 2 clean E2E runs; video; submit |
Reserve >=25% of each day for integration/deploy/bugs (hours in phases are coding estimates ~5-6h/day/dev).

## Phase B0 - SAM skeleton + DynamoDB table  (Day 1, ~4h)
**Objective:** SAM stack with HTTP API, one Lambda 'health', DynamoDB table + GSI1, Cognito pool.  
**Why necessary:** Foundation for everything.
**Prerequisites / START condition:** SAM CLI; Dev1 P2 template. Start only when all are true.
**Tasks (in order):**
1. Create backend/template.yaml (or nested)
2. Table `khidki-main` PK/SK + GSI1
3. `GET /api/v1/health` Lambda
4. Seed script (synthetic households only)
**Files to create/modify:** `backend/template.yaml`, `backend/src/health.py`, `scripts/seed.py`
**Dependencies on others:** Dev1 P1
**Testing procedure:** `sam local start-api` + curl health -> 200
**PASS condition:** Health 200 locally and deployed. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** Docker not running for sam local -> start Docker
**Handover:** open PR `feature/b-b0` -> Dev1 reviews; after merge, notify receiving dev (Dev1 P1) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B1 - Households & users APIs  (Day 1, ~5h)
**Objective:** Implement POST/GET households, user/responder records, validation, audit events.  
**Why necessary:** Dashboard needs data.
**Prerequisites / START condition:** B0. Start only when all are true.
**Tasks (in order):**
1. Pydantic models from contracts
2. Consent fields mandatory on create
3. Mask phone in responses
4. Write AUDIT items
**Files to create/modify:** `backend/src/households.py`, `backend/tests/test_households.py`
**Dependencies on others:** Dev1 contracts
**Testing procedure:** pytest + moto
**PASS condition:** Contract examples pass validation; masked phone. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** DynamoDB reserved words -> ExpressionAttributeNames
**Handover:** open PR `feature/b-b1` -> Dev1 reviews; after merge, notify receiving dev (Dev1 contracts) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B2 - Check-in sessions & scheduler  (Day 2, ~5h)
**Objective:** POST /checkins, session state machine (SCHEDULED->IN_PROGRESS->COMPLETED|NO_RESPONSE), EventBridge Scheduler creating sessions at bedtime, retry up to 3 attempts.  
**Why necessary:** Core workflow trigger.
**Prerequisites / START condition:** B1. Start only when all are true.
**Tasks (in order):**
1. State machine in code
2. Scheduler schedule per household or ward-batch Lambda
3. attempts counter; after 3 -> flags no_response to parser path
**Files to create/modify:** `backend/src/checkins.py`, `backend/src/scheduler_handler.py`
**Dependencies on others:** Dev4 V1 schema
**Testing procedure:** pytest state transitions
**PASS condition:** Illegal transitions rejected 409. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** Scheduler role missing invoke permission
**Handover:** open PR `feature/b-b2` -> Dev1 reviews; after merge, notify receiving dev (Dev4 V1 schema) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B3 - Responses -> parser -> rules orchestration  (Day 2, ~6h)
**Objective:** POST /checkins/{id}/responses: store transcript, call parser (Dev4 Lambda or mock), validate against ParsedResponse schema, call khidki_rules.evaluate(), persist RiskAssessment, update TONIGHT item.  
**Why necessary:** The integration heart: LLM never decides status.
**Prerequisites / START condition:** B2; Dev4 V2 + V4 (or mock). Start only when all are true.
**Tasks (in order):**
1. Validate parser JSON with jsonschema; invalid -> status UNKNOWN (TP-004 via extraction_status=failed)
2. Import khidki_rules from Lambda layer
3. Persist matched_rule_ids + evidence
4. Never write status from parser output
**Files to create/modify:** `backend/src/responses.py`, `backend/layers/khidki_rules/`
**Dependencies on others:** Dev4 V2/V4
**Testing procedure:** pytest with mock parser: U01,U05,U23,U27
**PASS condition:** 31 gold cases through API give expected statuses. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** Layer import path -> python/ folder structure
**Handover:** open PR `feature/b-b3` -> Dev1 reviews; after merge, notify receiving dev (Dev4 V2/V4) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B4 - Escalation & notification outbox  (Day 3, ~5h)
**Objective:** Create escalations for URGENT_FOLLOWUP (and UNREACHABLE after attempts), outbox records, SNS email, SMS marked SIMULATED, consent check before any contact.  
**Why necessary:** Human intervention step.
**Prerequisites / START condition:** B3. Start only when all are true.
**Tasks (in order):**
1. Escalation levels: URGENT->ASHA+neighbour(if consented); UNKNOWN/UNREACHABLE->dashboard follow-up
2. Check consent flags first
3. Outbox idempotency key
4. Message text from approved templates only; no medical advice text
**Files to create/modify:** `backend/src/escalations.py`, `backend/src/notify.py`
**Dependencies on others:** Dev1 SNS topic
**Testing procedure:** pytest; SNS email to team-owned address only
**PASS condition:** No contact when consent false; no duplicate sends. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** SNS sandbox/unverified email -> verify identity
**Handover:** open PR `feature/b-b4` -> Dev1 reviews; after merge, notify receiving dev (Dev1 SNS topic) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B5 - Dashboard APIs + weather alerts + rules endpoint  (Day 3, ~5h)
**Objective:** summary, households-at-risk, escalations list/ack, weather-alerts POST with manual fallback, GET /rules.  
**Why necessary:** Frontend data.
**Prerequisites / START condition:** B4. Start only when all are true.
**Tasks (in order):**
1. GSI1 queries per ward/date
2. Cold-wave ingest Lambda (manual admin POST is the MVP fallback; feed unverified)
3. GET /rules reads registry JSON
**Files to create/modify:** `backend/src/dashboard.py`, `backend/src/weather.py`
**Dependencies on others:** Dev2 F3
**Testing procedure:** API tests; frontend smoke
**PASS condition:** Matches contract examples byte-for-key. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** Query returns partial -> pagination LastEvaluatedKey
**Handover:** open PR `feature/b-b5` -> Dev1 reviews; after merge, notify receiving dev (Dev2 F3) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.

## Phase B6 - Hardening, tests, CloudWatch & deploy  (Day 4, ~6h)
**Objective:** Structured logs, alarms (failed check-ins, notification errors), 403/401 tests, deploy to prod stage.  
**Why necessary:** Reliability + monitoring criteria.
**Prerequisites / START condition:** B5. Start only when all are true.
**Tasks (in order):**
1. CloudWatch alarms + metric filters
2. Auth negative tests
3. Timeouts/retries
4. Deploy + smoke test
**Files to create/modify:** `backend/tests/`, `docs/monitoring.md`
**Dependencies on others:** Dev1 P5
**Testing procedure:** `pytest -q` all green; smoke script
**PASS condition:** All P0 API tests pass. Code written is NOT enough - the test must pass and evidence captured.
**BLOCKED condition:** a prerequisite is missing for >30 min, a contract conflict is found, or a test fails twice after fixes -> post in team chat with phase ID + error + what was tried; Dev1 decides within 1h. Do not edit contracts yourself.
**Common failures:** Throttling -> reserved concurrency not needed at demo scale
**Handover:** open PR `feature/b-b6` -> Dev1 reviews; after merge, notify receiving dev (Dev1 P5) with branch + test evidence.
**Gate before next phase:** PASS recorded in COMPLETION_CHECKLIST.md and PR merged.
