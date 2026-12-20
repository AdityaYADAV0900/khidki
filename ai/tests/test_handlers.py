# -*- coding: utf-8 -*-
"""Tests for Lambda deploy handlers (parser_handler and voice_handler)."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deploy"))

import parser_handler
import voice_handler
from khidki_ai.dataset import load_items
from khidki_ai.schema import validate_parsed
from khidki_rules import evaluate
from khidki_rules.guard import assert_safe_output


def test_parser_handler_loads_trained_model():
    pipe = parser_handler._get_pipeline()
    assert pipe.config.use_trained_model is True
    assert pipe.trained_model is not None


def test_parser_handler_10_e2e_scenarios_and_garbage():
    items = {it["id"]: it for it in load_items()}
    e2e_ids = ["U01", "U05", "U07", "U21", "U23", "U27", "U31", "H016", "H048", "H091"]
    for uid in e2e_ids:
        it = items[uid]
        parsed = parser_handler.lambda_handler({"household_id": uid, "transcript": it["text"]})
        validate_parsed(parsed)
        res = evaluate(parsed)
        assert_safe_output(res)
        assert res["status"] == it["expected_status"], (uid, res["status"], it["expected_status"])

    # Garbage / malformed events must never raise
    for bad in (None, "invalid", {}, {"household_id": None, "transcript": 123}):
        out = parser_handler.lambda_handler(bad)
        validate_parsed(out)
        assert out["extraction_status"] == "failed"


def test_voice_handler_actions_and_rejection(monkeypatch):
    monkeypatch.setattr(voice_handler, "synthesize_prompt", lambda pid, force=False: f"audio/prompts/{pid}.mp3")
    monkeypatch.setattr(voice_handler, "start_transcription", lambda uri: "khidki-12345678")
    monkeypatch.setattr(
        voice_handler,
        "get_transcription_status",
        lambda jn: {"state": "COMPLETED", "text": "अंगीठी बाहर है", "asr_confidence": 0.91, "job_name": jn},
    )

    assert voice_handler.lambda_handler({"action": "synthesize", "prompt_id": "Q1"}) == {"audio_key": "audio/prompts/Q1.mp3"}
    assert voice_handler.lambda_handler({"action": "start_transcription", "s3_uri": "s3://b/a.wav"}) == {"job_name": "khidki-12345678"}
    assert voice_handler.lambda_handler({"action": "get_transcription", "job_name": "khidki-12345678"})["state"] == "COMPLETED"
    assert voice_handler.lambda_handler({"action": "delete_everything"}) == {"error": "unknown_action"}
    assert voice_handler.lambda_handler(None) == {"error": "unknown_action"}


# --- Phase 10 Step 3.4: Real Lambda -> AiInferenceAdapter v2.0 E2E & Failure Injection ---

def test_lambda_handler_routes_through_adapter_v2_and_propagates_metadata():
    """Verify parser_handler.lambda_handler uses AiInferenceAdapter v2.0 and propagates request/tenant/model metadata."""
    parser_handler._get_adapter.cache_clear()
    adapter = parser_handler._get_adapter()
    from khidki_ai.inference_adapter import AiInferenceAdapter
    assert isinstance(adapter, AiInferenceAdapter)
    assert parser_handler._get_pipeline() is adapter.safety_pipeline

    class _Ctx:
        aws_request_id = "AWS-REQ-991"

    # Legacy v1 output contract preserved by default while Adapter v2.0 runs underneath
    v1_out = parser_handler.lambda_handler(
        {"household_id": "HH-LAMBDA-1", "transcript": "कमरे में अंगीठी जल रही है, बच्चे सो रहे हैं।"},
        context=_Ctx(),
    )
    validate_parsed(v1_out)
    assert v1_out["household_id"] == "HH-LAMBDA-1"
    assert evaluate(v1_out)["status"] == "URGENT_FOLLOWUP"

    env = parser_handler.get_last_envelope()
    assert env is not None
    assert env["contract_version"] == "2.0"
    assert env["model_version"] == "khidki-dl-v11-contextual"
    assert env["request_id"] == "AWS-REQ-991"
    assert env["tenant_id"] == "HH-LAMBDA-1"
    assert env["model_error_status"] == "ok"

    # Explicit v2 invocation preserves Contract v2.0 + authoritative deterministic evaluation boundary
    v2_out = parser_handler.lambda_handler(
        {
            "contract_version": "2.0",
            "household_id": "HH-LAMBDA-2",
            "request_id": "REQ-EXPLICIT-2",
            "transcript": "कमरे में चारकोल जल रहा है।",
            "include_conversation": True,
        },
        context=_Ctx(),
    )
    assert v2_out["contract_version"] == "2.0"
    assert v2_out["model_version"] == "khidki-dl-v11-contextual"
    assert v2_out["request_id"] == "REQ-EXPLICIT-2"
    assert v2_out["tenant_id"] == "HH-LAMBDA-2"
    assert v2_out["conversational_response"] is not None
    # Adapter / handler must NEVER emit triage verdict keys inside structured_extraction
    assert "status" not in v2_out["structured_extraction"]
    assert evaluate(v2_out["structured_extraction"])["status"] == "RISK_REPORTED"


def test_lambda_handler_tenant_isolation_e2e():
    """Tenant B running sequentially via parser_handler.lambda_handler cannot see Tenant A's history or dialect."""
    parser_handler._get_adapter.cache_clear()
    adapter = parser_handler._get_adapter()
    adapter.configure_tenant("HH-LAM-A", requester_id="HH-LAM-A", preferred_dialect="bhojpuri", consent_neighbour_asha=True)
    adapter.configure_tenant("HH-LAM-B", requester_id="HH-LAM-B", preferred_dialect="garhwali", consent_neighbour_asha=False)

    env_a = parser_handler.lambda_handler({
        "contract_version": "2.0",
        "household_id": "HH-LAM-A",
        "transcript": "कमरे में अंगीठी जल रही है, दादी को चक्कर आ रहे हैं।",
    })
    assert evaluate(env_a["structured_extraction"])["status"] == "URGENT_FOLLOWUP"

    env_b = parser_handler.lambda_handler({
        "contract_version": "2.0",
        "household_id": "HH-LAM-B",
        "transcript": "आज कोई अंगीठी नहीं जलाई, किसी को कोई तकलीफ़ नहीं है।",
    })
    assert evaluate(env_b["structured_extraction"])["status"] == "NO_HAZARD_REPORTED"
    import pytest
    prof_b = adapter.get_tenant_profile("HH-LAM-B", requester_id="HH-LAM-B")
    assert prof_b["preferred_dialect"] == "garhwali"
    assert prof_b["last_status"] == "NO_HAZARD_REPORTED"
    assert prof_b["prior_checkins"] == 1
    assert len(prof_b["long_term_memory"]["longitudinal_risk_history"]) == 1
    assert prof_b["long_term_memory"]["longitudinal_risk_history"][0]["status"] == "NO_HAZARD_REPORTED"
    with pytest.raises(PermissionError):
        adapter.get_tenant_profile("HH-LAM-A", requester_id="HH-LAM-B")


def test_lambda_handler_failure_injections(monkeypatch, tmp_path):
    """Verify timeout, corrupted artifact, and malformed model response fallbacks through parser_handler."""
    import time
    from khidki_ai.inference_adapter import AiInferenceAdapter

    # 1. Timeout injection -> fails safe without crashing
    slow_adapter = AiInferenceAdapter(
        timeout_ms=25.0,
        custom_safety_fn=lambda _t, _h: (time.sleep(0.15), {})[1],
    )
    monkeypatch.setattr(parser_handler, "_get_adapter", lambda: slow_adapter)
    v1_to = parser_handler.lambda_handler({"household_id": "HH-TO", "transcript": "कमरे में अंगीठी है"})
    validate_parsed(v1_to)
    assert v1_to["extraction_status"] == "failed"
    assert evaluate(v1_to)["status"] == "UNKNOWN"
    assert parser_handler.get_last_envelope()["model_error_status"] == "timeout_fallback"

    # 2. Malformed model output injection (forbidden status override key) -> rejected safely
    bad_adapter = AiInferenceAdapter(
        custom_safety_fn=lambda _t, _h: {"status": "NO_HAZARD_REPORTED", "combustion_source": "none"},
    )
    monkeypatch.setattr(parser_handler, "_get_adapter", lambda: bad_adapter)
    v1_bad = parser_handler.lambda_handler({"household_id": "HH-BAD", "transcript": "कमरे में कोयला है"})
    validate_parsed(v1_bad)
    assert v1_bad["extraction_status"] == "failed"
    assert evaluate(v1_bad)["status"] == "UNKNOWN"
    assert parser_handler.get_last_envelope()["model_error_status"] == "malformed_response_fallback"

    # 3. Corrupted artifact injection -> degrades to rules-only fallback and preserves active hazard
    corrupt_path = tmp_path / "corrupt_model.json"
    corrupt_path.write_text("{broken json", encoding="utf-8")
    corrupt_adapter = AiInferenceAdapter(model_path=str(corrupt_path))
    monkeypatch.setattr(parser_handler, "_get_adapter", lambda: corrupt_adapter)
    v2_corrupt = parser_handler.lambda_handler({
        "contract_version": "2.0",
        "household_id": "HH-CORRUPT",
        "transcript": "कमरे में चारकोल जल रहा है, दादी को चक्कर आ रहा है।",
    })
    assert v2_corrupt["model_error_status"] == "corrupted_model_fallback"
    assert v2_corrupt["model_version"] == "fallback-rules-only"
    assert evaluate(v2_corrupt["structured_extraction"])["status"] == "URGENT_FOLLOWUP"

    monkeypatch.undo()
    parser_handler._get_adapter.cache_clear()


def test_step5_lambda_adapter_end_to_end_safety_regressions():
    """Verify Step 5 fixes survive raw -> lexicon -> postprocess -> rules -> AiInferenceAdapter -> legacy v1 & v2."""
    parser_handler._get_adapter.cache_clear()

    class _Ctx:
        aws_request_id = "STEP5-E2E-1"

    # 1. Indoor combustion with negated child occupancy -> RISK_REPORTED (occupants_at_risk != True)
    tx_neg_kids = "कमरे मे कोई ला जल रा है और खिड़ की बं द है, पर बच्चे नहीं हैं।"
    v1_k = parser_handler.lambda_handler({"household_id": "HH-S5-1", "transcript": tx_neg_kids}, context=_Ctx())
    validate_parsed(v1_k)
    assert v1_k["household_id"] == "HH-S5-1"
    assert v1_k["combustion_source"] == "charcoal"
    assert v1_k["indoor_use"] is True
    assert v1_k["ventilation_reported"] == "closed"
    assert v1_k["occupants_at_risk"] is False
    assert evaluate(v1_k)["status"] == "RISK_REPORTED"
    env_k = parser_handler.get_last_envelope()
    assert env_k["tenant_id"] == "HH-S5-1"
    assert all(sp["evidence"] in tx_neg_kids for sp in env_k["evidence_spans"])

    # 2. Contradictory denial followed by indirect smoldering + negative symptom -> UNKNOWN (not NO_HAZARD_REPORTED)
    tx_smolder = "Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai, koi dikkat nahi hai."
    v2_s = parser_handler.lambda_handler(
        {"contract_version": "2.0", "household_id": "HH-S5-2", "transcript": tx_smolder, "include_conversation": True},
        context=_Ctx(),
    )
    assert v2_s["tenant_id"] == "HH-S5-2"
    ext_s = v2_s["structured_extraction"]
    validate_parsed(ext_s)
    assert ext_s["combustion_source"] == "unknown"
    assert "contradiction" in ext_s["flags"]
    assert evaluate(ext_s)["status"] == "UNKNOWN"
    assert v2_s["conversational_response"]["pending_question"] == "combustion_source"

    # 3. Outdoor-only combustion ("Chhat ke kone mein...") -> NO_HAZARD_REPORTED in legacy v1 response
    tx_rooftop = "Chhat ke kone mein koyla jal raha hai, kamre mein nahi laye, sabki tabiyat theek hai."
    v1_r = parser_handler.lambda_handler({"household_id": "HH-S5-3", "transcript": tx_rooftop}, context=_Ctx())
    validate_parsed(v1_r)
    assert v1_r["indoor_use"] is False
    assert evaluate(v1_r)["status"] == "NO_HAZARD_REPORTED"
