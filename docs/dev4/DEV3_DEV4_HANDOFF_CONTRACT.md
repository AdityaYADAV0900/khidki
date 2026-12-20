# Dev3 <-> Dev4 handoff contract (v1.0, frozen; changes only via Dev1)
## 1. In-process library (Dev3 imports from Lambda layer `khidki_rules`)
```python
from khidki_rules import evaluate            # ParsedResponse dict -> RiskAssessment-core dict
core = evaluate(parsed)   # keys: household_id, status, matched_rule_ids, advice_status, advice_text, rule_set_version, evidence, disclaimer
```
Dev3 adds: assessment_id, checkin_id, created_at, persists, writes audit event. Dev3 must NOT compute or modify `status`, `matched_rule_ids`, `advice_*`.
Optional guard (recommended): `from khidki_rules.guard import assert_safe_output; assert_safe_output(core)` - on exception Dev3 stores status UNKNOWN + audit `guard_failure` (never a safe status).
## 2. Parser Lambda `khidki-parser` (Dev4)
Invoke payload: `{"household_id":"DEMO-001","transcript":"...","turns":[{"prompt_id":"Q2","text":"..."}],"asr_confidence":0.87}` (turns and asr_confidence optional)
Response (ParsedResponse v1.0): `{"household_id","combustion_source","indoor_use","ventilation_reported","occupants_at_risk","symptoms_reported","confidence","uncertain_fields","extraction_status","flags","transcript"}` - **never** contains status/risk/advice. Never throws: failures return `extraction_status:"failed"`.
Timeout budget: parser <= 30s (bedrock p95 target < 5s; mock < 50ms). Dev3 timeout on invoke = 35s; on timeout/exception Dev3 stores UNKNOWN + audit `parser_unavailable`.
## 3. Voice Lambda `khidki-voice` (Dev4)
`{"action":"synthesize","prompt_id":"Q1"}` -> `{"audio_key":"audio/prompts/Q1.mp3"}` ; `{"action":"start_transcription","s3_uri":"s3://..."}` -> `{"job_name":"khidki-ab12cd34"}` ; `{"action":"get_transcription","job_name":"..."}` -> `{"state":"IN_PROGRESS|COMPLETED|FAILED","text":"...","asr_confidence":0.9}`. Unknown action -> `{"error":"unknown_action"}`.
## 4. Mock first (Day 1 for Dev3)
`samples/mock_parser_response.json` + the 539-item dataset gold objects are valid parser outputs; Dev3 can build against them before V2 finishes. Dev4 publishes the real `khidki_rules` layer by **Day 2 noon** (V4) and parser Lambda by **Day 2 evening** (V2+V3 merged).
## 5. Verification by receiver
Dev3: run 6 payloads (U01 U05 U21 U23 U27 U31 gold objects) through `evaluate` -> statuses must be URGENT_FOLLOWUP, NO_HAZARD_REPORTED, URGENT_FOLLOWUP, UNKNOWN, UNREACHABLE, URGENT_FOLLOWUP.
