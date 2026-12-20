# -*- coding: utf-8 -*-
"""Optional Hardware Sensor Companion Hook (strictly separated from conversational triage)."""
from __future__ import annotations

from typing import Any

from .models import ApiError, new_id, now_ist_iso
from .presence import enqueue_nami_event
from .storage import InMemoryKhidkiStore


def record_sensor_reading(store: InMemoryKhidkiStore, household_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Store an external CO/O2 sensor reading (IoT webhook) separately from conversational rules."""
    if not household_id:
        raise ApiError(400, "validation_error", "household_id is required.")
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")

    co_ppm = payload.get("co_ppm")
    o2_pct = payload.get("o2_pct")
    if co_ppm is None and o2_pct is None:
        raise ApiError(400, "validation_error", "co_ppm or o2_pct sensor value is required.")

    try:
        co_val = float(co_ppm) if co_ppm is not None else None
        o2_val = float(o2_pct) if o2_pct is not None else None
    except (TypeError, ValueError):
        raise ApiError(400, "validation_error", "co_ppm and o2_pct must be numeric.")

    sid = new_id("SEN")
    ts = now_ist_iso()
    alert = bool((co_val is not None and co_val >= 35.0) or (o2_val is not None and o2_val <= 19.5))
    rec = {
        "reading_id": sid,
        "household_id": household_id,
        "device_id": str(payload.get("device_id") or "esp32-sensor"),
        "co_ppm": co_val,
        "o2_pct": o2_val,
        "sensor_alert": alert,
        "source": "external_hardware_sensor",
        "recorded_at": ts,
    }
    store.put_item(f"SENSOR#{household_id}", f"{ts}#{sid}", rec)
    if alert:
        msg = (
            f"Hardware Sensor Alert ({rec['device_id']}): elevated CO ({co_val} ppm) or low oxygen ({o2_val}%). "
            f"Move to fresh open air immediately and open all doors and windows."
        )
        enqueue_nami_event(store, household_id, prompt_hindi=msg, checkin_id=sid, reason="hardware_sensor_alert")
    store.write_audit(actor="hardware_sensor", action="SENSOR_READING", entity=sid, detail={"household_id": household_id, "co_ppm": co_val, "o2_pct": o2_val, "alert": alert})
    return rec


def get_sensor_readings(store: InMemoryKhidkiStore, household_id: str, *, limit: int = 20) -> dict[str, Any]:
    rows = store.query_pk(f"SENSOR#{household_id}")
    items = [{k: v for k, v in r.items() if k not in ("PK", "SK")} for r in rows][-limit:]
    return {"household_id": household_id, "items": items, "count": len(items)}
