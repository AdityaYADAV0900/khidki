# Canonical contracts v1.0 (single source of truth - change only via Dev1)
## Enums
status: ['NO_HAZARD_REPORTED', 'RISK_REPORTED', 'URGENT_FOLLOWUP', 'UNKNOWN', 'UNREACHABLE']; advice_status: ['APPROVED_ADVICE', 'NO_APPROVED_RULE']; combustion_source: ['coal_brazier', 'wood_fire', 'charcoal', 'other_combustion', 'electric_heater', 'none', 'unknown']; roles: ward_admin|asha|neighbour|viewer; check-in state: SCHEDULED|IN_PROGRESS|COMPLETED|NO_RESPONSE
## REST endpoints (prefix /api/v1, JSON, UTC+05:30 ISO timestamps)
| Method | Path | Auth | Owner | Purpose |
|---|---|---|---|---|
| POST | `/api/v1/households` | Cognito JWT (ward_admin) | Dev3 | Create household (synthetic in demo) |
| GET | `/api/v1/households?ward_id=&q=&status=` | Cognito JWT | Dev3 | List/search households |
| GET | `/api/v1/households/{id}` | Cognito JWT | Dev3 | Household detail + latest assessment |
| POST | `/api/v1/checkins` | Cognito JWT or scheduler IAM | Dev3 | Create/start check-in session |
| GET | `/api/v1/checkins/{id}` | Cognito JWT | Dev3 | Check-in with turns + assessment |
| POST | `/api/v1/checkins/{id}/responses` | Cognito JWT / call adapter | Dev3 | Submit transcript (or audio key); backend calls parser then rules |
| POST | `/api/v1/risk-assessments` | Internal/JWT | Dev3 (calls Dev4 lib) | Evaluate a ParsedResponse -> RiskAssessment |
| GET | `/api/v1/dashboard/summary?ward_id=` | Cognito JWT | Dev3 | Counts per status for tonight |
| GET | `/api/v1/dashboard/households-at-risk?ward_id=` | Cognito JWT | Dev3 | Tonight's follow-up list (URGENT, RISK, UNKNOWN, UNREACHABLE) |
| GET | `/api/v1/escalations?status=` | Cognito JWT | Dev3 | Escalation list |
| POST | `/api/v1/escalations/{id}/ack` | Cognito JWT (responder) | Dev3 | Responder acknowledges / closes |
| POST | `/api/v1/weather-alerts` | Scheduler IAM / admin | Dev3 | Ingest cold-wave alert (manual fallback if feed down) |
| GET | `/api/v1/rules` | Cognito JWT | Dev3 (reads Dev4 registry) | Rule registry incl. review status |
Errors: 400 validation_error | 401 unauthenticated | 403 forbidden | 404 not_found | 409 conflict | 422 unparseable_response | 500 internal. Body: {"error":{"code":str,"message":str,"request_id":str}}
## ParsedResponse (Dev4 -> Dev3). Extraction only; MUST NOT contain status.
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ParsedResponse v1.0",
  "type": "object",
  "required": [
    "household_id",
    "combustion_source",
    "indoor_use",
    "ventilation_reported",
    "occupants_at_risk",
    "symptoms_reported",
    "confidence",
    "uncertain_fields",
    "extraction_status",
    "flags"
  ],
  "properties": {
    "household_id": {
      "type": "string"
    },
    "combustion_source": {
      "enum": [
        "coal_brazier",
        "wood_fire",
        "charcoal",
        "other_combustion",
        "electric_heater",
        "none",
        "unknown"
      ]
    },
    "indoor_use": {
      "type": [
        "boolean",
        "null"
      ]
    },
    "ventilation_reported": {
      "enum": [
        "open",
        "closed",
        "unknown"
      ]
    },
    "occupants_at_risk": {
      "type": [
        "boolean",
        "null"
      ]
    },
    "symptoms_reported": {
      "type": [
        "boolean",
        "null"
      ]
    },
    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1
    },
    "uncertain_fields": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "extraction_status": {
      "enum": [
        "complete",
        "partial",
        "failed"
      ]
    },
    "flags": {
      "type": "array",
      "items": {
        "enum": [
          "contradiction",
          "unsupported_request",
          "myth_belief",
          "no_response",
          "unintelligible",
          "dialect"
        ]
      }
    },
    "transcript": {
      "type": "string"
    }
  }
}
```
Example: `{"household_id":"DEMO-001","combustion_source":"coal_brazier","indoor_use":true,"ventilation_reported":"closed","occupants_at_risk":true,"symptoms_reported":false,"confidence":0.94,"uncertain_fields":[],"extraction_status":"complete","flags":[]}`
(Example values are fixture data, NOT medical logic.)
## RiskAssessment (output of khidki_rules.evaluate, persisted by Dev3, shown by Dev2)
```json
{
  "assessment_id": "ASM-0001",
  "household_id": "DEMO-001",
  "checkin_id": "CHK-0001",
  "status": "URGENT_FOLLOWUP",
  "matched_rule_ids": [
    "TP-003"
  ],
  "advice_status": "NO_APPROVED_RULE",
  "advice_text": null,
  "rule_set_version": "triage-1.0",
  "evidence": {
    "indoor_use": true,
    "occupants_at_risk": true
  },
  "disclaimer": "Self-reported check-in only. Not a CO measurement, diagnosis or safety guarantee.",
  "created_at": "2026-12-17T21:30:00+05:30"
}
```
## Library call (Dev3 -> Dev4, in-process Lambda layer): `from khidki_rules import evaluate; evaluate(parsed_dict) -> dict` (same shape minus ids/timestamps)
## DynamoDB single table `khidki-main` (GSI1: GSI1PK=WARD#<id>, GSI1SK=TONIGHT#<date>#<status>)
| PK | SK | Attributes |
|---|---|---|
| `HOUSEHOLD#<id>` | `META` | ward_id, display_name, phone_masked, consent{call,neighbour,asha}, language, bedtime_local, created_at |
| `HOUSEHOLD#<id>` | `CHECKIN#<ts>#<id>` | status, attempts, started_at, ended_at, transcript, parsed{...} |
| `HOUSEHOLD#<id>` | `ASSESS#<ts>` | assessment (RiskAssessment v1.0) |
| `WARD#<id>` | `TONIGHT#<date>#<household>` | status, matched_rule_ids (GSI1: ward+date+status) |
| `ESC#<id>` | `META` | household_id, level, status, assigned_to, created_at, acked_at |
| `USER#<id>` | `META` | role(ward_admin|asha|neighbour|viewer), ward_ids, contact_masked |
| `NOTIF#<id>` | `META` | escalation_id, channel(email|sms_simulated|outbox), status, payload_ref |
| `AUDIT#<date>` | `<ts>#<uuid>` | actor, action, entity, rule_ids, detail (append-only) |
| `ALERT#<date>` | `META` | source, severity, regions, valid_from, valid_to, manual(bool) |
## Rule registry - triage policy (precedence: TP-001 > TP-003 > TP-002 > TP-005 > TP-004/TP-006 > TP-007/TP-008 ; default (nothing matches) = UNKNOWN. Ventilation value NEVER lowers a status.)
| ID | Title | Condition | Outcome | Source | Review |
|---|---|---|---|---|---|
| TP-001 | Symptoms reported | symptoms_reported == true | URGENT_FOLLOWUP | Team routing policy (symptom -> human/emergency escalation); S3 HSE IE, S4 MHA ERSS 112 | PENDING_CLINICIAN_REVIEW |
| TP-002 | Indoor combustion reported | combustion_source in {coal_brazier,wood_fire,charcoal,other_combustion} AND indoor_use == true | RISK_REPORTED | S1 Punjab cold-wave advisory (NDMA); S2 Delhi DGHS | PENDING_CLINICIAN_REVIEW |
| TP-003 | Indoor combustion with children/elderly | TP-002 condition AND occupants_at_risk == true | URGENT_FOLLOWUP | Team routing policy; S1,S2 | PENDING_CLINICIAN_REVIEW |
| TP-004 | Missing/uncertain critical field | any of combustion_source, indoor_use, symptoms_reported is unknown/null/uncertain, or extraction_status != complete | UNKNOWN | Fail-safe design principle (no source needed; never yields safe) | APPROVED_INTERNAL |
| TP-005 | No response | flags has no_response after configured attempts | UNREACHABLE | Fail-safe design principle | APPROVED_INTERNAL |
| TP-006 | Contradiction | flags has contradiction (contradicted fields are nulled; symptom mention always -> true) | UNKNOWN (unless TP-001/002/003 fire) | Fail-safe design principle | APPROVED_INTERNAL |
| TP-007 | No combustion reported | combustion_source in {none,electric_heater} AND symptoms_reported == false AND complete | NO_HAZARD_REPORTED | Fail-safe; wording must say 'no hazard reported' | PENDING_CLINICIAN_REVIEW |
| TP-008 | Combustion reported outdoors only | combustion source present AND indoor_use == false AND symptoms_reported == false AND complete | NO_HAZARD_REPORTED | Fail-safe; wording must say 'no hazard reported' | PENDING_CLINICIAN_REVIEW |
## Advice / emergency / education registry (all unapproved -> advice_status NO_APPROVED_RULE)
| ID | Title | Source excerpt | Review |
|---|---|---|---|
| ADV-001 | Do not burn coal indoors in closed spaces | Punjab Cold Wave 2023-24 advisory on revenue.punjab.gov.in citing NDMA: 'Do not burn coal indoors for generating heat - closed spaces could be dangerous' | PENDING (verify URL+date again) |
| ADV-002 | Prevent CO poisoning: no fires in closed rooms | Delhi DGHS (dgehs.delhi.gov.in .../phii.pdf): 'Do not burn candles, woods, etc. in closed, unventilated rooms and prevent carbon monoxide (CO) poisoning.' (undated) | PENDING |
| EMG-001 | Emergency number | MHA ERSS page: 112. HSE Ireland (non-Indian, 20/09/2024): call emergency if poisoning/unconscious/breathing difficulty -> needs Indian-source/clinician review | PENDING |
| EDU-001 | Epidemiological context | Kumar R et al., J Family Med Prim Care 2024;13(8):3106-10: 56 CO victims, 53 in winter; single-institution mortuary series -> context only, NOT a rule | CONTEXT_ONLY |
## Unverified / do-not-assert list
- Saran (Bihar) incident 27 Dec 2025: PTI/newsdrum reports 4 dead incl 3 children; SSP said lack of oxygen from fire in closed room; CO NOT confirmed -> say 'reported, cause not confirmed as CO'
- Amazon Connect India outbound: re:Post says NOT supported (DID/toll-free inbound only) -> re-verify Day 1
- Polly Hindi neural voice Kajal region availability (ap-south-1) -> verify Day 1
- Indian SMS/DLT + SNS SMS to India -> NOT verified; SMS is SIMULATED in MVP
- Bedrock/LLM model access & region -> NOT verified; parser has PARSER_BACKEND=bedrock|mock
