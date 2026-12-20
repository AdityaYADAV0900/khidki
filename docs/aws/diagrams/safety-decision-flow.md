# Diagram 4 — Deterministic Safety Decision Flowchart

> **Status:** Planned Architecture (Not Yet Deployed). Enforces strict 4-tier safety precedence, message verifier blocking, and independent emergency-help access.

```mermaid
flowchart TD
    UI["Frontend UI Always Renders Static Emergency Help Card (Independent of AI, Transcribe & SNS)"]
    In["ParsedExtraction JSON or Fallback on AI / ASR Failure"] --> P1{"1. Emergency / CO Symptom Evidence? (symptoms_reported == true)"}

    P1 -->|"Yes (Overrides missing/unknown env fields)"| T1["EMERGENCY_PATHWAY (emergency_flag = true)"]
    P1 -->|"No / Unknown"| P2{"2. Confirmed Indoor Coal / Angithi? (combustion_source in COMB AND indoor_use == true)"}

    P2 -->|"Yes (Regardless of open window or unknown ventilation)"| T2["HIGH_RISK (emergency_flag = false)"]
    P2 -->|"No / Unknown"| P3{"3. Complete Explicit Negative Evidence? (complete AND symptoms=false AND no indoor combustion AND no contradiction/unintelligible/no_response)"}

    P3 -->|"No (Any missing, null, unknown, failed, or contradictory evidence)"| T3["NEEDS_CLARIFICATION_CAUTION"]
    P3 -->|"Yes (Explicitly sufficient negative evidence)"| T4["LOW_REPORTED_RISK_UNVERIFIED + Non-Detector Disclaimer"]

    T1 --> Verifier{"Message Verifier: Rule Review Status == APPROVED?"}
    T2 --> Verifier
    T3 --> Verifier
    T4 --> Verifier

    Verifier -->|"APPROVED (With Official Citation)"| OutApproved["Return Approved safety_message_text + Static emergency_help + Disclaimer"]
    Verifier -->|"PENDING_REVIEW or BLOCKED"| OutBlocked["Block Free-Form Advice (safety_message_text = null) + Static emergency_help + Disclaimer"]

    T1 --> Esc["Persist ASSESSED + DISPATCH_PENDING -> Conditional SNS Lock -> DISPATCH_ATTEMPTED / FAILED / UNKNOWN"]
    T2 --> Esc

    style T1 fill:#fee2e2,stroke:#dc2626,stroke-width:2px
    style T2 fill:#ffedd5,stroke:#ea580c,stroke-width:2px
    style T3 fill:#fef9c3,stroke:#ca8a04,stroke-width:2px
    style T4 fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style OutBlocked fill:#f3e8ff,stroke:#7e22ce,stroke-width:2px
    style UI fill:#dcfce7,stroke:#16a34a,stroke-width:2px
```
