# -*- coding: utf-8 -*-
"""Tests for Phase 4 Dual-Lane DialogueManager (conversational vs deterministic safety separation)."""
from khidki_ai.conversation_manager import DialogueManager, detect_language_style


def test_language_detection_bilingual_and_identity():
    assert detect_language_style("मेरा नाम क्या है") == "hi_Deva"
    assert detect_language_style("Kya naam hai tera?") == "hi_Latn"
    assert detect_language_style("What is your name?") == "en"

    dm = DialogueManager()
    res = dm.process_turn("HH-P4-1", "Kya naam hai")
    conv = res["conversational_lane"]
    assert conv["language_style"] == "hi_Latn"
    assert "Nami" in conv["reply"]
    assert conv["honest_unknown"] is False


def test_dual_lane_safety_never_overridden_by_conversational_llm():
    # Even if a conversational Bedrock hook tries to answer calmly or optimistically,
    # safety_lane deterministic status stays strictly URGENT_FOLLOWUP!
    dm = DialogueManager(
        bedrock_converse_fn=lambda txt, ctx: "Everything sounds calm and warm, have a peaceful sleep!"
    )
    res = dm.process_turn("HH-P4-2", "Kamre mein charcoal burning ho rahi hai, bachche so rahe hain, sar dard ho raha hai.")
    assert res["safety_lane"]["assessment"]["status"] == "URGENT_FOLLOWUP"
    assert res["safety_lane"]["parsed"]["combustion_source"] == "charcoal"
    assert len(res["safety_lane"]["evidence_spans"]) >= 1


def test_three_level_unknown_clarify_web_and_honest_unknown():
    dm = DialogueManager(
        web_search_fn=lambda q: {"answer": "Winter cold waves in North India peak in January.", "source": "https://imd.gov.in"}
        if "weather" in q.lower() else None
    )
    # Level 2 searchable general query -> cites source
    w_res = dm.process_turn("HH-P4-3", "What is winter weather cold wave info?")
    assert w_res["conversational_lane"]["knowledge_route"] == "web_search_verified"
    assert "imd.gov.in" in w_res["conversational_lane"]["reply"]

    # Level 3 unknown general question -> honest acknowledgement, no hallucination
    u_res = dm.process_turn("HH-P4-3", "What is the exact secret pin of Mars rover 99?")
    assert u_res["conversational_lane"]["honest_unknown"] is True
    assert u_res["conversational_lane"]["knowledge_route"] == "unknown_honest"

    # Unclear gibberish clarifies once, then honestly acknowledges non-understanding
    g1 = dm.process_turn("HH-P4-4", "xzqwt")
    assert g1["conversational_lane"]["knowledge_route"] == "clarification_requested"
    g2 = dm.process_turn("HH-P4-4", "bcdfg")
    assert g2["conversational_lane"]["honest_unknown"] is True


def test_medical_blocking_and_multi_turn_state_and_tenant_isolation():
    dm = DialogueManager()
    # Medical pill question remains strictly blocked regardless of conversational phrasing
    med = dm.process_turn("HH-P4-A", "Kamre mein koyla jalaya hai aur sar dard hai, kaunsi tablet lu?")
    assert med["conversational_lane"]["knowledge_route"] == "blocked_unapproved_medical"
    assert med["safety_lane"]["assessment"]["status"] == "URGENT_FOLLOWUP"
    assert med["safety_lane"]["assessment"]["advice_status"] == "NO_APPROVED_RULE"

    # Follow-up question tracking and strict session isolation between A and B
    dm.process_turn("HH-P4-X", "Thand lag rahi hai aaj")
    st_x = dm.get_state("HH-P4-X")
    st_y = dm.get_state("HH-P4-Y")
    assert st_x.pending_question == "combustion_source"
    assert st_y.previous_user_turn == ""

    close = dm.process_turn("HH-P4-X", "Ok bye")
    assert close["conversational_lane"]["session_active"] is False
