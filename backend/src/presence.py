# -*- coding: utf-8 -*-
"""Household web-app presence tracking & in-app Nami event queue."""
from __future__ import annotations

import time
from typing import Any

from .models import ApiError, new_id, now_ist_iso
from .storage import InMemoryKhidkiStore

DEFAULT_TTL_SECONDS = 45.0


def set_presence(
    store: InMemoryKhidkiStore,
    household_id: str,
    *,
    online: bool = True,
    client: str = "webapp",
    now_epoch: float | None = None,
) -> dict[str, Any]:
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")
    now_ts = time.time() if now_epoch is None else float(now_epoch)
    rec = {
        "household_id": household_id,
        "online": bool(online),
        "client": client,
        "last_seen_epoch": now_ts,
        "last_seen_at": now_ist_iso(),
        "ttl_seconds": DEFAULT_TTL_SECONDS,
    }
    store.put_item(f"PRESENCE#{household_id}", "META", rec)
    return {
        "household_id": household_id,
        "online_in_webapp": is_online(store, household_id, now_epoch=now_ts),
        "last_seen_at": rec["last_seen_at"],
        "client": client,
    }


def is_online(store: InMemoryKhidkiStore, household_id: str, *, now_epoch: float | None = None) -> bool:
    rec = store.get_item(f"PRESENCE#{household_id}", "META")
    if not rec or not rec.get("online"):
        return False
    now_ts = time.time() if now_epoch is None else float(now_epoch)
    ttl = float(rec.get("ttl_seconds", DEFAULT_TTL_SECONDS))
    return (now_ts - float(rec.get("last_seen_epoch", 0.0))) <= ttl


def list_presence(store: InMemoryKhidkiStore, *, now_epoch: float | None = None) -> dict[str, Any]:
    households = store.query_prefix("HOUSEHOLD#", sk_exact="META")
    out = []
    for hh in households:
        hid = hh["household_id"]
        rec = store.get_item(f"PRESENCE#{hid}", "META") or {}
        out.append({
            "household_id": hid,
            "display_name": hh.get("display_name", hid),
            "ward_id": hh.get("ward_id"),
            "online_in_webapp": is_online(store, hid, now_epoch=now_epoch),
            "last_seen_at": rec.get("last_seen_at"),
        })
    return {"items": out, "count": len(out)}


def enqueue_nami_event(
    store: InMemoryKhidkiStore,
    household_id: str,
    *,
    prompt_hindi: str,
    checkin_id: str,
    reason: str = "scheduled_checkin",
) -> dict[str, Any]:
    eid = new_id("NAMI")
    ev = {
        "event_id": eid,
        "household_id": household_id,
        "checkin_id": checkin_id,
        "reason": reason,
        "prompt_hindi": prompt_hindi,
        "delivered": False,
        "created_at": now_ist_iso(),
    }
    store.put_item(f"NAMIEV#{household_id}", f"{ev['created_at']}#{eid}", ev)
    return ev


def poll_nami_events(store: InMemoryKhidkiStore, household_id: str, *, mark_delivered: bool = True) -> list[dict[str, Any]]:
    rows = store.query_pk(f"NAMIEV#{household_id}")
    pending = []
    for r in rows:
        if not r.get("delivered"):
            pending.append({k: v for k, v in r.items() if k not in ("PK", "SK")})
            if mark_delivered:
                r["delivered"] = True
                store.put_item(r["PK"], r["SK"], r)
    return pending
