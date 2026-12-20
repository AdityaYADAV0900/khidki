# -*- coding: utf-8 -*-
"""Tests for B6 API Gateway router, auth negative tests (401/403), error bodies, and full HTTP E2E flow."""
import json

from backend.src.router import dispatch
from backend.src.storage import InMemoryKhidkiStore


def _evt(method: str, path: str, *, role: str | None = None, body: dict | None = None, qs: dict | None = None):
    headers = {"x-khidki-role": role, "x-khidki-user": f"{role}-u1"} if role else {}
    return {
        "requestContext": {"http": {"method": method, "path": path}, "requestId": "REQ-TEST"},
        "headers": headers,
        "queryStringParameters": qs or {},
        "body": json.dumps(body) if body is not None else "",
    }


def test_auth_401_403_and_error_shape():
    store = InMemoryKhidkiStore()

    # Health is public
    h = dispatch(_evt("GET", "/api/v1/health"), store=store)
    assert h["statusCode"] == 200

    # Unauthenticated -> 401
    r401 = dispatch(_evt("GET", "/api/v1/households"), store=store)
    assert r401["statusCode"] == 401
    assert json.loads(r401["body"])["error"]["code"] == "unauthenticated"

    # Viewer cannot create households -> 403
    r403 = dispatch(
        _evt(
            "POST",
            "/api/v1/households",
            role="viewer",
            body={"ward_id": "W1", "phone": "+91-00000-00001", "consent": {"call": True, "neighbour": False, "asha": True}},
        ),
        store=store,
    )
    assert r403["statusCode"] == 403
    assert json.loads(r403["body"])["error"]["code"] == "forbidden"


def test_full_e2e_rest_lifecycle():
    store = InMemoryKhidkiStore()

    # 1. Create household
    c_hh = dispatch(
        _evt(
            "POST",
            "/api/v1/households",
            role="ward_admin",
            body={
                "household_id": "HH-E2E-1",
                "ward_id": "WARD-1",
                "phone": "+91-00000-00099",
                "consent": {"call": True, "neighbour": True, "asha": True},
            },
        ),
        store=store,
    )
    assert c_hh["statusCode"] == 201

    # 2. Create check-in
    c_chk = dispatch(
        _evt("POST", "/api/v1/checkins", role="scheduler", body={"household_id": "HH-E2E-1", "state": "IN_PROGRESS"}),
        store=store,
    )
    assert c_chk["statusCode"] == 201
    cid = json.loads(c_chk["body"])["checkin_id"]

    # 3. Submit response with deterministic parsed_response
    resp = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{cid}/responses",
            role="call_adapter",
            body={
                "parsed_response": {
                    "household_id": "HH-E2E-1",
                    "combustion_source": "coal_brazier",
                    "indoor_use": True,
                    "ventilation_reported": "open",
                    "occupants_at_risk": True,
                    "symptoms_reported": False,
                    "confidence": 0.91,
                    "uncertain_fields": [],
                    "extraction_status": "complete",
                    "flags": ["myth_belief"],
                }
            },
        ),
        store=store,
    )
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["assessment"]["status"] == "URGENT_FOLLOWUP"
    esc_id = body["escalation"]["escalation_id"]

    # 4. Dashboard & Escalation Ack & Weather & Rules
    sum_r = dispatch(_evt("GET", "/api/v1/dashboard/summary", role="viewer", qs={"ward_id": "WARD-1"}), store=store)
    assert sum_r["statusCode"] == 200
    assert json.loads(sum_r["body"])["counts"]["URGENT_FOLLOWUP"] == 1

    ack_r = dispatch(_evt("POST", f"/api/v1/escalations/{esc_id}/ack", role="asha", body={"status": "ACKNOWLEDGED"}), store=store)
    assert ack_r["statusCode"] == 200
    assert json.loads(ack_r["body"])["status"] == "ACKNOWLEDGED"

    wx_r = dispatch(_evt("POST", "/api/v1/weather-alerts", role="ward_admin", body={"severity": "HIGH", "regions": ["DELHI"]}), store=store)
    assert wx_r["statusCode"] == 201

    rules_r = dispatch(_evt("GET", "/api/v1/rules", role="viewer"), store=store)
    assert rules_r["statusCode"] == 200
