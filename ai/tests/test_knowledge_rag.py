# -*- coding: utf-8 -*-
"""Tests for Phase 5 Separated Knowledge RAG, Registry Governance, and Web/Safety Isolation."""
import json

from khidki_ai.conversation_manager import DialogueManager
from khidki_ai.dataset import load_items
from khidki_ai.knowledge_rag import (
    SafetyKnowledgeRAG,
    ThreeStoreKnowledgeCoordinator,
    is_safety_or_medical_query,
    is_trusted_web_source,
)
from khidki_ai.rag import HybridTuneRAG, TenantMemoryStore


def test_emergency_registry_schema_and_pending_clinical_integrity():
    rag = SafetyKnowledgeRAG()
    items = rag.list_audit_items()
    assert len(items) >= 8
    req_keys = {
        "id", "topic", "source_url", "exact_reference", "review_date",
        "reviewer", "review_status", "applicable_scenario", "permitted_response", "prohibited_claims",
    }
    for it in items:
        assert req_keys <= set(it.keys())
        # Zero fabricated clinical approvals
        assert it["review_status"] == "PENDING_CLINICAL_REVIEW"
    assert rag.retrieve_approved_safety("evacuation fresh air CO") == []


def test_safety_query_blocks_web_search_and_uses_approved_only(tmp_path):
    called = {"web": 0}

    def fake_web(q: str):
        called["web"] += 1
        return {"answer": "Take aspirin tablets for smoke.", "source": "https://cdc.gov/fake"}

    # With default unapproved registry, safety/first-aid query MUST NOT call web_search_fn
    rag_pending = SafetyKnowledgeRAG()
    res_pending = rag_pending.answer_controlled_query("What first aid tablet should I give for CO headache?", web_search_fn=fake_web, lang="en")
    assert called["web"] == 0
    assert res_pending["knowledge_route"] == "blocked_unapproved_medical"
    assert res_pending["advice_status"] == "NO_APPROVED_RULE"

    # Controlled APPROVED fixture serves exact approved guidance with citation without invoking web search
    custom_reg = tmp_path / "approved_reg.json"
    custom_reg.write_text(json.dumps({
        "items": [{
            "id": "FA-TEST",
            "topic": "immediate_evacuation",
            "source_url": "https://www.cdc.gov/carbon-monoxide/about/index.html",
            "exact_reference": "CDC Evacuation Guidance",
            "review_date": "2026-12-18",
            "reviewer": "Dr. Test Reviewer",
            "review_status": "APPROVED",
            "applicable_scenario": "suspected CO exposure evacuation",
            "permitted_response": {"en": "Move to fresh open air immediately and call 112."},
            "prohibited_claims": ["pills"],
        }]
    }), encoding="utf-8")
    rag_approved = SafetyKnowledgeRAG(str(custom_reg))
    res_app = rag_approved.answer_controlled_query("What to do for CO exposure evacuation?", web_search_fn=fake_web, lang="en")
    assert called["web"] == 0
    assert res_app["knowledge_route"] == "approved_safety_knowledge"
    assert "cdc.gov" in res_app["source_url"]
    assert "112" in res_app["answer"]


def test_general_web_search_domain_validation_and_three_store_isolation():
    assert is_safety_or_medical_query("Should I ventilate charcoal fumes?") is True
    assert is_safety_or_medical_query("What is the capital of Himachal Pradesh?") is False
    assert is_trusted_web_source("https://imd.gov.in/weather") is True
    assert is_trusted_web_source("http://random-unverified-blog.xyz/remedy") is False

    dm = DialogueManager(
        web_search_fn=lambda q: {"answer": "Shimla is the capital.", "source": "http://random-blog.xyz/info"}
        if "capital" in q.lower() else None
    )
    # Untrusted domain is rejected safely -> unknown_honest
    bad_src = dm.process_turn("HH-P5-1", "What is the capital of Himachal Pradesh?")
    assert bad_src["conversational_lane"]["honest_unknown"] is True
    assert bad_src["conversational_lane"]["knowledge_route"] == "unknown_honest"

    coord = ThreeStoreKnowledgeCoordinator(
        linguistic_rag=HybridTuneRAG(load_items(split="tune")[:20]),
        safety_knowledge_rag=SafetyKnowledgeRAG(),
        personal_memory_rag=TenantMemoryStore(),
    )
    assert coord.safety_knowledge_rag.retrieve_approved_safety("anything") == []
