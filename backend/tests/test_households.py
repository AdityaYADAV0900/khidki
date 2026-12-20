# -*- coding: utf-8 -*-
"""Tests for B1 Households APIs, phone masking, mandatory consent, and audit logging."""
import pytest

from backend.scripts.seed import seed_store
from backend.src.households import create_household, get_household, list_households
from backend.src.models import ApiError
from backend.src.storage import InMemoryKhidkiStore


def test_seed_and_phone_masking():
    store = InMemoryKhidkiStore()
    seeded = seed_store(store)
    assert len(seeded) == 5
    for hh in seeded:
        assert "phone" not in hh
        assert "*****" in hh["phone_masked"]

    got = get_household(store, "DEMO-001")
    assert got["ward_id"] == "WARD-DEMO-1"
    assert got["consent"] == {"call": True, "neighbour": True, "asha": True}


def test_consent_mandatory_duplicate_409_and_audit():
    store = InMemoryKhidkiStore()
    with pytest.raises(ApiError) as exc1:
        create_household(store, {"household_id": "X1", "ward_id": "W1", "phone": "+91-99999-00001"})
    assert exc1.value.status_code == 400

    with pytest.raises(ApiError) as exc2:
        create_household(
            store,
            {"household_id": "X1", "ward_id": "W1", "phone": "+91-99999-00001", "consent": {"call": True, "asha": True}},
        )
    assert exc2.value.status_code == 400

    created = create_household(
        store,
        {
            "household_id": "X1",
            "ward_id": "W1",
            "phone": "+91-99999-00001",
            "consent": {"call": True, "neighbour": False, "asha": True},
        },
        actor="admin-1",
    )
    assert created["phone_masked"].endswith("0001")

    with pytest.raises(ApiError) as dup:
        create_household(
            store,
            {
                "household_id": "X1",
                "ward_id": "W1",
                "phone": "+91-99999-00001",
                "consent": {"call": True, "neighbour": False, "asha": True},
            },
        )
    assert dup.value.status_code == 409

    audits = store.query_prefix("AUDIT#")
    assert any(a["action"] == "CREATE_HOUSEHOLD" and a["entity"] == "HOUSEHOLD#X1" for a in audits)
    assert list_households(store, ward_id="W1")["count"] == 1
