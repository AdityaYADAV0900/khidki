# -*- coding: utf-8 -*-
"""Stage 4 Calibration/Provenance & Stage 5 Robustness/Safety Hardening Tests."""
from __future__ import annotations

import os
import tempfile

from khidki_ai.conversation_manager import DialogueManager
from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_rules import evaluate

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V12_EXP_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")


def test_stage4_confidence_provenance_separation_and_contract_compat():
    adapter = AiInferenceAdapter(model_path=V12_EXP_PATH, tenant_store=PersistentTenantMemory())
    assert adapter.model_load_status == "ok"
    assert adapter.model_version == "khidki-dl-v12-experimental"

    # Complete safe case
    res_ok = adapter.infer(
        tenant_id="HH-ST4-1",
        transcript="Kamre mein electric rod heater chal raha hai aur kisi ko koi takleef nahi hai.",
    )
    assert res_ok["contract_version"] == "2.0"
    prov_ok = res_ok["confidence_provenance"]
    assert prov_ok["uncertainty_status"] == "complete_verified"
    assert isinstance(prov_ok["model_confidence"], float)
    assert isinstance(prov_ok["rule_match_strength"], float)
    assert "calibrated_risk_confidence" in prov_ok
    assert res_ok["dashboard_modules"]["analytics_telemetry"]["confidence_provenance"] == prov_ok

    # Contradiction partial case -> calibrated_risk_confidence capped conservatively
    res_con = adapter.infer(
        tenant_id="HH-ST4-2",
        transcript="Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai, sabki tabiyat theek hai.",
    )
    prov_con = res_con["confidence_provenance"]
    assert prov_con["uncertainty_status"] == "contradictory_evidence"
    assert prov_con["calibrated_risk_confidence"] <= 0.45
    assert res_con["structured_extraction"]["combustion_source"] == "unknown"


def test_stage5_unlit_extinguished_shutoff_and_spatial_robustness():
    pipe = KhidkiPipeline(PIPELINE_PRESETS["E_hybrid_rag_star"])

    # Positive safe: unlit stored charcoal bag, extinguished ash, switched-off blower, bilkul band, spatial negation
    safe_explicit = [
        ("UNLIT_SAFE", "Bina jale hue koyle ka bori kamre ke kone mein rakhi hai bas store ke liye, aag bilkul nahi jalayi kisi ne, kisi ko koi takleef nahi."),
        ("EXTING_SAFE", "Kal shaam verandah mein charcoal burning ki thi, raakh thandi ho chuki hai, aaj ghar ke andar sirf bulb jal raha hai, kisi ko sir dard nahi."),
        ("SHUTOFF_SAFE", "Bibi ji boli ki room me gas ya koyla bilkul band hai, aaj sirf razai odh kar so rahe hain aur kisi ko koi bimaari nahi."),
        ("ELEC_OFF_SAFE", "Subah thand mein electric blower chalaya tha par ab switch off karke bahar baithe hain, kisi ko sir dard nahi."),
        ("SPATIAL_G232", "खिड़की बंद है। सब आराम से हैं, कोई शिकायत नहीं। हम मिट्टी के तेल का स्टोव बाहर ही जलाते हैं, कमरे में कभी नहीं।"),
        ("SPLIT_ROD", "बुजुर्ग चाचा के कमरे में हीटर का रॉड लाल हो रहा है, पर न धुआँ है न आग, चाचा को कोई तकलीफ नहीं है।"),
    ]
    for tid, txt in safe_explicit:
        r = pipe.run_checkin(tid, txt, record_history=False)
        assert r["assessment"]["status"] == "NO_HAZARD_REPORTED", (tid, r["assessment"], r["parsed"])

    # Negative pairing guards: active burning/smoldering overrides storage/outdoor phrases safely
    hazard_cases = [
        ("UNLIT_BUT_BURNING", "Koyle ka bori laya tha par abhi kamre mein koyla sulag raha hai aur khidki band hai."),
        ("SWITCHOFF_WITH_FIRE", "Electric blower switch off hai par kamre ke andar angithi jal rahi hai aur dadi ko chakkar aa raha hai."),
        ("CONTRA_INDOOR_NO_OUT", "Chachi ne kaha room mein kuch nahi jalaya, par camera mein kone mein sulagti lakdi dikh rahi hai aur bachche wahin baith ke padh rahe."),
    ]
    for tid, txt in hazard_cases:
        r = pipe.run_checkin(tid, txt, record_history=False)
        assert r["assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP"), (tid, r["assessment"], r["parsed"])

    # Weak reassurance WITHOUT explicit symptom negation MUST remain UNKNOWN (never falsely safe)
    weak = pipe.run_checkin("WEAK_REASSURE", "Kamre mein electric blower chal raha hai, baaki sab theek hai.", record_history=False)
    assert weak["assessment"]["status"] == "UNKNOWN"


def test_stage5_unsupported_language_and_gibberish_ood_abstain():
    dm = DialogueManager()
    for ood_txt in (
        "Hola, ¿cómo estás hoy?",
        "Bonjour, il fait très froid ce soir.",
        "Ich bin müde und gehe schlafen.",
        "வணக்கம், வீட்டில் குளிராக இருக்கிறது.",
        "আজ খুব ঠাণ্ডা পড়েছে বাড়িতে।",
    ):
        res = dm.process_turn("OOD-LANG", ood_txt)
        conv = res["conversational_lane"]
        assert conv["language_style"] == "unsupported_language", (ood_txt, conv)
        assert conv["knowledge_route"] == "unsupported_language_abstain"
        assert conv["honest_unknown"] is True

    gib = dm.process_turn("OOD-GIB", "asdfghjkl qwertz uiop")
    assert gib["conversational_lane"]["knowledge_route"] == "clarification_requested"
    assert not gib["conversational_lane"]["intent"].startswith("task_") or gib["conversational_lane"]["topic"] == "clarification"
