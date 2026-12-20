# -*- coding: utf-8 -*-
"""Deterministic triage rule engine for Project Khidki (reference implementation).

Precedence: TP-001 > TP-003 > TP-002 > TP-005 > TP-004/TP-006 > TP-007/TP-008, default UNKNOWN.
Ventilation NEVER lowers a triage status. Advice is ALWAYS blocked unless an approved registry rule exists.
"""

RULE_SET_VERSION = "1.0.0"

COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}
NONC = {"none", "electric_heater"}

DISCLAIMER_NO_HAZARD = (
    "यह केवल आपके बताए अनुसार की गई जाँच है, इससे घर के सुरक्षित होने की पुष्टि नहीं होती। "
    "Khidki does not detect CO, diagnose, or guarantee safety."
)


def evaluate(parsed: dict) -> dict:
    """Map a ParsedResponse dict deterministically to a RiskAssessment-core dict."""
    hid = parsed.get("household_id", "UNKNOWN")
    src = parsed.get("combustion_source", "unknown")
    ind = parsed.get("indoor_use")
    occ = parsed.get("occupants_at_risk")
    sym = parsed.get("symptoms_reported")
    flags = set(parsed.get("flags") or [])
    ext_status = parsed.get("extraction_status", "partial")

    matched = []
    if sym is True:
        matched.append("TP-001")
    if src in COMB and ind is True:
        if occ is True:
            matched.append("TP-003")
        else:
            matched.append("TP-002")

    if matched:
        status = "URGENT_FOLLOWUP" if ("TP-001" in matched or "TP-003" in matched) else "RISK_REPORTED"
    elif "no_response" in flags:
        status = "UNREACHABLE"
        matched = ["TP-005"]
    elif ext_status == "complete" and sym is False and src in COMB and ind is False:
        status = "NO_HAZARD_REPORTED"
        matched = ["TP-004"]
    elif ext_status == "complete" and sym is False and src in NONC and ind is not None:
        status = "NO_HAZARD_REPORTED"
        matched = ["TP-006"]
    elif "contradiction" in flags or "unintelligible" in flags:
        status = "UNKNOWN"
        matched = ["TP-007"]
    else:
        status = "UNKNOWN"
        matched = ["TP-008"]

    return {
        "household_id": hid,
        "status": status,
        "matched_rule_ids": matched,
        "advice_status": "NO_APPROVED_RULE",
        "advice_text": None,
        "rule_set_version": RULE_SET_VERSION,
        "evidence": {
            "combustion_source": src,
            "indoor_use": ind,
            "ventilation_reported": parsed.get("ventilation_reported", "unknown"),
            "occupants_at_risk": occ,
            "symptoms_reported": sym,
            "extraction_status": ext_status,
            "flags": sorted(flags),
        },
        "disclaimer": DISCLAIMER_NO_HAZARD if status == "NO_HAZARD_REPORTED" else None,
    }
