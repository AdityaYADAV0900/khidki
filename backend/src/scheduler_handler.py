# -*- coding: utf-8 -*-
"""Bedtime / ward-batch check-in scheduler handler (EventBridge Scheduler target; AWS rule pending)."""
from __future__ import annotations

from typing import Any

from .checkins import create_checkin
from .storage import InMemoryKhidkiStore


def schedule_ward_checkins(
    store: InMemoryKhidkiStore,
    *,
    ward_id: str | None = None,
    actor: str = "scheduler",
) -> dict[str, Any]:
    """Create SCHEDULED check-in sessions for all consenting households in a ward."""
    households = store.query_prefix("HOUSEHOLD#", sk_exact="META")
    created: list[dict[str, Any]] = []
    skipped_optout: list[str] = []

    for hh in households:
        if ward_id and hh.get("ward_id") != ward_id:
            continue
        if not hh["consent"].get("call", False):
            skipped_optout.append(hh["household_id"])
            continue
        chk = create_checkin(store, {"household_id": hh["household_id"], "state": "SCHEDULED"}, actor=actor)
        created.append(chk)

    return {
        "scheduled_count": len(created),
        "skipped_optout": skipped_optout,
        "checkins": created,
    }
