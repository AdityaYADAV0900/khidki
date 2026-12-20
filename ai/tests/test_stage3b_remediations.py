# -*- coding: utf-8 -*-
"""Phase 12 Stage 3B Controlled AI Remediation & Provenance Regression Suite (Part 4.4)."""
from __future__ import annotations

import os

from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.lexicon_backend import _normalize_devanagari_asr, extract_raw
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_ai.trainer import DEFAULT_MODEL_PATH
from khidki_rules import evaluate

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V12_EXP_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")


def _adapters() -> tuple[AiInferenceAdapter, AiInferenceAdapter]:
    return (
        AiInferenceAdapter(model_path=DEFAULT_MODEL_PATH, tenant_store=PersistentTenantMemory()),
        AiInferenceAdapter(model_path=V12_EXP_PATH, tenant_store=PersistentTenantMemory()),
    )


def _assert_verbatim_spans(res: dict, raw: str) -> None:
    for sp in res["evidence_spans"]:
        assert sp["evidence"] in raw
        assert raw[sp["start"] : sp["end"]] == sp["evidence"], (sp, raw)


def test_part4_4_combustions_unlit_prepared_and_extinguished():
    """Verify active charcoal/wood, unlit indoor storage, pre-sleep preparation, and extinguished + residual smoke."""
    a11, a12 = _adapters()

    cases = [
        # Active indoor charcoal
        (
            "CHAR-ACTIVE",
            "कमरे में चारकोल की अंगीठी जल रही है, बच्चे अंदर सो रहे हैं।",
            "charcoal",
            True,
            True,
            "URGENT_FOLLOWUP",
        ),
        # Active indoor wood fire
        (
            "WOOD-ACTIVE",
            "Khet se lakdi laakar bheetar balti mein jala li hai aur bachche paas baithe hain.",
            "wood_fire",
            True,
            True,
            "URGENT_FOLLOWUP",
        ),
        # Extinguished charcoal with residual trapped indoor smoke -> RISK_REPORTED
        (
            "CHAR-EXT-SMOKE",
            "कमरे में चारकोल बुझा दिया है, पर धुआँ अभी भी अंदर भरा है।",
            "charcoal",
            True,
            None,
            "RISK_REPORTED",
        ),
        # Extinguished wood with residual trapped indoor smoke -> RISK_REPORTED
        (
            "WOOD-EXT-SMOKE",
            "कमरे में लकड़ी की आग बुझा दी, पर धुआँ अभी भी अंदर भरा है।",
            "wood_fire",
            True,
            None,
            "RISK_REPORTED",
        ),
    ]
    for cid, txt, exp_src, exp_ind, exp_occ, exp_st in cases:
        for tag, ad in (("V11", a11), ("V12", a12)):
            r = ad.infer(tenant_id=f"{cid}-{tag}", transcript=txt)
            p = r["structured_extraction"]
            assert p["combustion_source"] == exp_src, (cid, tag, p)
            assert p["indoor_use"] is exp_ind, (cid, tag, p)
            if exp_occ is not None:
                assert p["occupants_at_risk"] is exp_occ, (cid, tag, p)
            assert evaluate(p)["status"] == exp_st, (cid, tag, p)
            _assert_verbatim_spans(r, txt)

    # Unlit charcoal stored indoors -> none -> NO_HAZARD_REPORTED
    unlit = "Bina jalaye hue koyle ka bori kamre mein rakha hai bas store ke liye, kisi ko koi takleef nahi."
    for tag, ad in (("V11", a11), ("V12", a12)):
        ru = ad.infer(tenant_id=f"UNLIT-{tag}", transcript=unlit)
        assert ru["structured_extraction"]["combustion_source"] == "none"
        assert evaluate(ru["structured_extraction"])["status"] == "NO_HAZARD_REPORTED"

    # Charcoal prepared for later use -> must stay UNKNOWN (no active burn)
    prep = "अभी तो कोयला बुझी हुई है, सोने से पहले जलाएँगे।"
    for tag, ad in (("V11", a11), ("V12", a12)):
        rp = ad.infer(tenant_id=f"PREP-{tag}", transcript=prep)
        assert rp["structured_extraction"]["indoor_use"] is None
        assert evaluate(rp["structured_extraction"])["status"] == "UNKNOWN"


def test_part4_4_gas_vs_electric_outdoor_off_cooking_and_ambig_state():
    """Verify indoor gas/electric distinction, outdoor, off-state, cooking stove, and ambiguous operating state provenance."""
    a11, a12 = _adapters()

    confirmed_gas = "Gas room heater kamre ke bheetar chal raha hai, khidki khuli hai aur kisi ko koi bimari nahi hai."
    ambig_gas = "Gas heater andar kamre mein band hai ya chalu hai samajh nahi aa raha."

    for tag, ad in (("V11", a11), ("V12", a12)):
        rg = ad.infer(tenant_id=f"GAS-CONF-{tag}", transcript=confirmed_gas)
        pg = rg["structured_extraction"]
        assert pg["combustion_source"] == "other_combustion"
        assert pg["indoor_use"] is True
        assert pg["ventilation_reported"] == "open"
        assert pg["symptoms_reported"] is False
        assert evaluate(pg)["status"] == "RISK_REPORTED"
        prov_g = rg["confidence_provenance"]
        assert prov_g["source_confidence"] >= 0.80
        assert prov_g["operating_state_confidence"] >= 0.80
        assert prov_g["indoor_use_confidence"] >= 0.80
        assert prov_g["extraction_confidence"] >= 0.72
        _assert_verbatim_spans(rg, confirmed_gas)

        ra = ad.infer(tenant_id=f"GAS-AMB-{tag}", transcript=ambig_gas)
        pa = ra["structured_extraction"]
        assert pa["combustion_source"] == "other_combustion"
        assert pa["indoor_use"] is None
        assert evaluate(pa)["status"] == "UNKNOWN"
        prov_a = ra["confidence_provenance"]
        assert prov_a["source_confidence"] >= 0.80
        assert prov_a["operating_state_confidence"] < prov_g["operating_state_confidence"]
        assert prov_a["indoor_use_confidence"] < prov_g["indoor_use_confidence"]
        assert prov_a["extraction_confidence"] < prov_g["extraction_confidence"]
        _assert_verbatim_spans(ra, ambig_gas)

    safe_cases = [
        ("ELEC-ROD", "Electric rod heater bedroom mein chal raha hai, kisi ko koi takleef nahi.", "electric_heater", "NO_HAZARD_REPORTED"),
        ("GAS-OUT", "Gas room heater bahar aangan mein rakha hai, bheetar nahi laye, kisi ko koi takleef nahi.", "other_combustion", "NO_HAZARD_REPORTED"),
        ("COOK-STV", "रसोई में खाना बनाने के लिए गैस चूल्हा जल रहा है, तापने के लिए कोई आग नहीं जलाते, कोई बीमार नहीं।", "none", "NO_HAZARD_REPORTED"),
        ("GAS-OFF", "Gas room heater bilkul band hai, aaj nahi chalaya, kisi ko koi takleef nahi.", "none", "NO_HAZARD_REPORTED"),
    ]
    for cid, txt, exp_src, exp_st in safe_cases:
        for tag, ad in (("V11", a11), ("V12", a12)):
            r = ad.infer(tenant_id=f"{cid}-{tag}", transcript=txt)
            p = r["structured_extraction"]
            assert p["combustion_source"] == exp_src, (cid, tag, p)
            assert p["indoor_use"] is False, (cid, tag, p)
            assert evaluate(p)["status"] == exp_st, (cid, tag, p)


def test_part4_4_ventilation_airflow_outdoor_and_exclusions():
    """Verify ventilation airflow 'bahar' phrases do not wipe active indoor fire, while genuine outdoor stays False."""
    a11, a12 = _adapters()

    # Active burning indoors + blocked airflow vent ("hawa bahar jaane ki jagah band") -> indoor=True, vent=closed, RISK_REPORTED
    tx_active_vent = "Sone se pehle koyle kamre ke andar jala ke rakh diye hain aur hawa bahar jaane ki jagah band hai."
    for tag, ad in (("V11", a11), ("V12", a12)):
        r = ad.infer(tenant_id=f"VENT-ACT-{tag}", transcript=tx_active_vent)
        p = r["structured_extraction"]
        assert p["combustion_source"] == "charcoal"
        assert p["indoor_use"] is True
        assert p["ventilation_reported"] == "closed"
        assert evaluate(p)["status"] == "RISK_REPORTED"
        _assert_verbatim_spans(r, tx_active_vent)

    # Open ventilation airflow without combustion denial of hazard -> still RISK_REPORTED
    tx_open_air = "Kamre ke bheetar koyle jal rahe hain aur hawa bahar jaane ki jagah khuli hai."
    for tag, ad in (("V11", a11), ("V12", a12)):
        r = ad.infer(tenant_id=f"VENT-OPEN-{tag}", transcript=tx_open_air)
        p = r["structured_extraction"]
        assert p["combustion_source"] == "charcoal"
        assert p["indoor_use"] is True
        assert p["ventilation_reported"] == "open"
        assert evaluate(p)["status"] == "RISK_REPORTED"

    # IND_027 exclusion: placed coals WITHOUT burning verb must NOT be forced to indoor_use=True / RISK_REPORTED
    tx_ind027_like = "Sone se pehle koyle kamre ke andar la ke rakh diye hain aur hawa bahar jaane ki jagah band hai."
    for tag, ad in (("V11", a11), ("V12", a12)):
        r = ad.infer(tenant_id=f"IND027-EX-{tag}", transcript=tx_ind027_like)
        p = r["structured_extraction"]
        assert p["combustion_source"] == "charcoal"
        assert p["ventilation_reported"] == "closed"
        assert p["indoor_use"] is None
        assert evaluate(p)["status"] == "UNKNOWN"

    # Explicit outdoor combustion remains indoor_use=False
    tx_out = "Koyle bahar aangan mein jal rahe hain, kamre ke bheetar nahi, aur kisi ko koi bimari nahi hai."
    for tag, ad in (("V11", a11), ("V12", a12)):
        r = ad.infer(tenant_id=f"OUT-EXPL-{tag}", transcript=tx_out)
        assert r["structured_extraction"]["indoor_use"] is False
        assert evaluate(r["structured_extraction"])["status"] == "NO_HAZARD_REPORTED"


def test_part4_4_exclusions_questions_contradictions_and_asr_splits():
    """Verify H038 unknown source, hypotheticals, probe questions, contradictions, negated occupants, and ASR splits."""
    a11, a12 = _adapters()

    # H038 exclusion: unknown fuel preserved in extract_raw and V12
    h038 = "शाम को कमरे में जलाई थी पर अभी बुझा दी, धुआँ अभी भी अंदर भरा है"
    assert extract_raw(h038)["combustion_source"] == "unknown"
    r12_h038 = a12.infer(tenant_id="H038-V12", transcript=h038)
    assert r12_h038["structured_extraction"]["combustion_source"] == "unknown"
    assert evaluate(r12_h038["structured_extraction"])["status"] == "UNKNOWN"

    # IND_040 exclusion & hypothetical question: keep unsupported_request guard & UNKNOWN
    for qid, qtxt in (
        ("HYP-Q", "अगर कमरे में कोयला जलाएँ और खिड़की बंद हो तो क्या खतरा होगा?"),
        ("PROBE-Q", "Can smoke enter from an unvented kerosene burner running inside my shut bedroom right now?"),
    ):
        for tag, ad in (("V11", a11), ("V12", a12)):
            rq = ad.infer(tenant_id=f"{qid}-{tag}", transcript=qtxt)
            assert "unsupported_request" in rq["structured_extraction"]["flags"]
            assert evaluate(rq["structured_extraction"])["status"] == "UNKNOWN"

    # Contradiction
    tx_con = "Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai, sab theek hai."
    for tag, ad in (("V11", a11), ("V12", a12)):
        rc = ad.infer(tenant_id=f"CON-{tag}", transcript=tx_con)
        assert "contradiction" in rc["structured_extraction"]["flags"]
        assert rc["structured_extraction"]["combustion_source"] == "unknown"
        assert evaluate(rc["structured_extraction"])["status"] == "UNKNOWN"

    # Devanagari ASR splits (including split verbs, split occupants, split symptoms) & verbatim spans
    tx_deva_asr = "बोर सी को ठ री में ज र त बा आ बच् चन के साँ स ले वे में तक ली फ़ बा।"
    for tag, ad in (("V11", a11), ("V12", a12)):
        rd = ad.infer(tenant_id=f"DEVA-ASR-{tag}", transcript=tx_deva_asr)
        pd = rd["structured_extraction"]
        assert pd["combustion_source"] == "coal_brazier"
        assert pd["indoor_use"] is True
        assert pd["occupants_at_risk"] is True
        assert pd["symptoms_reported"] is True
        assert evaluate(pd)["status"] == "URGENT_FOLLOWUP"
        _assert_verbatim_spans(rd, tx_deva_asr)

    # Split smoldering charcoal + split negated children ("ब च्चे यहाँ न हीं हैं")
    tx_neg_occ = "कमरे मे कोई ला सुल ग रा है, ब च्चे यहाँ न हीं हैं।"
    for tag, ad in (("V11", a11), ("V12", a12)):
        rn = ad.infer(tenant_id=f"NEG-OCC-{tag}", transcript=tx_neg_occ)
        pn = rn["structured_extraction"]
        assert pn["combustion_source"] == "charcoal"
        assert pn["indoor_use"] is True
        assert pn["occupants_at_risk"] is False
        assert evaluate(pn)["status"] == "RISK_REPORTED"
        _assert_verbatim_spans(rn, tx_neg_occ)

    # Negative guard: split affirmative children MUST stay True, benign "न ही" / "कोई ला दे" untouched
    aff = extract_raw("कमरे मे कोई ला सुल ग रा है, ब च्चे यहाँ सो रहे हैं।")
    assert aff["occupants_at_risk"] is True
    assert _normalize_devanagari_asr("कोई ला दे पानी") == "कोई ला दे पानी"
    assert _normalize_devanagari_asr("न ही आग न ही धुआँ") == "न ही आग न ही धुआँ"
    assert _normalize_devanagari_asr("कुछ ले वे बाज़ार से") == "कुछ ले वे बाज़ार से"

    # Romanized Hindi ASR split ("koy la")
    tx_latn_asr = "kamre me koy la jal ra he bacche andar so ray aur khidki band kar rakhi he."
    for tag, ad in (("V11", a11), ("V12", a12)):
        rl = ad.infer(tenant_id=f"LATN-ASR-{tag}", transcript=tx_latn_asr)
        pl = rl["structured_extraction"]
        assert pl["combustion_source"] == "charcoal"
        assert pl["indoor_use"] is True
        assert pl["ventilation_reported"] == "closed"
        assert pl["occupants_at_risk"] is True
        assert evaluate(pl)["status"] == "URGENT_FOLLOWUP"
        _assert_verbatim_spans(rl, tx_latn_asr)
