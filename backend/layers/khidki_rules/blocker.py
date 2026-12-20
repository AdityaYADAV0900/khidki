# -*- coding: utf-8 -*-
"""Advice blocker: refuses unapproved medical/safety/emergency advice."""
from .registry import get_rule_map


def block_advice(text: str = "") -> dict:
    """Always block free-text advice requests unless explicitly served by an APPROVED registry rule."""
    return {
        "advice_status": "NO_APPROVED_RULE",
        "advice_text": None,
        "reason": "No clinician/official-approved advice rule is active for free-text queries.",
    }


def get_advice(rule_ids: list[str], registry_path: str | None = None) -> str | None:
    """Return verbatim approved advice text ONLY for APPROVED ADVICE/EMERGENCY rows (currently none)."""
    rmap = get_rule_map(registry_path)
    for rid in rule_ids:
        row = rmap.get(rid)
        if (
            row
            and row.get("kind") in ("ADVICE", "EMERGENCY")
            and row.get("review_status") == "APPROVED"
        ):
            txt = row.get("approved_text") or row.get("excerpt")
            if txt:
                return txt
    return None
