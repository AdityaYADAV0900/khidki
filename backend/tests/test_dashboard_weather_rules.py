# -*- coding: utf-8 -*-
"""Tests for B5 dashboard summary, households-at-risk, weather alerts, and GET /rules."""
from backend.scripts.seed import seed_store
from backend.src.dashboard import get_households_at_risk, get_summary
from backend.src.responses import evaluate_risk_assessment
from backend.src.rules_api import get_rules
from backend.src.storage import InMemoryKhidkiStore
from backend.src.weather import ingest_weather_alert


def test_dashboard_summary_at_risk_weather_and_rules():
    store = InMemoryKhidkiStore()
    seed_store(store)

    # DEMO-001 -> URGENT_FOLLOWUP
    evaluate_risk_assessment(
        store,
        {
            "parsed_response": {
                "household_id": "DEMO-001",
                "combustion_source": "coal_brazier",
                "indoor_use": True,
                "ventilation_reported": "closed",
                "occupants_at_risk": True,
                "symptoms_reported": False,
                "confidence": 0.9,
                "uncertain_fields": [],
                "extraction_status": "complete",
                "flags": [],
            }
        },
    )
    # DEMO-002 -> NO_HAZARD_REPORTED
    evaluate_risk_assessment(
        store,
        {
            "parsed_response": {
                "household_id": "DEMO-002",
                "combustion_source": "none",
                "indoor_use": False,
                "ventilation_reported": "unknown",
                "occupants_at_risk": None,
                "symptoms_reported": False,
                "confidence": 0.9,
                "uncertain_fields": [],
                "extraction_status": "complete",
                "flags": [],
            }
        },
    )

    summary = get_summary(store, ward_id="WARD-DEMO-1")
    assert summary["total"] == 2
    assert summary["counts"]["URGENT_FOLLOWUP"] == 1
    assert summary["counts"]["NO_HAZARD_REPORTED"] == 1

    at_risk = get_households_at_risk(store, ward_id="WARD-DEMO-1")
    assert at_risk["count"] == 1
    assert at_risk["items"][0]["household_id"] == "DEMO-001"
    assert "*****" in at_risk["items"][0]["phone_masked"]

    alert = ingest_weather_alert(store, {"severity": "COLD_WAVE", "regions": ["DELHI", "BIHAR"]})
    assert alert["manual"] is True

    rules = get_rules()
    assert any(r["id"] == "TP-001" for r in rules["rules"])
    assert all(r["review_status"] != "APPROVED" for r in rules["rules"] if r["kind"] in ("ADVICE", "EMERGENCY"))
