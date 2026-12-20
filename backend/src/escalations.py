# -*- coding: utf-8 -*-
"""Escalations workflow (B4): consent-checked ASHA/neighbour/dashboard escalations + ack."""
from __future__ import annotations

from typing import Any

from .models import ApiError, ESCALATION_STATUSES, new_id, now_ist_iso
from .notify import dispatch_outbox
from .storage import InMemoryKhidkiStore


def _strip(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k not in ("PK", "SK", "GSI1PK", "GSI1SK")}


def maybe_escalate(
    store: InMemoryKhidkiStore,
    *,
    household: dict[str, Any],
    assessment: dict[str, Any],
    actor: str = "system",
) -> dict[str, Any] | None:
    """Create escalation & consent-gated notifications for non-safe assessments."""
    status = assessment["status"]
    if status == "NO_HAZARD_REPORTED":
        return None

    level = "HIGH" if status == "URGENT_FOLLOWUP" else "FOLLOWUP"
    esc_id = f"ESC-{assessment['checkin_id']}"  # deterministic per check-in for idempotency
    pk = f"ESC#{esc_id}"

    existing = store.get_item(pk, "META")
    if existing is not None:
        return _strip(existing)

    assigned: list[str] = []
    consent = household.get("consent") or {}
    if status == "URGENT_FOLLOWUP":
        if consent.get("asha", False):
            assigned.append("asha")
        if consent.get("neighbour", False):
            assigned.append("neighbour")
    if not assigned:
        assigned.append("ward_admin_dashboard")

    esc = {
        "escalation_id": esc_id,
        "household_id": household["household_id"],
        "ward_id": household["ward_id"],
        "checkin_id": assessment["checkin_id"],
        "assessment_id": assessment["assessment_id"],
        "triage_status": status,
        "level": level,
        "status": "OPEN",
        "assigned_to": assigned,
        "created_at": now_ist_iso(),
        "acked_at": None,
        "acked_by": None,
    }
    store.put_item(pk, "META", esc, condition_absent=True)

    # Dispatch consent-gated notifications for URGENT_FOLLOWUP (and dashboard outbox for others)
    dispatched: list[dict[str, Any]] = []
    if status == "URGENT_FOLLOWUP":
        for role in ("asha", "neighbour"):
            for ch in ("email", "sms_simulated"):
                ntf = dispatch_outbox(
                    store,
                    escalation_id=esc_id,
                    household=household,
                    status=status,
                    rule_ids=assessment["matched_rule_ids"],
                    recipient_role=role,
                    channel=ch,
                )
                if ntf is not None:
                    dispatched.append(ntf)
    else:
        ntf = dispatch_outbox(
            store,
            escalation_id=esc_id,
            household=household,
            status=status,
            rule_ids=assessment["matched_rule_ids"],
            recipient_role="ward_admin",
            channel="outbox",
        )
        if ntf is not None:
            dispatched.append(ntf)

    store.write_audit(
        actor=actor,
        action="CREATE_ESCALATION",
        entity=pk,
        rule_ids=assessment["matched_rule_ids"],
        detail={"level": level, "assigned_to": assigned, "notifications": len(dispatched)},
    )
    out = _strip(esc)
    out["notifications_count"] = len(dispatched)
    return out


def list_escalations(store: InMemoryKhidkiStore, *, status: str | None = None) -> dict[str, Any]:
    if status and status not in ESCALATION_STATUSES:
        raise ApiError(400, "validation_error", f"Invalid escalation status {status!r}.")
    rows = store.query_prefix("ESC#", sk_exact="META")
    items = [_strip(r) for r in rows if not status or r.get("status") == status]
    return {"items": items, "count": len(items)}


def ack_escalation(
    store: InMemoryKhidkiStore,
    escalation_id: str,
    payload: dict[str, Any] | None = None,
    *,
    actor: str = "responder",
) -> dict[str, Any]:
    pk = f"ESC#{escalation_id}"
    esc = store.get_item(pk, "META")
    if esc is None:
        raise ApiError(404, "not_found", f"Escalation {escalation_id!r} not found.")
    target = str((payload or {}).get("status") or "ACKNOWLEDGED").strip()
    if target not in ("ACKNOWLEDGED", "CLOSED"):
        raise ApiError(400, "validation_error", f"Invalid ack status {target!r}.")
    esc["status"] = target
    esc["acked_at"] = now_ist_iso()
    esc["acked_by"] = actor
    store.put_item(pk, "META", esc)
    store.write_audit(actor=actor, action="ACK_ESCALATION", entity=pk, detail={"status": target})
    return _strip(esc)
