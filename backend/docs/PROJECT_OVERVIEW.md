# Project Khidki (Angithi Alert) - Overview (contracts v1.0)
**Khidki** = "window" (Hindi). Tagline (provisional): "Ek Khidki, Ek Zindagi."
## Problem
Winter indoor burning of coal/wood in angithis in closed rooms is associated with CO poisoning. Evidence (context only, not a medical rule): Kumar R et al., J Family Med Prim Care 2024;13(8):3106-10 (AIIMS single-institution mortuary series, 56 CO victims, 53 in Nov-Feb, coal-burning vessels main source); Sikary et al. JFMPC 2017. A Dec 2025 Saran (Bihar) family death was REPORTED (PTI, 27 Dec 2025: 4 dead incl. 3 children; police cited lack of oxygen from fire in closed room) - CO NOT confirmed; treat as reported/unverified.
## Solution
Scheduled bedtime Hindi check-ins on cold-wave nights -> speech-to-text -> LLM extracts structured facts ONLY -> deterministic versioned rule engine assigns status -> human follow-up (ward dashboard, ASHA/neighbour with consent).
## Safety principles (non-negotiable)
1. LLM extracts; it never decides status, never gives advice. 2. Status comes only from khidki_rules.evaluate(). 3. Unknown/ambiguous/missing is NEVER safe. 4. No response => UNREACHABLE. 5. Open window never lowers status. 6. No medical advice without approved sourced rule -> NO_APPROVED_RULE. 7. Synthetic data only; no real calls/SMS. 8. Khidki does NOT detect carbon monoxide, does NOT diagnose poisoning, does NOT guarantee safety and does NOT replace emergency services (112). It records SELF-REPORTED conditions and coordinates human follow-up.
## Users
Ward admin / local official, ASHA worker (responder), authorised neighbour, households (voice). Demo uses synthetic households and fake numbers.
## Statuses
NO_HAZARD_REPORTED, RISK_REPORTED, URGENT_FOLLOWUP, UNKNOWN, UNREACHABLE (+ advice_status APPROVED_ADVICE, NO_APPROVED_RULE). Never display "safe" - display "No hazard reported (self-reported)".
## Team
Dev1 Lead/Architect/Integration; Dev2 Frontend; Dev3 Backend/AWS; Dev4 AI/Voice/Safety.
## Telephony decision (ADR-003)
Real PSTN outbound calling is NOT assumed. AWS re:Post/coverage docs indicate Amazon Connect in India: DID/toll-free inbound only, no national outbound (RE-VERIFY Day 1). MVP = SIMULATED CALL: real Polly + Transcribe + LLM + rules, PSTN leg simulated behind TelephonyAdapter (future: Exotel/Twilio/Connect). Every UI/video must say SIMULATED. SMS (DLT/SNS India) unverified -> SMS marked SIMULATED; email via SNS to team-owned address.
