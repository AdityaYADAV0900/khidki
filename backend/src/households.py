# -*- coding: utf-8 -*-
"""Households APIs (B1): POST /api/v1/households, GET /api/v1/households, GET /api/v1/households/{id}."""
from __future__ import annotations

from typing import Any

from .mobile_bridge import save_mobile_target
from .models import ApiError, validate_household_create
from .storage import InMemoryKhidkiStore


def _strip_keys(item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k not in ("PK", "SK", "GSI1PK", "GSI1SK")}


def create_household(store: InMemoryKhidkiStore, payload: dict[str, Any], *, actor: str = "system") -> dict[str, Any]:
    hh = validate_household_create(payload)
    pk = f"HOUSEHOLD#{hh['household_id']}"
    ok = store.put_item(pk, "META", hh, condition_absent=True)
    if not ok:
        raise ApiError(409, "conflict", f"Household {hh['household_id']!r} already exists.")
    save_mobile_target(store, hh["household_id"], payload.get("phone"))
    store.write_audit(
        actor=actor,
        action="CREATE_HOUSEHOLD",
        entity=pk,
        detail={"ward_id": hh["ward_id"], "consent": hh["consent"]},
    )
    return _strip_keys(hh)


def get_household(store: InMemoryKhidkiStore, household_id: str) -> dict[str, Any]:
    pk = f"HOUSEHOLD#{household_id}"
    meta = store.get_item(pk, "META")
    if meta is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")
    assessments = store.query_pk(pk, "ASSESS#")
    latest = _strip_keys(assessments[-1])["assessment"] if assessments else None
    out = _strip_keys(meta)
    out["latest_assessment"] = latest
    return out


def list_households(
    store: InMemoryKhidkiStore,
    *,
    ward_id: str | None = None,
    q: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    rows = store.query_prefix("HOUSEHOLD#", sk_exact="META")
    results: list[dict[str, Any]] = []
    q_low = (q or "").strip().lower()

    for r in rows:
        if ward_id and r.get("ward_id") != ward_id:
            continue
        if q_low:
            hay = f"{r.get('household_id','')} {r.get('display_name','')}".lower()
            if q_low not in hay:
                continue
        assessments = store.query_pk(r["PK"], "ASSESS#")
        latest = assessments[-1]["assessment"] if assessments else None
        cur_status = latest["status"] if latest else None
        if status and cur_status != status:
            continue
        item = _strip_keys(r)
        item["latest_status"] = cur_status
        results.append(item)
    return {"items": results, "count": len(results)}
