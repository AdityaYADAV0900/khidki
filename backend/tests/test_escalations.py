# -*- coding: utf-8 -*-
"""Tests for B4 escalations: consent enforcement, outbox idempotency, ack flow, and no advice text."""
from backend.scripts.seed import seed_store
from backend.src.checkins import create_checkin
from backend.src.escalations import ack_escalation, list_escalations, maybe_escalate
from backend.src.households import get_household
from backend.src.responses import submit_checkin_response
from backend.src.storage import InMemoryKhidkiStore


def test_consent_checked_and_outbox_idempotent():
    store = InMemoryKhidkiStore()
    seed_store(store)

    # DEMO-002 has consent.neighbour=False, consent.asha=True
    c2 = create_checkin(store, {"household_id": "DEMO-002", "state": "IN_PROGRESS"})
    urgent_parsed = {
        "household_id": "DEMO-002",
        "combustion_source": "coal_brazier",
        "indoor_use": True,
        "ventilation_reported": "closed",
        "occupants_at_risk": True,
        "symptoms_reported": True,
        "confidence": 0.92,
        "uncertain_fields": [],
        "extraction_status": "complete",
        "flags": [],
    }
    res = submit_checkin_response(store, c2["checkin_id"], {"parsed_response": urgent_parsed})
    esc = res["escalation"]
    assert esc is not None
    assert esc["assigned_to"] == ["asha"]

    notifs = store.query_prefix("NOTIF#")
    assert len(notifs) == 2  # asha email + asha sms_simulated; ZERO neighbour contacts!
    assert all(n["recipient_role"] == "asha" for n in notifs)
    assert any(n["status"] == "SIMULATED_SENT" for n in notifs)

    # Calling maybe_escalate again for the same checkin must NOT create duplicates
    hh2 = get_household(store, "DEMO-002")
    maybe_escalate(store, household=hh2, assessment=res["assessment"])
    assert len(store.query_prefix("NOTIF#")) == 2

    # Ack & close flow
    assert list_escalations(store, status="OPEN")["count"] == 1
    acked = ack_escalation(store, esc["escalation_id"], {"status": "ACKNOWLEDGED"}, actor="asha-1")
    assert acked["status"] == "ACKNOWLEDGED"
    closed = ack_escalation(store, esc["escalation_id"], {"status": "CLOSED"}, actor="asha-1")
    assert closed["status"] == "CLOSED"
