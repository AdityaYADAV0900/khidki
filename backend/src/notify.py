# -*- coding: utf-8 -*-
"""Consent-gated notification outbox (SNS email + SIMULATED SMS; live AWS SNS deferred)."""
from __future__ import annotations

from typing import Any

from .models import new_id, now_ist_iso
from .storage import InMemoryKhidkiStore

# Fixed, approved-safe dispatch templates ONLY (no medical advice or unverified claims)
TEMPLATES = {
    "URGENT_FOLLOWUP": "KHIDKI ALERT: Household {household_id} (ward {ward_id}) requires urgent human follow-up (rules: {rules}).",
    "RISK_REPORTED": "KHIDKI NOTICE: Household {household_id} (ward {ward_id}) reported indoor combustion risk (rules: {rules}).",
    "UNREACHABLE": "KHIDKI NOTICE: Household {household_id} (ward {ward_id}) did not respond after configured attempts.",
    "UNKNOWN": "KHIDKI NOTICE: Household {household_id} (ward {ward_id}) has an incomplete check-in requiring follow-up.",
}


def dispatch_outbox(
    store: InMemoryKhidkiStore,
    *,
    escalation_id: str,
    household: dict[str, Any],
    status: str,
    rule_ids: list[str],
    recipient_role: str,
    channel: str,
) -> dict[str, Any] | None:
    """Create an idempotent outbox record; never contacts without consent, SMS marked SIMULATED."""
    consent = household.get("consent") or {}
    if recipient_role == "asha" and not consent.get("asha", False):
        return None
    if recipient_role == "neighbour" and not consent.get("neighbour", False):
        return None

    idem_key = f"{escalation_id}#{channel}#{recipient_role}"
    pk = f"NOTIF#{idem_key}"
    existing = store.get_item(pk, "META")
    if existing is not None:
        return existing  # idempotent: never send duplicate

    tmpl = TEMPLATES.get(status, TEMPLATES["UNKNOWN"])
    body = tmpl.format(
        household_id=household["household_id"],
        ward_id=household["ward_id"],
        rules=",".join(rule_ids),
    )

    delivery_status = "SIMULATED_SENT" if channel == "sms_simulated" else "OUTBOX_PENDING_AWS_SNS"
    rec = {
        "notification_id": new_id("NTF"),
        "idempotency_key": idem_key,
        "escalation_id": escalation_id,
        "household_id": household["household_id"],
        "recipient_role": recipient_role,
        "channel": channel,
        "status": delivery_status,
        "message_text": body,
        "payload_ref": f"outbox://{idem_key}",
        "created_at": now_ist_iso(),
    }
    store.put_item(pk, "META", rec, condition_absent=True)
    store.write_audit(
        actor="notify",
        action="OUTBOX_DISPATCH",
        entity=pk,
        rule_ids=rule_ids,
        detail={"channel": channel, "recipient_role": recipient_role, "status": delivery_status},
    )
    return rec
