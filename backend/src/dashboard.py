# -*- coding: utf-8 -*-
"""Dashboard queries (B5): summary counts & tonight's follow-up list via GSI1."""
from __future__ import annotations

from collections import Counter
from typing import Any

from .models import STATUSES, today_ist
from .storage import InMemoryKhidkiStore

AT_RISK_STATUSES = ("URGENT_FOLLOWUP", "RISK_REPORTED", "UNKNOWN", "UNREACHABLE")


def get_summary(store: InMemoryKhidkiStore, *, ward_id: str, date_str: str | None = None) -> dict[str, Any]:
    d = date_str or today_ist()
    rows = store.query_gsi1(f"WARD#{ward_id}", f"TONIGHT#{d}#")
    counts = {s: 0 for s in sorted(STATUSES)}
    for r in rows:
        st = r.get("status")
        if st in counts:
            counts[st] += 1
    return {
        "ward_id": ward_id,
        "date": d,
        "total": sum(counts.values()),
        "counts": counts,
    }


def get_households_at_risk(store: InMemoryKhidkiStore, *, ward_id: str, date_str: str | None = None) -> dict[str, Any]:
    d = date_str or today_ist()
    items: list[dict[str, Any]] = []
    # Query in priority order: URGENT_FOLLOWUP -> RISK_REPORTED -> UNKNOWN -> UNREACHABLE
    for st in AT_RISK_STATUSES:
        rows = store.query_gsi1(f"WARD#{ward_id}", f"TONIGHT#{d}#{st}#")
        for r in rows:
            hh = store.get_item(f"HOUSEHOLD#{r['household_id']}", "META") or {}
            items.append({
                "household_id": r["household_id"],
                "display_name": hh.get("display_name", r["household_id"]),
                "phone_masked": hh.get("phone_masked", ""),
                "ward_id": ward_id,
                "status": r["status"],
                "matched_rule_ids": r.get("matched_rule_ids", []),
                "assessment_id": r.get("assessment_id"),
                "updated_at": r.get("updated_at"),
            })
    return {"ward_id": ward_id, "date": d, "items": items, "count": len(items)}
