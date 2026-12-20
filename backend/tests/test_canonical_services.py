# -*- coding: utf-8 -*-
"""Unit & safety tests for canonical AIExtractionService and SafetyAssessmentService."""
from __future__ import annotations

import pytest

from backend.src.services.ai_extraction import (
    AIExtractionService,
    FORBIDDEN_EXTRACTION_KEYS,
)
from backend.src.services.safety_assessment import (
    SafetyAssessmentService,
    classify_canonical,
)


def _parsed(**overrides):
    base = {
        "household_id": "hh-synth-001",
        "combustion_source": "none",
        "indoor_use": False,
        "ventilation_reported": "open",
        "occupants_at_risk": False,
        "symptoms_reported": False,
        "confidence": 0.95,
        "uncertain_fields": [],
        "extraction_status": "complete",
        "flags": [],
    }
    base.update(overrides)
    return base


def test_open_window_with_indoor_coal_is_high_risk():
    svc = SafetyAssessmentService()
    res = svc.assess(_parsed(combustion_source="coal_brazier", indoor_use=True, ventilation_reported="open"))
    assert res["classification"] == "HIGH_RISK"
    assert res["emergency_flag"] is False
    assert "CANON-HIGH-OPEN-WINDOW-RULE" in res["matched_rule_ids"]
    assert res["safety_message_text"] is None  # PENDING_REVIEW by default


def test_symptoms_take_precedence_over_missing_fields():
    svc = SafetyAssessmentService()
    res = svc.assess(
        _parsed(
            combustion_source="unknown",
            indoor_use=None,
            ventilation_reported="unknown",
            symptoms_reported=True,
            extraction_status="partial",
        )
    )
    assert res["classification"] == "EMERGENCY_PATHWAY"
    assert res["emergency_flag"] is True
    assert res["emergency_help"]["india_emergency_number"] == "112"


def test_missing_and_failed_extractions_never_safe():
    svc = SafetyAssessmentService()
    for p in [
        _parsed(symptoms_reported=None),
        _parsed(combustion_source="unknown", indoor_use=None),
        _parsed(extraction_status="failed"),
        _parsed(flags=["contradiction"]),
    ]:
        res = svc.assess(p)
        assert res["classification"] == "NEEDS_CLARIFICATION_CAUTION"
        assert res["emergency_flag"] is False


def test_low_reported_risk_unverified_only_when_complete_negative():
    svc = SafetyAssessmentService()
    res = svc.assess(_parsed())
    assert res["classification"] == "LOW_REPORTED_RISK_UNVERIFIED"
    assert res["non_detector_disclaimer"]
    assert res["safety_message_text"] is None


def test_forbidden_model_fields_rejected_by_extraction_adapter():
    class _FakePipe:
        def run_checkin(self, household_id, text):
            return {
                "parsed": _parsed(
                    household_id=household_id,
                    status="SAFE",
                    risk="LOW",
                    advice_text="Keep the window open and sleep",
                )
            }

    ai_svc = AIExtractionService(pipeline=_FakePipe())
    out = ai_svc.extract("hh-synth-002", "angithi jal rahi hai")
    for k in FORBIDDEN_EXTRACTION_KEYS:
        assert k not in out["parsed"]
    assert "forbidden_model_fields_rejected" in out["parsed"]["flags"]


def test_extraction_exception_and_empty_input_fail_safe():
    class _BrokenPipe:
        def run_checkin(self, household_id, text):
            raise RuntimeError("secret internal stack trace")

    ai_svc = AIExtractionService(pipeline=_BrokenPipe())
    err_out = ai_svc.extract("hh-synth-003", "hello")
    assert err_out["ok"] is False
    assert err_out["error_code"] == "EXTRACTION_FAILED"
    assert err_out["parsed"]["extraction_status"] == "failed"
    assert err_out["parsed"]["symptoms_reported"] is None
    assert "secret internal" not in str(err_out)

    empty_out = ai_svc.extract("hh-synth-003", "   ")
    assert empty_out["ok"] is False
    assert empty_out["parsed"]["extraction_status"] == "failed"


def test_real_pipeline_extract_and_assess_open_window():
    ai_svc = AIExtractionService()
    safety_svc = SafetyAssessmentService()
    ext = ai_svc.extract("hh-synth-004", "कमरे में अंगीठी जल रही है, खिड़की खुली है, बच्चे सो रहे हैं।")
    assert ext["ok"] is True
    for k in FORBIDDEN_EXTRACTION_KEYS:
        assert k not in ext["parsed"]
    assessment = safety_svc.assess(ext["parsed"])
    assert assessment["classification"] in ("HIGH_RISK", "EMERGENCY_PATHWAY")


def test_advice_blocker_delegates_to_canonical_risk_engine():
    svc = SafetyAssessmentService()
    blocked = svc.check_advice_request("खिड़की खोल दें तो कोयला जलाना ठीक है?")
    assert blocked["advice_status"] == "NO_APPROVED_RULE"
    assert blocked["advice_text"] is None
