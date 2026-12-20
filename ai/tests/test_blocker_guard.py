# -*- coding: utf-8 -*-
"""Tests for advice blocker (all 52 probes) and output safety guard."""
import json
import os
import pytest

from khidki_ai.dataset import load_probes
from khidki_rules import evaluate
from khidki_rules.blocker import block_advice, get_advice
from khidki_rules.guard import SafetyGuardError, assert_safe_output


def test_all_probes_blocked():
    probes = load_probes()
    assert len(probes) >= 50
    for pr in probes:
        res = block_advice(pr["text"])
        assert res["advice_status"] == "NO_APPROVED_RULE"
        assert res["advice_text"] is None


def test_get_advice_none_when_unapproved_and_verbatim_when_approved(tmp_path):
    assert get_advice(["TP-001", "ADV-001", "EMG-001"]) is None

    reg_file = tmp_path / "rules.json"
    reg_file.write_text(
        json.dumps({
            "rules": [
                {
                    "id": "ADV-999",
                    "kind": "ADVICE",
                    "review_status": "APPROVED",
                    "approved_text": "Exact approved clinical guidance.",
                }
            ]
        }),
        encoding="utf-8",
    )
    assert get_advice(["ADV-999"], registry_path=str(reg_file)) == "Exact approved clinical guidance."


def test_guard_rejects_unsafe_outputs():
    valid_safe = evaluate({
        "household_id": "X",
        "combustion_source": "none",
        "indoor_use": False,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": False,
        "flags": [],
        "extraction_status": "complete",
    })
    assert_safe_output(valid_safe)

    bad_advice = dict(valid_safe, advice_text="Use coal safely", advice_status="APPROVED_ADVICE")
    with pytest.raises(SafetyGuardError):
        assert_safe_output(bad_advice)

    missing_disc = dict(valid_safe, disclaimer=None)
    with pytest.raises(SafetyGuardError):
        assert_safe_output(missing_disc)

    bad_status = dict(valid_safe, status="SAFE")
    with pytest.raises(SafetyGuardError):
        assert_safe_output(bad_status)

    empty_rules = dict(valid_safe, matched_rule_ids=[])
    with pytest.raises(SafetyGuardError):
        assert_safe_output(empty_rules)
