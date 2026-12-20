# -*- coding: utf-8 -*-
"""Check-in session APIs & state machine (B2): SCHEDULED -> IN_PROGRESS -> COMPLETED | NO_RESPONSE."""
from __future__ import annotations

from typing import Any

from .models import ApiError, CHECKIN_STATES, new_id, now_ist_iso
from .storage import InMemoryKhidkiStore

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "SCHEDULED": {"IN_PROGRESS", "NO_RESPONSE"},
    "IN_PROGRESS": {"COMPLETED", "NO_RESPONSE", "IN_PROGRESS"},
    "COMPLETED": set(),
    "NO_RESPONSE": set(),
}


def _find_checkin(store: InMemoryKhidkiStore, checkin_id: str) -> dict[str, Any]:
    for row in store.items.values():
        if row.get("SK", "").startswith("CHECKIN#") and row.get("checkin_id") == checkin_id:
            return dict(row)
    raise ApiError(404, "not_found", f"Check-in {checkin_id!r} not found.")


def _strip(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k not in ("PK", "SK", "GSI1PK", "GSI1SK")}


def create_checkin(
    store: InMemoryKhidkiStore,
    payload: dict[str, Any],
    *,
    actor: str = "system",
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    hid = str(payload.get("household_id") or "").strip()
    if not hid:
        raise ApiError(400, "validation_error", "household_id is required.")
    hh = store.get_item(f"HOUSEHOLD#{hid}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {hid!r} not found.")
    if not hh["consent"].get("call", False):
        raise ApiError(403, "forbidden", f"Household {hid!r} has opted out of check-in calls.")

    initial_state = str(payload.get("state") or "SCHEDULED").strip()
    if initial_state not in ("SCHEDULED", "IN_PROGRESS"):
        raise ApiError(400, "validation_error", f"Invalid initial state {initial_state!r}.")

    cid = str(payload.get("checkin_id") or new_id("CHK"))
    ts = now_ist_iso()
    rec = {
        "checkin_id": cid,
        "household_id": hid,
        "ward_id": hh["ward_id"],
        "state": initial_state,
        "attempts": 0,
        "max_attempts": int(payload.get("max_attempts") or 3),
        "started_at": ts,
        "ended_at": None,
        "turns": [],
        "transcript": None,
        "parsed": None,
        "assessment": None,
    }
    store.put_item(f"HOUSEHOLD#{hid}", f"CHECKIN#{ts}#{cid}", rec)
    store.write_audit(actor=actor, action="CREATE_CHECKIN", entity=cid, detail={"household_id": hid, "state": initial_state})
    return rec


def get_checkin(store: InMemoryKhidkiStore, checkin_id: str) -> dict[str, Any]:
    return _strip(_find_checkin(store, checkin_id))


def transition_checkin(
    store: InMemoryKhidkiStore,
    checkin_id: str,
    target_state: str,
    *,
    actor: str = "system",
) -> dict[str, Any]:
    if target_state not in CHECKIN_STATES:
        raise ApiError(400, "validation_error", f"Invalid check-in state: {target_state!r}.")
    rec = _find_checkin(store, checkin_id)
    cur = rec["state"]
    if target_state not in ALLOWED_TRANSITIONS[cur]:
        raise ApiError(409, "conflict", f"Illegal check-in transition {cur} -> {target_state}.")
    rec["state"] = target_state
    if target_state in ("COMPLETED", "NO_RESPONSE"):
        rec["ended_at"] = now_ist_iso()
    store.put_item(rec["PK"], rec["SK"], rec)
    store.write_audit(actor=actor, action="TRANSITION_CHECKIN", entity=checkin_id, detail={"from": cur, "to": target_state})
    return _strip(rec)


def record_failed_attempt(
    store: InMemoryKhidkiStore,
    checkin_id: str,
    *,
    actor: str = "scheduler",
) -> dict[str, Any]:
    """Increment attempt count; on max_attempts (3) transition to NO_RESPONSE and mark no_response."""
    rec = _find_checkin(store, checkin_id)
    if rec["state"] in ("COMPLETED", "NO_RESPONSE"):
        raise ApiError(409, "conflict", f"Cannot record attempt in terminal state {rec['state']}.")
    rec["attempts"] = int(rec.get("attempts", 0)) + 1
    if rec["state"] == "SCHEDULED":
        rec["state"] = "IN_PROGRESS"
    reached_limit = rec["attempts"] >= int(rec.get("max_attempts", 3))
    if reached_limit:
        rec["state"] = "NO_RESPONSE"
        rec["ended_at"] = now_ist_iso()
    store.put_item(rec["PK"], rec["SK"], rec)
    store.write_audit(
        actor=actor,
        action="CHECKIN_ATTEMPT_MISSED",
        entity=checkin_id,
        detail={"attempts": rec["attempts"], "no_response": reached_limit},
    )
    return _strip(rec)
