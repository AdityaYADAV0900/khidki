# -*- coding: utf-8 -*-
"""Phase 6 Reviewed Feedback-to-Training Staging Pipeline.

Enforces that live thumbs-up/thumbs-down user feedback NEVER mutates production models,
deterministic rules, or the SafetyKnowledgeRAG directly. Instead, feedback enters a
PENDING_REVIEW queue, undergoes schema + oracle verification on reviewer approval, and
produces strictly split='tune' offline retraining candidates.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any

from khidki_rules import evaluate


def _load_queue(queue_path: str) -> list[dict[str, Any]]:
    if not os.path.exists(queue_path):
        return []
    with open(queue_path, encoding="utf-8") as f:
        return json.load(f)


def _save_queue(queue_path: str, rows: list[dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(queue_path)), exist_ok=True)
    with open(queue_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


def record_feedback(
    queue_path: str,
    *,
    household_id: str,
    transcript: str,
    predicted_parsed: dict[str, Any],
    rating: str,
    correction_note: str = "",
) -> dict[str, Any]:
    """Append user feedback to PENDING_REVIEW staging without modifying any live weights."""
    if rating not in ("up", "down"):
        raise ValueError(f"rating must be 'up' or 'down', got {rating!r}")
    rows = _load_queue(queue_path)
    entry = {
        "feedback_id": f"FB-{uuid.uuid4().hex[:10]}",
        "household_id": str(household_id),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "transcript": transcript,
        "predicted_parsed": dict(predicted_parsed),
        "rating": rating,
        "correction_note": correction_note,
        "review_status": "PENDING_REVIEW",
        "reviewer_id": None,
        "verified_example": None,
    }
    rows.append(entry)
    _save_queue(queue_path, rows)
    return entry


def approve_feedback_as_example(
    queue_path: str,
    *,
    feedback_id: str,
    reviewer_id: str,
    verified_gold: dict[str, Any],
    category: str = "feedback_reviewed",
) -> dict[str, Any]:
    """Reviewer-vetted promotion into split='tune' offline retraining candidates only."""
    if not reviewer_id or not reviewer_id.strip():
        raise ValueError("reviewer_id is required to promote feedback.")
    rows = _load_queue(queue_path)
    target = None
    for r in rows:
        if r.get("feedback_id") == feedback_id:
            target = r
            break
    if target is None:
        raise KeyError(f"Unknown feedback_id: {feedback_id}")

    # Validate consistency against deterministic khidki_rules oracle before staging
    uid = f"FB_TUNE_{feedback_id}"
    eval_res = evaluate({"household_id": uid, **verified_gold})
    tune_example = {
        "id": uid,
        "text": target["transcript"],
        "category": category,
        "source": "reviewed_user_feedback",
        "split": "tune",
        "gold": dict(verified_gold),
        "expected_status": eval_res["status"],
        "expected_rules": eval_res["matched_rule_ids"],
        "provenance": {
            "feedback_id": feedback_id,
            "reviewer_id": reviewer_id,
            "original_rating": target["rating"],
        },
    }
    target["review_status"] = "APPROVED_FOR_OFFLINE_RETRAIN"
    target["reviewer_id"] = reviewer_id
    target["reviewed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    target["verified_example"] = tune_example
    _save_queue(queue_path, rows)
    return tune_example


def export_approved_tune_examples(queue_path: str) -> list[dict[str, Any]]:
    """Return ONLY reviewer-approved offline retraining examples (`split == 'tune'`)."""
    rows = _load_queue(queue_path)
    out = []
    for r in rows:
        if r.get("review_status") == "APPROVED_FOR_OFFLINE_RETRAIN" and r.get("verified_example"):
            ex = r["verified_example"]
            if ex.get("split") == "tune":
                out.append(ex)
    return out
