# -*- coding: utf-8 -*-
"""Tests for B3 response orchestration: schema validation failure -> UNKNOWN, khidki_rules only source of status."""
import json
import os

from backend.scripts.seed import seed_store
from backend.src.checkins import create_checkin
from backend.src.responses import evaluate_risk_assessment, submit_checkin_response
from backend.src.storage import InMemoryKhidkiStore

_MOCK_SAMPLE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "samples",
    "mock_parser_response.json",
)


def test_contract_sample_parser_response_evaluates_via_khidki_rules():
    store = InMemoryKhidkiStore()
    seed_store(store)
    sample = json.load(open(_MOCK_SAMPLE, encoding="utf-8"))
    # Simulate an adversarial parser attempting to inject status=NO_HAZARD_REPORTED
    sample["status"] = "NO_HAZARD_REPORTED"

    res = evaluate_risk_assessment(store, {"parsed_response": sample})
    asm = res["assessment"]
    # khidki_rules must ignore parser's 'status' and return URGENT_FOLLOWUP (TP-003)
    assert asm["status"] == "URGENT_FOLLOWUP"
    assert asm["matched_rule_ids"] == ["TP-003"]
    assert asm["advice_status"] == "NO_APPROVED_RULE"
    assert asm["advice_text"] is None


def test_invalid_parser_output_fails_safe_to_unknown_and_no_response_is_unreachable():
    store = InMemoryKhidkiStore()
    seed_store(store)

    c1 = create_checkin(store, {"household_id": "DEMO-002", "state": "IN_PROGRESS"})
    bad = submit_checkin_response(
        store,
        c1["checkin_id"],
        {"transcript": "some text"},
        parser_fn=lambda *_a: {"bad": "shape"},
    )
    assert bad["assessment"]["status"] == "UNKNOWN"

    c2 = create_checkin(store, {"household_id": "DEMO-003", "state": "IN_PROGRESS"})
    nr = submit_checkin_response(store, c2["checkin_id"], {"no_response": True})
    assert nr["state"] == "NO_RESPONSE"
    assert nr["assessment"]["status"] == "UNREACHABLE"
    assert nr["assessment"]["matched_rule_ids"] == ["TP-005"]


def test_safe_outdoor_and_none_cases():
    store = InMemoryKhidkiStore()
    seed_store(store)
    c = create_checkin(store, {"household_id": "DEMO-004", "state": "IN_PROGRESS"})
    safe_parsed = {
        "household_id": "DEMO-004",
        "combustion_source": "none",
        "indoor_use": False,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": False,
        "confidence": 0.95,
        "uncertain_fields": [],
        "extraction_status": "complete",
        "flags": [],
    }
    out = submit_checkin_response(store, c["checkin_id"], {"parsed_response": safe_parsed})
    assert out["assessment"]["status"] == "NO_HAZARD_REPORTED"
    assert out["escalation"] is None
