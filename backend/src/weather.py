# -*- coding: utf-8 -*-
"""Weather / cold-wave alert ingest (B5): manual admin/scheduler POST fallback."""
from __future__ import annotations

from typing import Any

from .models import ApiError, new_id, now_ist_iso, today_ist
from .storage import InMemoryKhidkiStore


def ingest_weather_alert(store: InMemoryKhidkiStore, payload: dict[str, Any], *, actor: str = "admin") -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    severity = str(payload.get("severity") or "").strip()
    if not severity:
        raise ApiError(400, "validation_error", "severity is required.")
    regions = payload.get("regions")
    if not isinstance(regions, list) or not regions:
        raise ApiError(400, "validation_error", "regions must be a non-empty list.")

    d = today_ist()
    aid = new_id("ALR")
    rec = {
        "alert_id": aid,
        "date": d,
        "source": str(payload.get("source") or "manual_admin_fallback"),
        "severity": severity,
        "regions": [str(r) for r in regions],
        "valid_from": str(payload.get("valid_from") or now_ist_iso()),
        "valid_to": str(payload.get("valid_to") or ""),
        "manual": bool(payload.get("manual", True)),
        "created_at": now_ist_iso(),
    }
    store.put_item(f"ALERT#{d}#{aid}", "META", rec)
    store.write_audit(actor=actor, action="INGEST_WEATHER_ALERT", entity=aid, detail={"severity": severity, "regions": rec["regions"]})
    return rec


def has_active_cold_wave(store: InMemoryKhidkiStore) -> dict[str, Any]:
    """Return active cold-wave alert metadata for dynamic check-in scheduling."""
    d = today_ist()
    rows = store.query_prefix(f"ALERT#{d}#", sk_exact="META")
    if not rows:
        rows = store.query_prefix("ALERT#", sk_exact="META")
    severe = [r for r in rows if str(r.get("severity") or "").upper() in ("COLD_WAVE", "SEVERE", "HIGH", "EXTREME_COLD")]
    latest = severe[-1] if severe else (rows[-1] if rows else None)
    return {
        "active": bool(latest),
        "severe": bool(severe),
        "severity": (latest or {}).get("severity"),
        "regions": (latest or {}).get("regions") or [],
    }
