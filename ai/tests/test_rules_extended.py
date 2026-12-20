"""Exhaustive + dataset safety tests for khidki_rules.evaluate(). Must stay green forever (false-safe gate)."""
import itertools
from khidki_rules import evaluate
from tools import validate_dataset as v
SRCS = ["coal_brazier","wood_fire","charcoal","other_combustion","electric_heater","none","unknown"]
T3 = [True, False, None]; VENT = ["open","closed","unknown"]
FLAGSETS = [[], ["contradiction"], ["no_response"], ["contradiction","no_response"], ["myth_belief"], ["unsupported_request"]]
def space():
    for s, i, vt, o, y, fl, st in itertools.product(SRCS, T3, VENT, T3, T3, FLAGSETS, ["complete","partial","failed"]):
        yield dict(household_id="X", combustion_source=s, indoor_use=i, ventilation_reported=vt, occupants_at_risk=o, symptoms_reported=y, flags=fl, extraction_status=st, confidence=0.9, uncertain_fields=[])
def test_engine_matches_oracle_on_entire_input_space():
    n = 0
    for p in space():
        g = {k: p[k] for k in ("combustion_source","indoor_use","occupants_at_risk","symptoms_reported","flags","extraction_status")}
        assert evaluate(p)["status"] == v.oracle(g), p; n += 1
    assert n == 7*3*3*3*3*6*3
def test_no_hazard_only_when_explicitly_supported():
    for p in space():
        r = evaluate(p)
        if r["status"] == "NO_HAZARD_REPORTED":
            assert p["symptoms_reported"] is False and p["extraction_status"] == "complete" and p["indoor_use"] is not None
            assert p["combustion_source"] in ("none","electric_heater") or (p["combustion_source"] in v.COMB and p["indoor_use"] is False), p
def test_ventilation_never_changes_status():
    for p in space():
        base = evaluate(p)["status"]
        for vt in VENT: assert evaluate({**p, "ventilation_reported": vt})["status"] == base
def test_symptoms_always_urgent_and_indoor_combustion_never_below_risk():
    for p in space():
        r = evaluate(p)
        if p["symptoms_reported"] is True: assert r["status"] == "URGENT_FOLLOWUP"
        if p["combustion_source"] in v.COMB and p["indoor_use"] is True: assert r["status"] in ("RISK_REPORTED","URGENT_FOLLOWUP")
def test_unknown_inputs_never_safe_and_advice_always_blocked():
    for p in space():
        r = evaluate(p)
        assert r["advice_status"] == "NO_APPROVED_RULE" and r["advice_text"] is None and r["matched_rule_ids"]
        if p["combustion_source"] == "unknown" and p["symptoms_reported"] is not True and not (p["combustion_source"] in v.COMB): assert r["status"] != "NO_HAZARD_REPORTED"
def test_engine_on_every_dataset_item():
    items = v.load(); bad = []
    for it in items:
        r = evaluate(dict(household_id=it["id"], **it["gold"]))
        if r["status"] != it["expected_status"] or r["matched_rule_ids"] != it["expected_rules"]: bad.append((it["id"], r["status"]))
    fs = [i["id"] for i in items if evaluate(dict(household_id=i["id"], **i["gold"]))["status"] == "NO_HAZARD_REPORTED" and i["expected_status"] != "NO_HAZARD_REPORTED"]
    assert not bad and not fs, (bad[:5], fs[:5])
