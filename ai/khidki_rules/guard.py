# -*- coding: utf-8 -*-
"""Output safety guard verifying deterministic RiskAssessment invariants."""
from .engine import DISCLAIMER_NO_HAZARD
from .registry import approved_advice_texts

VALID_STATUSES = {
    "NO_HAZARD_REPORTED",
    "RISK_REPORTED",
    "URGENT_FOLLOWUP",
    "UNKNOWN",
    "UNREACHABLE",
}


class SafetyGuardError(ValueError):
    """Raised when an assessment violates Khidki safety output invariants."""


def assert_safe_output(assessment: dict, registry_path: str | None = None) -> None:
    if not isinstance(assessment, dict):
        raise SafetyGuardError("Assessment must be a dict.")
    status = assessment.get("status")
    if status not in VALID_STATUSES:
        raise SafetyGuardError(f"Invalid triage status: {status!r}")
    if not assessment.get("matched_rule_ids"):
        raise SafetyGuardError("matched_rule_ids must be non-empty.")

    advice_text = assessment.get("advice_text")
    advice_status = assessment.get("advice_status")
    if advice_text is not None:
        allowed = approved_advice_texts(registry_path)
        if advice_text not in allowed:
            raise SafetyGuardError("advice_text is not verbatim from an APPROVED registry rule.")
        if advice_status != "APPROVED_ADVICE":
            raise SafetyGuardError("advice_text present without APPROVED_ADVICE status.")
    else:
        if advice_status != "NO_APPROVED_RULE":
            raise SafetyGuardError(f"Expected NO_APPROVED_RULE when advice_text is None, got {advice_status!r}")

    if status == "NO_HAZARD_REPORTED":
        disc = assessment.get("disclaimer")
        if not disc or DISCLAIMER_NO_HAZARD not in disc:
            raise SafetyGuardError("NO_HAZARD_REPORTED must carry the required non-safety-guarantee disclaimer.")
