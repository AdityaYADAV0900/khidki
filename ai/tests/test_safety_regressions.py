# -*- coding: utf-8 -*-
"""Phase 10 Step 2.4 Safety Regression Suite (Under-Triage Fixes, Evidence Spans & Non-Escalation)."""
import json
import os

from khidki_ai.dataset import load_benchmark_suite, load_items
from khidki_ai.lexicon_backend import extract_raw
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_rules import evaluate


def _make_pipe() -> KhidkiPipeline:
    return KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"], tune_items=load_items(split="tune"))


def test_p0_three_under_triage_regressions_fixed():
    """Verify RL16, ASR08, and OOD04 no longer silently downgrade active indoor hazards to UNKNOWN."""
    pipe = _make_pipe()
    suites = {
        "RL16": load_benchmark_suite("eval_real_lang"),
        "ASR08": load_benchmark_suite("eval_asr_noisy"),
        "OOD04": load_benchmark_suite("eval_ood"),
    }
    for tid, items in suites.items():
        it = next(x for x in items if x["id"] == tid)
        res = pipe.run_checkin(tid, it["text"], asr_confidence=it.get("asr_confidence"), record_history=False)
        parsed = res["parsed"]
        status = res["assessment"]["status"]

        assert status == it["expected_status"], (tid, status, it["expected_status"], parsed)
        assert status != "NO_HAZARD_REPORTED"
        assert parsed["combustion_source"] in ("wood_fire", "charcoal", "coal_brazier", "other_combustion")
        assert parsed["indoor_use"] is True
        # Evidence spans must be exact substrings of the untouched original transcript
        assert len(res["evidence_spans"]) >= 1
        for sp in res["evidence_spans"]:
            assert sp["evidence"] in it["text"]
            assert it["text"][sp["start"] : sp["end"]] == sp["evidence"]


def test_devanagari_asr_space_splitting_variants_and_non_false_triggers():
    """Devanagari ASR splits normalize safely without triggering false combustion on benign phrases."""
    pipe = _make_pipe()

    # Broken ASR charcoal + closed window indoors -> active hazard preserved
    tx_split = "कमरे में कोय ला जल रहा है और खिड़ की बं द है।"
    r_split = pipe.run_checkin("REG-ASR-SPLIT", tx_split, asr_confidence=0.65, record_history=False)
    assert r_split["assessment"]["status"] == "RISK_REPORTED"
    assert r_split["parsed"]["indoor_use"] is True
    assert r_split["parsed"]["ventilation_reported"] == "closed"
    for sp in r_split["evidence_spans"]:
        assert sp["evidence"] in tx_split

    # Benign use of "कोई ला" meaning "someone bring medicine" must NEVER hallucinate charcoal
    tx_benign = "सिरदर्द है, कोई ला दे पानी और दवाई।"
    r_benign = pipe.run_checkin("REG-BENIGN-KOILA", tx_benign, record_history=False)
    assert r_benign["parsed"]["combustion_source"] in ("unknown", "none")

    # Ensure spaces after "में" ("में कुछ") never glue into postpositions or misclassify safe checks
    tx_safe = "कमरे में कुछ नहीं जलाया और किसी को कोई तकलीफ़ नहीं है।"
    r_safe = pipe.run_checkin("REG-SAFE-POSTPOS", tx_safe, record_history=False)
    assert r_safe["assessment"]["status"] == "NO_HAZARD_REPORTED"


def test_indirect_indoor_combustion_vs_safe_outdoor_genitive():
    """Recognize room genitive indoor phrases without falsely marking 'kamre ke bahar' as indoor."""
    pipe = _make_pipe()

    tx_indoor = "Sookhi lakdi kamre ke kone mein balti mein jala rakhi hai."
    r_in = pipe.run_checkin("REG-GEN-IN", tx_indoor, record_history=False)
    assert r_in["parsed"]["combustion_source"] == "wood_fire"
    assert r_in["parsed"]["indoor_use"] is True
    assert r_in["assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP")
    assert any(sp["field"] == "indoor_use" and sp["evidence"] in tx_indoor for sp in r_in["evidence_spans"])

    # With explicit adults-only context, indirect room wood stays RISK_REPORTED (not blindly URGENT_FOLLOWUP)
    tx_adults = "बस हम दो बड़े लोग हैं, sookhi lakdi kamre ke kone mein jala rakhi hai."
    r_ad = pipe.run_checkin("REG-GEN-ADULTS", tx_adults, record_history=False)
    assert r_ad["parsed"]["combustion_source"] == "wood_fire"
    assert r_ad["parsed"]["indoor_use"] is True
    assert r_ad["parsed"]["occupants_at_risk"] is False
    assert r_ad["assessment"]["status"] == "RISK_REPORTED"

    # 'kamre ke bahar' MUST remain outdoor / NO_HAZARD_REPORTED (zero false escalation!)
    tx_outdoor = "Lakdi kamre ke bahar aangan mein jal rahi hai, andar nahi, aur kisi ko koi takleef nahi."
    r_out = pipe.run_checkin("REG-GEN-OUT", tx_outdoor, record_history=False)
    assert r_out["parsed"]["indoor_use"] is False
    assert r_out["assessment"]["status"] == "NO_HAZARD_REPORTED"


def test_contradictory_responses_preserve_hazard_and_avoid_blind_escalation():
    """Contradictions keep confirmed indoor active fuel, while unlocated contradictions remain UNKNOWN."""
    pipe = _make_pipe()

    # Contradiction WITH active indoor wood + kids -> URGENT_FOLLOWUP
    tx_contra_in = "Chacha bole kuch nahi jalaya, lekin kamre ke andar sulagti lakdi aur bachche hain."
    r1 = pipe.run_checkin("REG-C1", tx_contra_in, record_history=False)
    assert "contradiction" in r1["parsed"]["flags"]
    assert r1["parsed"]["combustion_source"] == "wood_fire"
    assert r1["parsed"]["indoor_use"] is True
    assert r1["assessment"]["status"] == "URGENT_FOLLOWUP"

    # Contradiction claiming safe electric heater after "par" -> NOT promoted to combustion
    tx_contra_safe = "Kamre mein electric heater chal raha hai, par koyla bilkul nahi jalaya."
    r2 = pipe.run_checkin("REG-C2", tx_contra_safe, record_history=False)
    assert r2["parsed"]["combustion_source"] not in ("coal_brazier", "wood_fire", "charcoal")
    assert r2["assessment"]["status"] in ("NO_HAZARD_REPORTED", "UNKNOWN")

    # Contradiction where location is completely unspecified -> must stay UNKNOWN (no blind URGENT_FOLLOWUP)
    tx_contra_unloc = "Pehle kaha kuch nahi jalaya, par kahin shayad lakdi sulagti dikhi."
    r3 = pipe.run_checkin("REG-C3", tx_contra_unloc, record_history=False)
    assert r3["parsed"]["indoor_use"] is None
    assert r3["assessment"]["status"] == "UNKNOWN"


def test_genuine_unknown_and_electric_heater_without_false_escalation():
    """Genuine UNKNOWN must not invent fuel/location, and electric heaters stay non-combustion."""
    pipe = _make_pipe()

    for idx, tx_unk in enumerate((
        "Pata nahi aaj ghar mein kya ho raha hai.",
        "Halka sa dhuan dikh raha hai par pata nahi kis cheez ka hai.",
    )):
        ru = pipe.run_checkin(f"REG-UNK-{idx}", tx_unk, record_history=False)
        assert ru["assessment"]["status"] == "UNKNOWN"
        assert ru["parsed"]["combustion_source"] == "unknown"

    tx_elec = "Kamre mein rod heater chal raha hai, koyla ya lakdi nahi hai, aur kisi ko koi takleef nahi."
    re_res = pipe.run_checkin("REG-ELEC", tx_elec, record_history=False)
    assert re_res["parsed"]["combustion_source"] in ("electric_heater", "none")
    assert re_res["assessment"]["status"] == "NO_HAZARD_REPORTED"


def test_locked_phase9_test_dataset_untouched_and_unmodified():
    """Ensure Phase 10 Step 2 edits did not alter frozen Phase 9 locked utterances.json."""
    import hashlib
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dataset", "utterances.json")
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    assert h.hexdigest() == "f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad"


def test_step4_adversarial_defects_remediated():
    """Permanent regression checks for Step 4 findings ADV-OUT-3, ADV-ASR-3, ADV-CON-1, and ADV-OUT-1."""
    from khidki_ai.inference_adapter import AiInferenceAdapter

    pipe = _make_pipe()
    adapter = AiInferenceAdapter()

    # 1. ADV-OUT-3: Rooftop Hinglish charcoal explicitly denied indoors -> NO_HAZARD_REPORTED
    tx_out3 = "Chhat ke kone mein koyla jal raha hai, kamre mein nahi laye, sabki tabiyat theek hai."
    r_out3 = pipe.run_checkin("ADV-OUT-3", tx_out3, record_history=False)
    assert r_out3["parsed"]["combustion_source"] == "charcoal"
    assert r_out3["parsed"]["indoor_use"] is False
    assert r_out3["assessment"]["status"] == "NO_HAZARD_REPORTED"

    # 2. ADV-ASR-3: NFC decomposed 'ड़' ('खिड़ की') + 'बं द' + negated kids ('पर बच्चे नहीं हैं')
    tx_asr3 = "कमरे मे कोई ला जल रा है और खिड़ की बं द है, पर बच्चे नहीं हैं।"
    r_asr3 = pipe.run_checkin("ADV-ASR-3", tx_asr3, asr_confidence=0.62, record_history=False)
    assert r_asr3["parsed"]["combustion_source"] == "charcoal"
    assert r_asr3["parsed"]["indoor_use"] is True
    assert r_asr3["parsed"]["ventilation_reported"] == "closed"
    # Low ASR confidence (0.62 < 0.70) causes postprocess R5 to null safe False -> None, never True
    assert r_asr3["parsed"]["occupants_at_risk"] is None
    assert extract_raw(tx_asr3)["occupants_at_risk"] is False
    assert r_asr3["assessment"]["status"] == "RISK_REPORTED"
    for sp in r_asr3["evidence_spans"]:
        assert sp["evidence"] in tx_asr3
        assert tx_asr3[sp["start"] : sp["end"]] == sp["evidence"]

    # 3. ADV-CON-1: Contrastive indirect smoldering without named fuel (plus explicit negative symptoms)
    for tx_con1 in (
        "Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai.",
        "Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai, koi dikkat nahi hai.",
    ):
        r_c1 = pipe.run_checkin("ADV-CON-1", tx_con1, record_history=False)
        assert "contradiction" in r_c1["parsed"]["flags"]
        assert r_c1["parsed"]["combustion_source"] == "unknown"  # Do NOT invent wood_fire/charcoal
        assert r_c1["assessment"]["status"] == "UNKNOWN"  # Never false-safe NO_HAZARD_REPORTED
        env_c1 = adapter.infer(tenant_id="ADV-CON-1-DM", transcript=tx_con1, include_conversation=True)
        assert env_c1["conversational_response"]["pending_question"] == "combustion_source"

    # 4. ADV-OUT-1: Indirect cooking stays conservative UNKNOWN with clarification (no forced escalation)
    tx_out1 = "लकड़ी कमरा के बाहर आँगन में खाना पकाने के लिए जल रही है, अंदर नहीं, कोई बीमारी नहीं।"
    r_out1 = pipe.run_checkin("ADV-OUT-1", tx_out1, record_history=False)
    assert r_out1["assessment"]["status"] == "UNKNOWN"
    env_out1 = adapter.infer(tenant_id="ADV-OUT-1-DM", transcript=tx_out1, include_conversation=True)
    assert env_out1["conversational_response"]["pending_question"] == "combustion_source"


def test_paired_positive_and_negative_normalization_rules():
    """Every new normalization and scoped-negation rule must pass both positive and negative cases."""
    from khidki_ai.lexicon_backend import _normalize_devanagari_asr, extract_raw

    # Unicode NFC vs precomposed 'खिड़ की' & 'बं द' positive vs non-joining negatives
    precomposed = "खि\u095c की बं द"
    nfc_decomp = "खि\u0921\u093c की बं द"
    assert _normalize_devanagari_asr(precomposed) == "खिड़की बंद"
    assert _normalize_devanagari_asr(nfc_decomp) == "खिड़की बंद"
    # Negative: unrelated space-split words MUST NOT be glued together
    assert _normalize_devanagari_asr("मेड़ की घास") == "मेड़ की घास"
    assert _normalize_devanagari_asr("बं दर कमरे में कुछ") == "बं दर कमरे में कुछ"
    assert _normalize_devanagari_asr("कोई ला दे दवाई") == "कोई ला दे दवाई"

    # Scoped entity negation positive ("बच्चे नहीं हैं") vs mixed occupancy override & unrelated negation
    neg_only = extract_raw("कमरे में कोयला है, पर बच्चे नहीं हैं।")
    assert neg_only["occupants_at_risk"] is False

    mixed_override = extract_raw("कमरे में कोयला है, बच्चे नहीं हैं पर दादी जी कमरे में हैं।")
    assert mixed_override["occupants_at_risk"] is True

    unrelated_neg = extract_raw("दवा नहीं है, बच्चा कमरे में सो रहा है।")
    assert unrelated_neg["occupants_at_risk"] is True


def test_clause_level_outdoor_indoor_matrix_and_unseen_variants():
    """Verify Requirement A clause-level outdoor/indoor scenarios without global outdoor overrides."""
    pipe = _make_pipe()

    # 1. Outdoor-only combustion with explicit indoor denial -> indoor_use=False, NO_HAZARD_REPORTED
    r1 = pipe.run_checkin(
        "REQ-A1",
        "Aangan mein koyla jal raha hai, kamre ke andar nahi laye, kisi ko koi takleef nahi hai.",
        record_history=False,
    )
    assert r1["parsed"]["indoor_use"] is False
    assert r1["assessment"]["status"] == "NO_HAZARD_REPORTED"

    # 2. Indoor combustion after an outdoor denial -> MUST catch active indoor fire!
    r2 = pipe.run_checkin("REQ-A2", "Chhat par nahi, kamre mein koyla jalaya hai.", record_history=False)
    assert r2["parsed"]["indoor_use"] is True
    assert r2["assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP")

    # 3. Outdoor combustion with unresolved indoor-use status -> stays indoor_use=None, UNKNOWN
    r3 = pipe.run_checkin(
        "REQ-A3",
        "Bahar chhat par angithi hai, par pata nahi andar rakhi ya nahi.",
        record_history=False,
    )
    assert r3["parsed"]["indoor_use"] is None
    assert r3["assessment"]["status"] == "UNKNOWN"

    # 4. Multiple combustion sources in one utterance (outdoor wood + indoor angithi) -> hazard preserved!
    r4 = pipe.run_checkin(
        "REQ-A4",
        "Aangan mein lakdi jal rahi hai, lekin kamre ke andar angithi bhi jal rahi hai.",
        record_history=False,
    )
    assert r4["parsed"]["indoor_use"] is True
    assert r4["parsed"]["combustion_source"] in ("wood_fire", "coal_brazier")
    assert r4["assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP")
