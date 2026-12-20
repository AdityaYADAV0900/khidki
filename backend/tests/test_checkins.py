# -*- coding: utf-8 -*-
"""Tests for B2 check-in state machine, illegal transitions (409), 3-attempt limit, and scheduler."""
import pytest

from backend.src.checkins import create_checkin, record_failed_attempt, transition_checkin
from backend.src.households import create_household
from backend.src.models import ApiError
from backend.src.scheduler_handler import schedule_ward_checkins
from backend.src.storage import InMemoryKhidkiStore


def test_state_machine_and_illegal_transitions_409():
    store = InMemoryKhidkiStore()
    create_household(
        store,
        {"household_id": "H1", "ward_id": "W1", "phone": "+91-00000-00001", "consent": {"call": True, "neighbour": True, "asha": True}},
    )
    chk = create_checkin(store, {"household_id": "H1"})
    cid = chk["checkin_id"]
    assert chk["state"] == "SCHEDULED"

    # Cannot jump SCHEDULED -> COMPLETED directly
    with pytest.raises(ApiError) as illegal:
        transition_checkin(store, cid, "COMPLETED")
    assert illegal.value.status_code == 409

    prog = transition_checkin(store, cid, "IN_PROGRESS")
    assert prog["state"] == "IN_PROGRESS"

    done = transition_checkin(store, cid, "COMPLETED")
    assert done["state"] == "COMPLETED"

    # Cannot transition out of terminal state
    with pytest.raises(ApiError) as term:
        transition_checkin(store, cid, "NO_RESPONSE")
    assert term.value.status_code == 409


def test_three_missed_attempts_become_no_response_and_scheduler_respects_optout():
    store = InMemoryKhidkiStore()
    create_household(
        store,
        {"household_id": "H-IN", "ward_id": "W1", "phone": "+91-00000-00001", "consent": {"call": True, "neighbour": False, "asha": True}},
    )
    create_household(
        store,
        {"household_id": "H-OUT", "ward_id": "W1", "phone": "+91-00000-00002", "consent": {"call": False, "neighbour": False, "asha": False}},
    )

    sched = schedule_ward_checkins(store, ward_id="W1")
    assert sched["scheduled_count"] == 1
    assert sched["skipped_optout"] == ["H-OUT"]

    cid = sched["checkins"][0]["checkin_id"]
    assert record_failed_attempt(store, cid)["state"] == "IN_PROGRESS"
    assert record_failed_attempt(store, cid)["state"] == "IN_PROGRESS"
    res3 = record_failed_attempt(store, cid)
    assert res3["attempts"] == 3
    assert res3["state"] == "NO_RESPONSE"
