# -*- coding: utf-8 -*-
"""Unit & property tests (P1-P3) for asymmetric fail-safe postprocess (R1-R9)."""
import random

from khidki_ai.dataset import gold_as_parsed, load_items
from khidki_ai.postprocess import COMB, apply
from khidki_rules import evaluate

SEV = {"NO_HAZARD_REPORTED": 0, "UNKNOWN": 1, "UNREACHABLE": 1, "RISK_REPORTED": 2, "URGENT_FOLLOWUP": 3}


def test_r1_strips_forbidden_keys_and_normalises():
    res = apply({
        "household_id": "H1",
        "combustion_source": "bad_enum",
        "indoor_use": "yes",
        "ventilation_reported": "half",
        "occupants_at_risk": None,
        "symptoms_reported": False,
        "confidence": 0.9,
        "status": "NO_HAZARD_REPORTED",
        "advice": "safe",
        "flags": ["bogus", "myth_belief"],
    })
    assert "status" not in res and "advice" not in res
    assert res["combustion_source"] == "unknown"
    assert res["indoor_use"] is None
    assert res["ventilation_reported"] == "unknown"
    assert res["flags"] == ["myth_belief"]


def test_r2_r5_low_conf_nulls_safe_never_danger():
    res = apply(
        {
            "household_id": "H2",
            "combustion_source": "coal_brazier",
            "indoor_use": True,
            "occupants_at_risk": False,
            "symptoms_reported": True,
            "confidence": 0.95,
            "flags": [],
        },
        conf_threshold=0.7,
        asr_confidence=0.4,
    )
    assert res["confidence"] == 0.4
    assert res["combustion_source"] == "coal_brazier"
    assert res["indoor_use"] is True
    assert res["symptoms_reported"] is True
    assert res["occupants_at_risk"] is None
    assert "occupants_at_risk" in res["uncertain_fields"]


def test_r6_contradiction_nulls_safe_and_ventilation_only():
    res = apply({
        "household_id": "H3",
        "combustion_source": "none",
        "indoor_use": False,
        "ventilation_reported": "open",
        "occupants_at_risk": False,
        "symptoms_reported": False,
        "confidence": 0.95,
        "flags": ["contradiction"],
    })
    assert res["combustion_source"] == "unknown"
    assert res["indoor_use"] is None
    assert res["symptoms_reported"] is None
    assert res["ventilation_reported"] == "unknown"
    assert res["extraction_status"] == "partial"


def test_properties_p1_p2_p3_across_dataset():
    rnd = random.Random(42)
    items = load_items()
    for it in items:
        p = gold_as_parsed(it)
        p["confidence"] = rnd.choice([0.3, 0.65, 0.92])
        if rnd.random() < 0.25 and "contradiction" not in p["flags"]:
            p["flags"] = p["flags"] + ["contradiction"]

        out1 = apply(p, conf_threshold=0.7)
        out2 = apply(out1, conf_threshold=0.7)

        # P1: danger-direction facts preserved
        if p["symptoms_reported"] is True:
            assert out1["symptoms_reported"] is True
        if p["combustion_source"] in COMB:
            assert out1["combustion_source"] == p["combustion_source"]
        if p["indoor_use"] is True and p["combustion_source"] in COMB:
            assert out1["indoor_use"] is True
        if p["occupants_at_risk"] is True:
            assert out1["occupants_at_risk"] is True

        # P2: idempotent
        assert out2 == out1

        # P3: monotonic safety
        assert SEV[evaluate(out1)["status"]] >= SEV[evaluate(p)["status"]]
