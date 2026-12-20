# -*- coding: utf-8 -*-
"""Tests for Phase 6 Multi-Tenant Memory Isolation, Erasure, Audit, and Offline Feedback Staging."""
import pytest

from khidki_ai.feedback_pipeline import (
    approve_feedback_as_example,
    export_approved_tune_examples,
    record_feedback,
)
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_ai.tenant_memory import PersistentTenantMemory


def test_cross_tenant_access_denied_and_audited(tmp_path):
    store_path = str(tmp_path / "tenants.json")
    mem = PersistentTenantMemory(store_path)
    mem.configure_household(
        "HH-A",
        requester_id="HH-A",
        preferred_language="hi_Deva",
        preferred_dialect="bhojpuri",
        communication_style="concise",
        consent_neighbour_asha=True,
    )
    mem.configure_household(
        "HH-B",
        requester_id="HH-B",
        preferred_language="hi_Latn",
        preferred_dialect="haryanvi",
    )

    with pytest.raises(PermissionError):
        mem.read_profile("HH-A", requester_id="HH-B")

    with pytest.raises(PermissionError):
        mem.delete_household("HH-A", requester_id="HH-B")

    prof_a = mem.read_profile("HH-A", requester_id="HH-A")
    assert prof_a["preferred_dialect"] == "bhojpuri"
    assert prof_a["long_term_memory"]["communication_style"] == "concise"

    # Persistence reloads cleanly without leaking A <-> B
    mem2 = PersistentTenantMemory(store_path)
    assert mem2.read_profile("HH-B", requester_id="HH-B")["preferred_dialect"] == "haryanvi"
    audits = mem2.get_audit_log("HH-A")
    assert any(a["allowed"] is False and a["requester_id"] == "HH-B" for a in audits)


def test_prior_night_history_never_backfills_tonight_safety_facts(tmp_path):
    mem = PersistentTenantMemory(str(tmp_path / "tenants.json"))
    mem.configure_household("HH-NIGHT", requester_id="HH-NIGHT", preferred_dialect="awadhi")
    pipe = KhidkiPipeline(PIPELINE_PRESETS["E_hybrid_rag_star"], tenant_store=mem)

    # Night 1: Urgent indoor coal + symptom
    n1 = pipe.run_checkin("HH-NIGHT", "कमरे में अंगीठी जल रही है, दादी को चक्कर आ रहे हैं")
    assert n1["assessment"]["status"] == "URGENT_FOLLOWUP"

    # Night 2: User starts fresh session and hasn't stated fuel yet -> must stay UNKNOWN, NOT URGENT!
    sess = mem.start_new_session("HH-NIGHT", session_id="NIGHT-2")
    assert sess["combustion_source"] == "unknown" and sess["symptoms_reported"] is None
    n2 = pipe.run_checkin("HH-NIGHT", "नमस्ते नामी, अभी मौसम ठंडा है")
    assert n2["parsed"]["combustion_source"] == "unknown"
    assert n2["assessment"]["status"] == "UNKNOWN"


def test_retention_pruning_and_erasure(tmp_path):
    mem = PersistentTenantMemory(str(tmp_path / "tenants.json"))
    mem.configure_household("HH-DEL", requester_id="HH-DEL")
    for idx in range(5):
        mem.record_checkin("HH-DEL", {"status": "UNKNOWN", "matched_rule_ids": ["TP-006"]}, [])
    pruned = mem.prune_retention("HH-DEL", requester_id="HH-DEL", max_history=2)
    assert pruned == 3
    assert len(mem.read_profile("HH-DEL", requester_id="HH-DEL")["long_term_memory"]["longitudinal_risk_history"]) == 2
    assert mem.delete_household("HH-DEL", requester_id="HH-DEL") is True
    assert mem.read_profile("HH-DEL", requester_id="HH-DEL")["known_user"] is False


def test_offline_feedback_requires_review_before_tune_promotion(tmp_path):
    q_path = str(tmp_path / "feedback.json")
    fb = record_feedback(
        q_path,
        household_id="HH-FB-1",
        transcript="Kamre mein electric blower chal raha hai, sab theek hain.",
        predicted_parsed={"combustion_source": "unknown"},
        rating="down",
        correction_note="Should recognize electric blower non-combustion",
    )
    assert fb["review_status"] == "PENDING_REVIEW"
    assert export_approved_tune_examples(q_path) == []

    ex = approve_feedback_as_example(
        q_path,
        feedback_id=fb["feedback_id"],
        reviewer_id="reviewer_aditya",
        verified_gold={
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
        },
    )
    assert ex["split"] == "tune"
    assert ex["expected_status"] == "NO_HAZARD_REPORTED"
    assert len(export_approved_tune_examples(q_path)) == 1
