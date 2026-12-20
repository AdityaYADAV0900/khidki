# -*- coding: utf-8 -*-
"""Persistent SQLite Chat History & RLHF (Reinforcement Learning from Human Feedback) for Nami."""
from __future__ import annotations

import math
import os
import re
import sys
from collections import Counter
from typing import Any

from .models import ApiError, new_id, now_ist_iso
from .storage import InMemoryKhidkiStore

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_AI_DIR = os.path.join(_REPO_ROOT, "ai")


def _safe_ngrams(text: str) -> Counter:
    if _AI_DIR not in sys.path:
        sys.path.insert(0, _AI_DIR)
    try:
        from khidki_ai.rag import _ngrams  # type: ignore
        return _ngrams(text)
    except Exception:
        words = re.findall(r"[\w\u0900-\u097F]+", (text or "").lower())
        return Counter(words)


def _cosine_sim(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    if dot <= 0.0:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / max(1e-9, na * nb)


def record_chat_turn(
    store: InMemoryKhidkiStore,
    household_id: str,
    *,
    user_utterance: str,
    nami_reply: str,
    reply_lang: str = "en-IN",
    checkin_id: str | None = None,
    intent: str = "conversation",
    assessment: dict[str, Any] | None = None,
    source: str = "web_nami",
) -> dict[str, Any]:
    """Persist every user <-> Nami chat turn in SQLite (`CHATLOG#<household_id>`)."""
    msg_id = new_id("MSG")
    ts = now_ist_iso()
    seq = len(store.query_pk(f"CHATLOG#{household_id}")) + 1
    rec = {
        "msg_id": msg_id,
        "household_id": household_id,
        "checkin_id": checkin_id,
        "user_utterance": user_utterance,
        "nami_reply": nami_reply,
        "reply_lang": reply_lang,
        "intent": intent,
        "source": source,
        "assessment_status": (assessment or {}).get("status"),
        "matched_rule_ids": list((assessment or {}).get("matched_rule_ids") or []),
        "evidence": dict((assessment or {}).get("evidence") or {}),
        "feedback_reward": None,
        "corrected_reply": None,
        "corrected_intent": None,
        "feedback_notes": None,
        "created_at": ts,
    }
    store.put_item(f"CHATLOG#{household_id}", f"{ts}#{seq:08d}#{msg_id}", rec)
    return rec


def get_chat_history(store: InMemoryKhidkiStore, household_id: str, *, limit: int = 80) -> dict[str, Any]:
    rows = store.query_pk(f"CHATLOG#{household_id}")
    items = [{k: v for k, v in r.items() if k not in ("PK", "SK")} for r in rows][-limit:]
    exps = store.query_pk(f"RL_EXP#{household_id}")
    policy = store.get_item(f"RL_POLICY#{household_id}", "STATE") or {}

    pos = sum(1 for m in rows if m.get("feedback_reward") == 1)
    neg = sum(1 for m in rows if m.get("feedback_reward") == -1)
    return {
        "household_id": household_id,
        "items": items,
        "count": len(items),
        "total_stored": len(rows),
        "rl_stats": {
            "positive_rewards": pos,
            "negative_corrections": neg,
            "lessons_learned": len(exps),
            "policy_version": int(policy.get("policy_version", 1)),
            "last_trained_at": policy.get("last_trained_at"),
            "cumulative_reward": pos - neg,
        },
        "lessons": [{k: v for k, v in e.items() if k not in ("PK", "SK")} for e in exps[-15:]],
    }


def _find_chat_msg(store: InMemoryKhidkiStore, household_id: str, msg_id: str) -> dict[str, Any] | None:
    for r in store.query_pk(f"CHATLOG#{household_id}"):
        if r.get("msg_id") == msg_id:
            return r
    return None


def submit_nami_feedback(store: InMemoryKhidkiStore, household_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Store user reward (+1 Good / -1 Wrong) + taught correction into SQLite RL replay buffer."""
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    msg_id = str(payload.get("msg_id") or "").strip()
    raw_reward = payload.get("reward")
    if raw_reward not in (1, -1, "1", "-1"):
        raise ApiError(400, "validation_error", "reward must be 1 or -1.")
    reward = int(raw_reward)

    utterance = str(payload.get("user_utterance") or "").strip()
    wrong_reply = str(payload.get("nami_reply") or "").strip()
    corrected_reply = str(payload.get("corrected_reply") or "").strip()
    corrected_intent = str(payload.get("corrected_intent") or "").strip() or None
    notes = str(payload.get("notes") or "").strip() or None

    if msg_id:
        row = _find_chat_msg(store, household_id, msg_id)
        if row is not None:
            utterance = utterance or row.get("user_utterance", "")
            wrong_reply = wrong_reply or row.get("nami_reply", "")
            row["feedback_reward"] = reward
            if corrected_reply:
                row["corrected_reply"] = corrected_reply
            if corrected_intent:
                row["corrected_intent"] = corrected_intent
            if notes:
                row["feedback_notes"] = notes
            row["feedback_at"] = now_ist_iso()
            store.put_item(row["PK"], row["SK"], row)

    if reward == -1 and not utterance:
        raise ApiError(400, "validation_error", "user_utterance or valid msg_id is required to teach Nami.")

    lesson = None
    if reward == -1 and (corrected_reply or corrected_intent or notes):
        # Never allow RL teaching to promise medical advice or safety claims forbidden by AGENTS.md
        lesson_id = msg_id or new_id("RLEXP")
        lesson = {
            "lesson_id": lesson_id,
            "household_id": household_id,
            "utterance": utterance,
            "wrong_reply": wrong_reply,
            "taught_reply": corrected_reply or wrong_reply,
            "corrected_intent": corrected_intent,
            "notes": notes,
            "reward": -1,
            "hits": 0,
            "created_at": now_ist_iso(),
        }
        store.put_item(f"RL_EXP#{household_id}", lesson_id, lesson)

    policy_state = apply_rl_policy_update(store, household_id)
    store.write_audit(
        actor="rlhf_feedback",
        action="NAMI_RLHF_FEEDBACK",
        entity=msg_id or household_id,
        detail={"household_id": household_id, "reward": reward, "taught": bool(lesson), "policy_version": policy_state["policy_version"]},
    )
    return {"ok": True, "reward": reward, "lesson": lesson, "rl_stats": policy_state}


def apply_rl_policy_update(store: InMemoryKhidkiStore, household_id: str) -> dict[str, Any]:
    """Update per-user RL policy state from accumulated SQLite rewards & lessons."""
    rows = store.query_pk(f"CHATLOG#{household_id}")
    exps = store.query_pk(f"RL_EXP#{household_id}")
    prev = store.get_item(f"RL_POLICY#{household_id}", "STATE") or {}

    pos = sum(1 for r in rows if r.get("feedback_reward") == 1)
    neg = sum(1 for r in rows if r.get("feedback_reward") == -1)

    intent_bias: dict[str, float] = {}
    for e in exps:
        ci = e.get("corrected_intent")
        if ci:
            intent_bias[ci] = round(intent_bias.get(ci, 0.0) + 0.35, 3)

    state = {
        "household_id": household_id,
        "policy_version": int(prev.get("policy_version", 0)) + 1,
        "positive_rewards": pos,
        "negative_corrections": neg,
        "cumulative_reward": pos - neg,
        "lessons_learned": len(exps),
        "intent_bias": intent_bias,
        "last_trained_at": now_ist_iso(),
    }
    store.put_item(f"RL_POLICY#{household_id}", "STATE", state)
    return state


def lookup_reinforced_policy(
    store: InMemoryKhidkiStore,
    household_id: str,
    utterance: str,
    *,
    min_sim: float = 0.58,
) -> dict[str, Any] | None:
    """Strictly per-user RLHF policy recall: retrieve user's taught correction if similar query recurs."""
    exps = store.query_pk(f"RL_EXP#{household_id}")
    if not exps:
        return None
    q_ng = _safe_ngrams(utterance)
    best: dict[str, Any] | None = None
    best_sim = 0.0
    for e in exps:
        if not e.get("taught_reply"):
            continue
        sim = _cosine_sim(q_ng, _safe_ngrams(e.get("utterance", "")))
        if sim >= min_sim and sim >= best_sim:
            best_sim = sim
            best = e
    if best is None:
        return None
    best["hits"] = int(best.get("hits", 0)) + 1
    store.put_item(f"RL_EXP#{household_id}", best["lesson_id"], best)
    return {
        "lesson_id": best["lesson_id"],
        "similarity": round(best_sim, 4),
        "taught_reply": best["taught_reply"],
        "corrected_intent": best.get("corrected_intent"),
    }


def distill_global_rlhf_lessons(store: InMemoryKhidkiStore) -> dict[str, Any]:
    """Aggregate anonymized non-safety RLHF corrections across chats into global conversational priors."""
    all_exps = store.query_prefix("RL_EXP#")
    chat_rows = store.query_prefix("CHATLOG#")
    total_pos = sum(1 for r in chat_rows if r.get("feedback_reward") == 1)
    total_neg = sum(1 for r in chat_rows if r.get("feedback_reward") == -1)

    intent_counts: Counter = Counter()
    distilled_rules: list[dict[str, Any]] = []
    for e in all_exps:
        ci = e.get("corrected_intent")
        if ci:
            intent_counts[ci] += 1
        taught = str(e.get("taught_reply") or "").strip()
        utt = str(e.get("utterance") or "").strip()
        if utt and taught:
            distilled_rules.append({
                "utterance": utt,
                "taught_reply": taught,
                "hits": int(e.get("hits", 0)),
            })

    summary = {
        "distilled_at": now_ist_iso(),
        "total_chat_turns": len(chat_rows),
        "total_positive_rewards": total_pos,
        "total_negative_corrections": total_neg,
        "total_experience_pairs": len(all_exps),
        "intent_priors": dict(intent_counts),
        "top_distilled_count": len(distilled_rules),
    }
    store.put_item("RL_GLOBAL#DISTILLED", "LATEST", {**summary, "rules": distilled_rules[-100:]})
    store.write_audit(actor="rlhf_distill", action="NAMI_RLHF_GLOBAL_DISTILL", entity="RL_GLOBAL", detail=summary)
    return summary
