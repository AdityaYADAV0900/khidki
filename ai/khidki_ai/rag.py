# -*- coding: utf-8 -*-
"""Tenant-isolated memory store and tune-only Hybrid RAG retriever for Project Khidki.

Design invariants:
1. Per-user exclusivity: TenantMemoryStore partitions state strictly by `household_id`.
   User A's dialect preference, consent, and check-in history can NEVER be read by User B.
2. Safety boundary: Prior check-in history is NEVER used to auto-fill tonight's safety facts;
   it only provides dialect/script personalization and longitudinal escalation context.
3. No test leakage: HybridTuneRAG enforces `item["split"] == "tune"` on every indexed exemplar.
4. No unapproved advice: Policy RAG returns ONLY rows with `review_status == "APPROVED"`.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from khidki_rules.registry import load_registry


def normalize_text(text: str) -> str:
    txt = unicodedata.normalize("NFC", text or "")
    txt = re.sub(r"\s+", " ", txt).strip().lower()
    return txt


def _ngrams(text: str) -> Counter:
    norm = normalize_text(text)
    if not norm:
        return Counter()
    feats: Counter = Counter()
    # Word unigrams + bigrams
    words = re.findall(r"[\w\u0900-\u097F]+", norm)
    for w in words:
        feats[f"w:{w}"] += 1.5
    for a, b in zip(words, words[1:]):
        feats[f"w2:{a}_{b}"] += 2.0
    # Phonetic / nasal normalization tokens (handles Whisper ASR variants like सांस/साँस)
    phon = norm.replace("ँ", "ं").replace("़", "")
    for pw in re.findall(r"[\w\u0900-\u097F]+", phon):
        feats[f"p:{pw}"] += 0.8
    # Character 3..5-grams (handles Hindi inflection, dialect endings, and Hinglish typos)
    padded = f"^{norm}$"
    for n in (3, 4, 5):
        if len(padded) >= n:
            for i in range(len(padded) - n + 1):
                feats[f"c{n}:{padded[i:i+n]}"] += 0.6
    return feats


@dataclass
class TenantProfile:
    """Isolated per-user / per-household state."""
    household_id: str
    preferred_dialect: str | None = None
    opt_out: bool = False
    consent_neighbour_asha: bool = False
    asr_hints: list[str] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)


class TenantMemoryStore:
    """Strict multi-tenant store partitioned by household_id."""

    def __init__(self) -> None:
        self._tenants: dict[str, TenantProfile] = {}

    def register_user(
        self,
        household_id: str,
        *,
        preferred_dialect: str | None = None,
        opt_out: bool = False,
        consent_neighbour_asha: bool = False,
        asr_hints: list[str] | None = None,
    ) -> TenantProfile:
        if not household_id:
            raise ValueError("household_id is required for tenant isolation.")
        prof = self._tenants.get(household_id)
        if prof is None:
            prof = TenantProfile(
                household_id=household_id,
                preferred_dialect=preferred_dialect,
                opt_out=opt_out,
                consent_neighbour_asha=consent_neighbour_asha,
                asr_hints=list(asr_hints or []),
            )
            self._tenants[household_id] = prof
        else:
            if preferred_dialect is not None:
                prof.preferred_dialect = preferred_dialect
            prof.opt_out = opt_out
            prof.consent_neighbour_asha = consent_neighbour_asha
            if asr_hints:
                prof.asr_hints = list(dict.fromkeys(prof.asr_hints + list(asr_hints)))
        return prof

    def get_user_context(self, household_id: str) -> dict[str, Any]:
        """Return ONLY this household's isolated personalization & longitudinal context."""
        prof = self._tenants.get(household_id)
        if prof is None:
            return {
                "household_id": household_id,
                "known_user": False,
                "preferred_dialect": None,
                "opt_out": False,
                "consent_neighbour_asha": False,
                "prior_checkins": 0,
                "prior_unreachable_streak": 0,
                "last_status": None,
                "asr_hints": [],
            }
        streak = 0
        for h in reversed(prof.history):
            if h.get("status") == "UNREACHABLE":
                streak += 1
            else:
                break
        return {
            "household_id": prof.household_id,
            "known_user": True,
            "preferred_dialect": prof.preferred_dialect,
            "opt_out": prof.opt_out,
            "consent_neighbour_asha": prof.consent_neighbour_asha,
            "prior_checkins": len(prof.history),
            "prior_unreachable_streak": streak,
            "last_status": prof.history[-1]["status"] if prof.history else None,
            "asr_hints": list(prof.asr_hints),
        }

    def record_checkin(self, household_id: str, assessment: dict[str, Any], detected_flags: list[str] | None = None) -> None:
        prof = self._tenants.setdefault(household_id, TenantProfile(household_id=household_id))
        prof.history.append({
            "status": assessment.get("status"),
            "matched_rule_ids": list(assessment.get("matched_rule_ids") or []),
            "flags": list(detected_flags or []),
        })


class HybridTuneRAG:
    """TF-IDF hybrid word+char n-gram retriever over split='tune' exemplars ONLY."""

    def __init__(self, tune_items: list[dict[str, Any]], star_traces: dict[str, dict[str, Any]] | None = None) -> None:
        self.items: list[dict[str, Any]] = []
        self.star_traces = star_traces or {}
        df: Counter = Counter()
        raw_vecs: list[Counter] = []
        for it in tune_items:
            if it.get("split") != "tune":
                raise ValueError(f"Data leakage guard: non-tune item {it.get('id')} passed to HybridTuneRAG.")
            txt = it.get("text", "")
            if not txt.strip():
                continue
            tf = _ngrams(txt)
            self.items.append(it)
            raw_vecs.append(tf)
            for k in tf:
                df[k] += 1

        n_docs = max(1, len(self.items))
        self.idf: dict[str, float] = {
            k: math.log((1.0 + n_docs) / (1.0 + c)) + 1.0 for k, c in df.items()
        }
        self.doc_vecs: list[tuple[dict[str, float], float]] = []
        self._postings: dict[str, list[int]] = {}
        for idx, tf in enumerate(raw_vecs):
            vec = {k: v * self.idf[k] for k, v in tf.items()}
            norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
            self.doc_vecs.append((vec, norm))
            for k in vec:
                self._postings.setdefault(k, []).append(idx)

    def _query_vec(self, text: str) -> tuple[dict[str, float], float]:
        tf = _ngrams(text)
        vec = {k: v * self.idf.get(k, 1.0) for k, v in tf.items() if k in self.idf}
        norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        return vec, norm

    def retrieve(
        self,
        transcript: str,
        *,
        top_k: int = 5,
        preferred_dialect: str | None = None,
        min_sim: float = 0.08,
    ) -> list[dict[str, Any]]:
        qvec, qnorm = self._query_vec(transcript)
        if not qvec:
            return []
        dots: dict[int, float] = {}
        for k, qw in qvec.items():
            for idx in self._postings.get(k, ()):
                dots[idx] = dots.get(idx, 0.0) + qw * self.doc_vecs[idx][0][k]

        scored = []
        dial_hint = normalize_text(preferred_dialect or "")
        for idx, dot in dots.items():
            if dot <= 0.0:
                continue
            _, dnorm = self.doc_vecs[idx]
            sim = dot / (qnorm * dnorm)
            item = self.items[idx]
            # Mild personalization boost when exemplar matches user's dialect flag/category
            if dial_hint and ("dialect" in item["gold"].get("flags", []) or dial_hint in normalize_text(item.get("note", ""))):
                sim = min(1.0, sim * 1.08)
            if sim >= min_sim:
                scored.append((sim, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for sim, item in scored[:top_k]:
            entry = {
                "id": item["id"],
                "similarity": round(sim, 4),
                "text": item["text"],
                "category": item["category"],
                "gold": item["gold"],
            }
            if item["id"] in self.star_traces:
                entry["star_rationale"] = self.star_traces[item["id"]]["rationale"]
            results.append(entry)
        return results

    @staticmethod
    def retrieve_approved_policies(registry_path: str | None = None) -> list[dict[str, Any]]:
        """Return ONLY clinician/official APPROVED advice/emergency rows (currently empty)."""
        reg = load_registry(registry_path)
        return [
            r for r in reg.get("rules", [])
            if r.get("kind") in ("ADVICE", "EMERGENCY") and r.get("review_status") == "APPROVED"
        ]
