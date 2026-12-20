# -*- coding: utf-8 -*-
"""Single authoritative deterministic SafetyAssessmentService wrapping canonical risk_engine."""
from __future__ import annotations

import os
import sys
from typing import Any

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from risk_engine import (  # noqa: E402
    DISCLAIMER_NO_HAZARD,
    RULE_SET_VERSION,
    assert_safe_output,
    block_advice,
    evaluate as legacy_evaluate,
)

CANONICAL_CLASSIFICATIONS = (
    "EMERGENCY_PATHWAY",
    "HIGH_RISK",
    "NEEDS_CLARIFICATION_CAUTION",
    "LOW_REPORTED_RISK_UNVERIFIED",
)

SOLID_COMBUSTION_SOURCES = frozenset({
    "coal_brazier",
    "wood_fire",
    "charcoal",
    "other_combustion",
})

NON_COMBUSTION_SOURCES = frozenset({
    "none",
    "electric_heater",
})

BLOCKING_FLAGS = frozenset({
    "contradiction",
    "unintelligible",
    "no_response",
    "extraction_exception",
    "schema_validation_failed",
    "empty_transcript",
    "invalid_model_output",
})

STATIC_EMERGENCY_HELP: dict[str, Any] = {
    "title": "Emergency Carbon Monoxide Guidance",
    "summary": (
        "If anyone feels dizzy, nauseous, confused, or has a headache near indoor heating, "
        "move everyone to fresh air immediately and seek emergency medical help."
    ),
    "india_emergency_number": "112",
    "ambulance_number": "108",
    "non_detector_disclaimer": (
        "Khidki is not a carbon monoxide detector and cannot verify that any home is safe."
    ),
}

NON_DETECTOR_DISCLAIMER = (
    "Self-reported check-in only. Not a CO measurement, medical diagnosis, or safety guarantee."
)


def classify_canonical(parsed: dict[str, Any]) -> tuple[str, list[str]]:
    """
    Evaluate canonical 4-tier classification precedence directly against ParsedExtraction.

    Strict order (never overridden by legacy labels or LLMs):
      1. EMERGENCY_PATHWAY            — symptoms_reported is True
      2. HIGH_RISK                    — confirmed indoor solid-fuel combustion (even if window open)
      3. NEEDS_CLARIFICATION_CAUTION  — missing, unknown, partial/failed, or contradictory evidence
      4. LOW_REPORTED_RISK_UNVERIFIED — explicit complete negative check only
    """
    matched_rules: list[str] = []
    if not isinstance(parsed, dict):
        return "NEEDS_CLARIFICATION_CAUTION", ["CANON-FAILSAFE-INVALID-INPUT"]

    symptoms = parsed.get("symptoms_reported")
    source = parsed.get("combustion_source")
    indoor = parsed.get("indoor_use")
    extraction_status = parsed.get("extraction_status")
    flags = {str(f).lower() for f in (parsed.get("flags") or [])}

    # 1. Emergency symptoms take absolute precedence over missing/unknown fields
    if symptoms is True:
        matched_rules.append("CANON-EMG-001")
        return "EMERGENCY_PATHWAY", matched_rules

    # 2. Confirmed indoor solid-fuel combustion — open window NEVER downgrades to safe
    if source in SOLID_COMBUSTION_SOURCES and indoor is True:
        matched_rules.append("CANON-HIGH-001")
        if parsed.get("ventilation_reported") == "open":
            matched_rules.append("CANON-HIGH-OPEN-WINDOW-RULE")
        return "HIGH_RISK", matched_rules

    # 3. Missing, unknown, partial, failed, or contradictory evidence -> caution
    has_blocking_flag = any(f in BLOCKING_FLAGS for f in flags)
    if (
        extraction_status != "complete"
        or has_blocking_flag
        or symptoms is None
        or source in (None, "unknown")
        or (source not in NON_COMBUSTION_SOURCES and indoor is None)
    ):
        matched_rules.append("CANON-CAUTION-001")
        return "NEEDS_CLARIFICATION_CAUTION", matched_rules

    # 4. LOW_REPORTED_RISK_UNVERIFIED permitted ONLY with complete explicit negative evidence
    if symptoms is False and (source in NON_COMBUSTION_SOURCES or indoor is False):
        matched_rules.append("CANON-LOW-UNVERIFIED-001")
        return "LOW_REPORTED_RISK_UNVERIFIED", matched_rules

    matched_rules.append("CANON-CAUTION-DEFAULT")
    return "NEEDS_CLARIFICATION_CAUTION", matched_rules


class SafetyAssessmentService:
    """Single authoritative deterministic safety assessment service."""

    def assess(
        self,
        parsed: dict[str, Any],
        *,
        approved_message: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Produce a canonical RiskAssessmentResult grounded in risk_engine.

        Canonical evidence precedence ALWAYS runs before any legacy khidki_rules mapping.
        """
        classification, canonical_rules = classify_canonical(parsed)

        # Invoke canonical risk_engine for legacy compatibility metadata & guard verification
        legacy_result: dict[str, Any] | None = None
        legacy_status = "UNKNOWN"
        legacy_rules: list[str] = []
        try:
            legacy_result = legacy_evaluate(parsed)
            assert_safe_output(legacy_result)
            legacy_status = str(legacy_result.get("status") or "UNKNOWN")
            legacy_rules = [str(r) for r in (legacy_result.get("matched_rules") or [])]
        except Exception:
            # Guard/engine failure must never downgrade emergency/high-risk evidence
            legacy_status = "UNKNOWN"
            if classification == "LOW_REPORTED_RISK_UNVERIFIED":
                classification = "NEEDS_CLARIFICATION_CAUTION"
                canonical_rules.append("CANON-FAILSAFE-ENGINE-ERROR")

        # Advice / safety message whitelist enforcement
        approval_status = "PENDING_REVIEW"
        safety_message_id: str | None = None
        safety_message_text: str | None = None
        source_references: list[str] = []
        if approved_message and approved_message.get("approval_status") == "APPROVED":
            txt = str(approved_message.get("text") or "").strip()
            refs = list(approved_message.get("source_references") or [])
            if txt and refs:
                approval_status = "APPROVED"
                safety_message_id = str(approved_message.get("id") or "")
                safety_message_text = txt
                source_references = [str(r) for r in refs]
        elif approved_message and approved_message.get("approval_status") == "BLOCKED":
            approval_status = "BLOCKED"

        return {
            "classification": classification,
            "emergency_flag": classification == "EMERGENCY_PATHWAY",
            "legacy_status": legacy_status,
            "matched_rule_ids": canonical_rules + legacy_rules,
            "rule_set_version": RULE_SET_VERSION,
            "message_approval_status": approval_status,
            "safety_message_id": safety_message_id,
            "safety_message_text": safety_message_text,
            "source_references": source_references,
            "emergency_help": dict(STATIC_EMERGENCY_HELP),
            "non_detector_disclaimer": DISCLAIMER_NO_HAZARD if classification == "LOW_REPORTED_RISK_UNVERIFIED" else NON_DETECTOR_DISCLAIMER,
        }

    def check_advice_request(self, question: str) -> dict[str, Any]:
        """Delegate unapproved advice blocking to canonical risk_engine.block_advice."""
        return block_advice(str(question or ""))
