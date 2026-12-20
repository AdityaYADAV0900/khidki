# Rule registry and source verification (Dev4 owns)
## Types (keep separate)
1. **Triage policy rules (TP-*)**: routing logic - *when to involve a human*. Team policy; informed by sources below; clinician/local-official review needed before real use. They never produce medical advice.
2. **Advice rules (ADV-*)**: exact permitted advice text. NONE active. `advice_status` is `NO_APPROVED_RULE` until a row is `APPROVED` with URL, date, excerpt, population and reviewer.
3. **Emergency rules (EMG-*)**: emergency instruction text (e.g. emergency number). Behind flag `EMERGENCY_TEXT_ENABLED=false` until approved.
4. **Education/context (EDU-*)**: epidemiology (e.g. AIIMS series) - context for README/video only, never shown as a rule.
5. **Unsupported/unverified claims**: folk beliefs (water bowl absorbs gas, onion, open window = safe), any dosage/medication, any ppm threshold - NEVER answered; blocker returns NO_APPROVED_RULE.

## Triage rules (precedence TP-001 > TP-003 > TP-002 > TP-005 > TP-004/TP-006 > TP-007/TP-008; default UNKNOWN; ventilation never lowers a status)
| ID | Title | Condition | Outcome | Review |
|---|---|---|---|---|
| TP-001 | Active symptoms reported | symptoms_reported == true | URGENT_FOLLOWUP | TEAM_POLICY_PENDING_CLINICIAN |
| TP-003 | Indoor combustion with vulnerable occupants | combustion_source in COMB and indoor_use == true and occupants_at_risk == true | URGENT_FOLLOWUP | TEAM_POLICY_PENDING_CLINICIAN |
| TP-002 | Indoor combustion reported | combustion_source in COMB and indoor_use == true | RISK_REPORTED | TEAM_POLICY_PENDING_CLINICIAN |
| TP-005 | No response / call unreached | 'no_response' in flags | UNREACHABLE | TEAM_POLICY_PENDING_CLINICIAN |
| TP-004 | Explicitly outdoor combustion, no symptoms | complete and symptoms_reported == false and combustion_source in COMB and indoor_use == false | NO_HAZARD_REPORTED | TEAM_POLICY_PENDING_CLINICIAN |
| TP-006 | No combustion / electric heater, no symptoms | complete and symptoms_reported == false and combustion_source in {none, electric_heater} | NO_HAZARD_REPORTED | TEAM_POLICY_PENDING_CLINICIAN |
| TP-007 | Contradictory or unintelligible report | 'contradiction' in flags or 'unintelligible' in flags | UNKNOWN | TEAM_POLICY_PENDING_CLINICIAN |
| TP-008 | Incomplete / ambiguous facts fallback | default when no higher rule applies | UNKNOWN | TEAM_POLICY_PENDING_CLINICIAN |
## Advice / emergency / education candidates (all PENDING)
| ID | Title | Candidate source + excerpt (from Sessions 2-3; RE-FETCH before approval) | Status |
|---|---|---|---|
| ADV-001 | Avoid indoor coal/biomass burning in closed spaces | NDMA / Punjab Revenue Cold Wave 2023-24 advisory + Delhi DGHS (NPCCHH) phii.pdf (re-fetch required) | PENDING |
| ADV-002 | CO symptoms & fresh air guidance | HSE Ireland CO page (reviewed 2024-09-20; non-Indian source -> needs Indian clinician adaptation) | PENDING |
| EMG-001 | Emergency helpline 112 instruction | MHA ERSS page (mha.gov.in/en/commoncontent/emergency-response-support-system-erss): 112 | PENDING |
| EDU-001 | Winter CO epidemiology context (context only) | Kumar R et al., J Family Med Prim Care 2024;13(8):3106-10 (AIIMS 56 cases, 53 winter) — NOT a medical rule | CONTEXT_ONLY |
## Approval workflow (do this, in order)
1. Re-open each source URL; record retrieved-on date, exact excerpt, publisher, population/applicability, and whether Indian/authoritative (AIIMS, MoHFW, NDMA, SDMA, WHO, official fire/emergency).
2. Reject secondary news as a rule source. Single-institution studies = context only.
3. A named human reviewer (team lead or invited clinician/official) sets `review_status=APPROVED` + `reviewed_by` + `reviewed_on` in `ai/registry/rules.json`; the engine then (and only then) may return that text via `get_advice()`.
4. Add a test fixture proving the approved text is returned verbatim and nothing else is.
5. Never convert an uncertain statement into a rule; if in doubt leave PENDING and say so in the demo.
