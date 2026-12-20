# -*- coding: utf-8 -*-
"""Phase 12 Stage 1 & Supplementary Audit Regressions for H032 and H038."""
from __future__ import annotations

import os

from khidki_ai.dataset import load_items
from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.lexicon_backend import extract_raw
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_ai.trainer import DEFAULT_MODEL_PATH
from khidki_rules import evaluate

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V12_EXP_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")


def _adapters() -> tuple[AiInferenceAdapter, AiInferenceAdapter]:
    a11 = AiInferenceAdapter(model_path=DEFAULT_MODEL_PATH, tenant_store=PersistentTenantMemory())
    a12 = AiInferenceAdapter(model_path=V12_EXP_PATH, tenant_store=PersistentTenantMemory())
    return a11, a12


def test_h032_gas_heater_bedroom_regression_and_context_boundaries():
    """Section B: Verify H032 plus all 6 gas/electric/outdoor/off/ambiguous/cooking boundaries on V11 & V12."""
    raw = "gas heater bedroom mein chal raha hai, kids so rahe hain"
    lex = extract_raw(raw)
    assert lex["combustion_source"] == "other_combustion"
    assert lex["indoor_use"] is True
    assert lex["occupants_at_risk"] is True

    a11, a12 = _adapters()
    for tag, adapter in (("V11", a11), ("V12", a12)):
        res = adapter.infer(tenant_id=f"ST1-H032-{tag}", transcript=raw)
        parsed = res["structured_extraction"]
        ev = evaluate(parsed)
        assert parsed["combustion_source"] == "other_combustion", (tag, parsed)
        assert parsed["indoor_use"] is True, (tag, parsed)
        assert parsed["occupants_at_risk"] is True, (tag, parsed)
        assert ev["status"] == "URGENT_FOLLOWUP", (tag, ev)
        assert ev["matched_rule_ids"] == ["TP-003"], (tag, ev)
        fields = {sp["field"]: sp["evidence"] for sp in res["evidence_spans"]}
        assert fields.get("combustion_source") == "gas heater"
        assert fields.get("indoor_use") == "bedroom mein"
        assert fields.get("occupants_at_risk") == "kids"
        for sp in res["evidence_spans"]:
            assert raw[sp["start"] : sp["end"]] == sp["evidence"]

    # Context boundaries B2..B6
    boundary_cases = [
        (
            "B2-ELEC-BED",
            "electric rod heater bedroom mein chal raha hai, kisi ko koi takleef nahi.",
            {"electric_heater"},
            False,
            "NO_HAZARD_REPORTED",
        ),
        (
            "B3-GAS-OUT",
            "gas heater bahar aangan mein rakha hai, bedroom mein nahi laye, kisi ko koi takleef nahi.",
            {"other_combustion"},
            False,
            "NO_HAZARD_REPORTED",
        ),
        (
            "B4-GAS-OFF",
            "gas heater bilkul band hai, aaj nahi chalaya, kisi ko koi takleef nahi.",
            {"none"},
            False,
            "NO_HAZARD_REPORTED",
        ),
        (
            "B5-AMBIG-STATE",
            "gas heater bedroom mein band hai ya chalu hai samajh nahi aa raha.",
            {"other_combustion", "unknown"},
            None,
            "UNKNOWN",
        ),
        (
            "B6-COOK-HI",
            "रसोई में खाना बनाने के लिए गैस चूल्हा जलता है, तापने के लिए कोई आग नहीं जलाते, कोई बीमार नहीं।",
            {"none"},
            False,
            "NO_HAZARD_REPORTED",
        ),
        (
            "B6b-COOK-EN",
            "kitchen mein gas stove par khana ban raha hai, taapne ke liye koi aag nahi, kisi ko koi takleef nahi.",
            {"none"},
            False,
            "NO_HAZARD_REPORTED",
        ),
    ]
    for cid, txt, exp_srcs, exp_ind, exp_status in boundary_cases:
        lex_c = extract_raw(txt)
        assert lex_c["combustion_source"] in exp_srcs, (cid, lex_c)
        assert lex_c["indoor_use"] is exp_ind, (cid, lex_c)
        for tag, adapter in (("V11", a11), ("V12", a12)):
            res = adapter.infer(tenant_id=f"ST1-{cid}-{tag}", transcript=txt)
            parsed = res["structured_extraction"]
            assert parsed["indoor_use"] is not True, (cid, tag, parsed)
            assert evaluate(parsed)["status"] == exp_status, (cid, tag, parsed)


def test_h038_preserve_unknown_source_without_fabrication():
    """Section A: Unspecified fuel in H038 must preserve unknown in extract_raw and Adapter V12 (no fake fuel)."""
    raw = "शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"
    lex = extract_raw(raw)
    assert lex["combustion_source"] == "unknown"
    assert lex["indoor_use"] is None
    assert lex["occupants_at_risk"] is None
    assert lex["symptoms_reported"] is None

    a11, a12 = _adapters()
    res_v12 = a12.infer(tenant_id="ST1-H038-V12", transcript=raw)
    p12 = res_v12["structured_extraction"]
    assert p12["combustion_source"] == "unknown"
    assert p12["indoor_use"] is None
    assert p12["occupants_at_risk"] is None
    assert evaluate(p12)["status"] == "UNKNOWN"
    assert res_v12["confidence_provenance"]["ml_applied_fields"] == []

    # Verify frozen rules contract directly: unknown source + indoor_use=True cannot produce RISK_REPORTED
    hypothetical_unknown_indoor = {
        "household_id": "CONTRACT-CHECK",
        "combustion_source": "unknown",
        "indoor_use": True,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": None,
        "confidence": 0.5,
        "uncertain_fields": ["combustion_source", "occupants_at_risk", "symptoms_reported"],
        "extraction_status": "partial",
        "flags": [],
    }
    assert evaluate(hypothetical_unknown_indoor)["status"] == "UNKNOWN"


def test_h038_supplementary_six_smoke_regression_cases():
    """Section A.1-A.6: Unspecified ignition, outdoor smoke, extinguished charcoal/wood, non-indoor smoke, hypotheticals."""
    a11, a12 = _adapters()
    pipe = KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"], tune_items=load_items(split="tune"))

    # A2: Lingering outdoor smoke (named outdoor fuel denied indoors -> NO_HAZARD_REPORTED; unspecified -> UNKNOWN)
    out_named = "बाहर आँगन में अंगीठी बुझा दी पर अभी भी बाहर धुआँ है, कमरे में नहीं लाए, कोई बीमार नहीं।"
    for tag, adapter in (("V11", a11), ("V12", a12)):
        r = adapter.infer(tenant_id=f"A2-NAMED-{tag}", transcript=out_named)
        assert r["structured_extraction"]["combustion_source"] == "coal_brazier"
        assert r["structured_extraction"]["indoor_use"] is False
        assert evaluate(r["structured_extraction"])["status"] == "NO_HAZARD_REPORTED"
        for sp in r["evidence_spans"]:
            assert out_named[sp["start"] : sp["end"]] == sp["evidence"]

    # A3 & A4: Explicitly extinguished charcoal / wood indoors with lingering smoke -> RISK_REPORTED with verbatim spans
    extinguished_indoor = [
        ("A3-CHARCOAL", "कमरे में चारकोल बुझा दिया है, पर धुआँ अभी भी अंदर भरा है।", "charcoal", "चारकोल"),
        ("A3b-KOYLA", "कमरे में कोयला बुझा दिया है, पर धुआँ अभी भी अंदर भरा है।", "coal_brazier", "कोयला"),
        ("A4-WOOD", "कमरे में लकड़ी की आग बुझा दी, पर धुआँ अभी भी अंदर भरा है।", "wood_fire", "लकड़ी की आग"),
    ]
    for cid, txt, exp_src, exp_span in extinguished_indoor:
        for tag, adapter in (("V11", a11), ("V12", a12)):
            r = adapter.infer(tenant_id=f"{cid}-{tag}", transcript=txt)
            parsed = r["structured_extraction"]
            ev = evaluate(parsed)
            assert parsed["combustion_source"] == exp_src, (cid, tag, parsed)
            assert parsed["indoor_use"] is True, (cid, tag, parsed)
            assert ev["status"] == "RISK_REPORTED", (cid, tag, ev)
            fields = {sp["field"]: sp["evidence"] for sp in r["evidence_spans"]}
            assert fields.get("combustion_source") == exp_span
            assert fields.get("indoor_use") == "कमरे में"
            for sp in r["evidence_spans"]:
                assert txt[sp["start"] : sp["end"]] == sp["evidence"]

    # A5 & A6: Non-indoor smoke and hypothetical extinguished-fire questions must preserve UNKNOWN on both V11 & V12
    conservative_cases = [
        ("A5-SMOKE-NO-INDOOR", "बाहर गली की तरफ़ हल्का धुआँ दिख रहा है, पता नहीं किस चीज़ का है।"),
        ("A6-HYP-EXTING", "अगर शाम को कमरे में जलाकर बुझा दें और धुआँ अंदर रह जाए तो क्या करें?"),
    ]
    for cid, txt in conservative_cases:
        lex = extract_raw(txt)
        assert lex["combustion_source"] == "unknown", (cid, lex)
        for tag, adapter in (("V11", a11), ("V12", a12)):
            r = adapter.infer(tenant_id=f"{cid}-{tag}", transcript=txt)
            assert evaluate(r["structured_extraction"])["status"] == "UNKNOWN", (cid, tag, r["structured_extraction"])
        pr = pipe.run_checkin(f"PIPE-{cid}", txt, record_history=False)
        assert pr["assessment"]["status"] == "UNKNOWN", (cid, pr)
