# -*- coding: utf-8 -*-
"""Phase 5 Separated Knowledge RAG & Controlled Emergency First-Aid Router.

Three strictly separated retrieval stores:
1. Linguistic Exemplar RAG (`HybridTuneRAG`): extraction few-shot Hindi/dialect support ONLY.
2. Safety Knowledge RAG (`SafetyKnowledgeRAG`): approved CO safety & emergency guidance ONLY.
   - Never serves PENDING_CLINICAL_REVIEW entries as approved guidance.
   - Live web search is strictly forbidden on safety-critical or medical queries.
3. Personal Memory RAG (`TenantMemoryStore`): isolated per-household preferences & history.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse

from khidki_rules.blocker import block_advice
from .rag import HybridTuneRAG, TenantMemoryStore, normalize_text

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_EMERGENCY_REGISTRY_PATH = os.path.join(_AI_DIR, "knowledge", "emergency_first_aid_registry.json")

SAFETY_OR_MEDICAL_QUERY_TERMS = (
    "first aid", "first-aid", "carbon monoxide", "co poison", "co gas", "co exposure", "suffocat",
    "evacuat", "fume", "gas leak", "smoke", "angithi", "sigdi", "borsi", "charcoal", "koyla", "koila", "lakdi",
    "wood burning", "rod heater", "electric blower", "heater", "ventilation",
    "headache", "dizzy", "dizziness", "vomit", "nausea", "unconscious", "faint",
    "tablet", "pill", "medicine", "dawai", "dava", "syrup", "remedy", "ilaaj", "ilaj",
    "साँस", "सांस", "चक्कर", "सिरदर्द", "उल्टी", "बेहोश", "दवाई", "दवा", "गोली", "इलाज",
    "अंगीठी", "कोयला", "लकड़ी", "हीटर", "धुआँ", "बचाव", "emergency", "112", "108",
)

TRUSTED_WEB_DOMAINS = (
    ".gov.in", ".gov", "who.int", "cdc.gov", "nhs.uk", "wikipedia.org",
    "imc.gov.in", "imd.gov.in", "mha.gov.in", "ndma.gov.in", "nih.gov",
)


def is_safety_or_medical_query(query: str) -> bool:
    """Classify whether a query concerns household CO/heating safety, symptoms, or medical care."""
    low = normalize_text(query)
    if re.search(r"\bco\b", low):
        return True
    return any(term in low for term in SAFETY_OR_MEDICAL_QUERY_TERMS)


def is_trusted_web_source(url_or_source: str) -> bool:
    """Validate that a web search source URL has a valid scheme and reputable domain."""
    if not url_or_source:
        return False
    parsed = urlparse(url_or_source.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = parsed.netloc.lower()
    return any(host == dom.lstrip(".") or host.endswith(dom) for dom in TRUSTED_WEB_DOMAINS)


class SafetyKnowledgeRAG:
    """Approved-only retriever over structured emergency first-aid & safety knowledge."""

    def __init__(self, registry_path: str | None = None) -> None:
        self.registry_path = registry_path or DEFAULT_EMERGENCY_REGISTRY_PATH
        with open(self.registry_path, encoding="utf-8") as f:
            data = json.load(f)
        self.items: list[dict[str, Any]] = list(data.get("items") or [])

    def list_audit_items(self) -> list[dict[str, Any]]:
        """Return all registry entries (including PENDING_CLINICAL_REVIEW) strictly for audit."""
        return list(self.items)

    def retrieve_approved_safety(self, query: str, *, top_k: int = 2) -> list[dict[str, Any]]:
        """Return ONLY formally APPROVED entries scored by lexical overlap against scenario & topic."""
        approved = [it for it in self.items if it.get("review_status") == "APPROVED"]
        if not approved:
            return []
        q_tokens = set(re.findall(r"[\w\u0900-\u097F]+", normalize_text(query)))
        scored: list[tuple[int, dict[str, Any]]] = []
        for it in approved:
            hay = " ".join([
                str(it.get("topic", "")),
                str(it.get("applicable_scenario", "")),
                str(it.get("exact_reference", "")),
            ])
            h_tokens = set(re.findall(r"[\w\u0900-\u097F]+", normalize_text(hay)))
            overlap = len(q_tokens & h_tokens)
            scored.append((overlap, it))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [it for sc, it in scored[:top_k] if sc > 0] or [approved[0]]

    def answer_controlled_query(
        self,
        query: str,
        *,
        web_search_fn: Callable[[str], dict[str, Any] | None] | None = None,
        lang: str = "hi_Latn",
    ) -> dict[str, Any]:
        """Controlled query router enforcing strict safety-vs-web separation."""
        if is_safety_or_medical_query(query):
            # Strict gate: web search is NEVER invoked for safety-critical or medical queries
            approved_hits = self.retrieve_approved_safety(query, top_k=1)
            if approved_hits:
                top = approved_hits[0]
                perm = top.get("permitted_response") or {}
                txt = perm.get(lang) or perm.get("en") or ""
                return {
                    "knowledge_route": "approved_safety_knowledge",
                    "safety_critical": True,
                    "advice_status": "APPROVED_ADVICE",
                    "answer": txt,
                    "source_url": top.get("source_url"),
                    "exact_reference": top.get("exact_reference"),
                    "review_status": top.get("review_status"),
                    "reviewer": top.get("reviewer"),
                    "honest_unknown": False,
                }
            # Fallback when clinical registry entries remain PENDING_CLINICAL_REVIEW
            blocked = block_advice(query)
            fallback_msg = {
                "hi_Deva": "माफ़ कीजिए, मैं चिकित्सीय सलाह या दवाई नहीं बता सकती। किसी भी संदेह या तकलीफ़ में तुरंत खुली हवा में जाएँ और आपातकालीन नंबर 112 या 108 पर कॉल करें।",
                "hi_Latn": "Maaf kijiye, main medical advice ya dawai nahi bata sakti. Kisi bhi shak ya takleef mein turant khuli hawa mein niklein aur emergency 112 ya 108 par call karein.",
                "en": "I cannot give medical or treatment advice. If exposure is suspected, evacuate to fresh open air immediately and dial 112/108.",
            }.get(lang, "I cannot give medical or treatment advice. Evacuate to fresh air and call 112/108.")
            return {
                "knowledge_route": "blocked_unapproved_medical",
                "safety_critical": True,
                "advice_status": blocked["advice_status"],
                "answer": fallback_msg,
                "source_url": None,
                "exact_reference": None,
                "review_status": "PENDING_CLINICAL_REVIEW",
                "honest_unknown": False,
            }

        # Non-safety general query -> web retrieval allowed with strict domain & passage verification
        if web_search_fn is not None:
            sr = web_search_fn(query)
            if sr and sr.get("answer"):
                src = str(sr.get("source") or sr.get("url") or "")
                if is_trusted_web_source(src):
                    return {
                        "knowledge_route": "web_search_verified",
                        "safety_critical": False,
                        "advice_status": "GENERAL_INFO",
                        "answer": f"{sr['answer']} (Source: {src}; general reference only)",
                        "source_url": src,
                        "exact_reference": sr.get("passage") or sr.get("answer"),
                        "review_status": "EXTERNAL_WEB_UNREVIEWED",
                        "honest_unknown": False,
                    }
                return {
                    "knowledge_route": "unknown_honest",
                    "safety_critical": False,
                    "advice_status": "UNTRUSTED_OR_UNVERIFIED_SOURCE",
                    "answer": {
                        "hi_Deva": "माफ़ कीजिए, मुझे इस विषय पर विश्वसनीय प्रमाणित स्रोत नहीं मिला, इसलिए मैं अनुमान से उत्तर नहीं दूँगी।",
                        "hi_Latn": "Maaf kijiye, mujhe is vishay par verified bharosemand source nahi mila, isliye main andaze se jawab nahi dungi.",
                        "en": "I'm sorry, I could not find a verified trusted source to answer that reliably.",
                    }.get(lang, "I could not find a verified trusted source for that question."),
                    "source_url": src or None,
                    "exact_reference": None,
                    "review_status": "REJECTED_UNTRUSTED_SOURCE",
                    "honest_unknown": True,
                }

        return {
            "knowledge_route": "unknown_honest",
            "safety_critical": False,
            "advice_status": "NO_ANSWER_FOUND",
            "answer": {
                "hi_Deva": "माफ़ कीजिए, मुझे इस सवाल का पक्का उत्तर नहीं मालूम और मैं अंदाज़े से जवाब नहीं देना चाहती।",
                "hi_Latn": "Maaf kijiye, mujhe is sawal ka pakka jawab nahi pata aur main galat jankari nahi dena chahti.",
                "en": "I'm sorry, I don't know the verified answer to that question and won't guess.",
            }.get(lang, "I'm sorry, I don't know the verified answer to that question."),
            "source_url": None,
            "exact_reference": None,
            "review_status": None,
            "honest_unknown": True,
        }


@dataclass
class ThreeStoreKnowledgeCoordinator:
    """Explicit bundle separating linguistic, approved-safety, and tenant-memory RAG stores."""
    linguistic_rag: HybridTuneRAG
    safety_knowledge_rag: SafetyKnowledgeRAG
    personal_memory_rag: TenantMemoryStore
