# -*- coding: utf-8 -*-
"""Stage 5 E2E safety, auth, idempotency & OpenAPI MVP compatibility tests (Scenarios A-H)."""
from __future__ import annotations

import json

from backend.src.canonical_api import (
    HOUSEHOLD_ALLOWED_FIELDS,
    handle_respond,
)
from backend.src.router import dispatch
from backend.src.services.ai_extraction import AIExtractionService
from backend.src.storage import InMemoryKhidkiStore


def _evt(method: str, path: str, body=None, headers=None, qs=None):
    return {
        "requestContext": {"http": {"method": method, "path": path}},
        "headers": dict(headers or {}),
        "queryStringParameters": dict(qs or {}),
        "body": json.dumps(body) if isinstance(body, dict) else (body or ""),
    }


def _login_operator(store):
    r = dispatch(
        _evt("POST", "/api/v1/operator/login", {"username": "operator-demo", "password": "khidki-demo-op"}),
        store=store,
    )
    assert r["statusCode"] == 200
    return json.loads(r["body"])["access_token"]


def _trigger_one(store, op_token, ward_id="ward-07", household_id="hh-synth-ward07-001", idem="trg-1"):
    r = dispatch(
        _evt(
            "POST",
            "/api/v1/triggers/cold-wave",
            {"ward_id": ward_id, "household_ids": [household_id]},
            headers={"Authorization": f"Bearer {op_token}", "Idempotency-Key": idem},
        ),
        store=store,
    )
    assert r["statusCode"] in (200, 201)
    return json.loads(r["body"])["created_checkins"][0]


def test_operator_login_logout_and_revocation():
    store = InMemoryKhidkiStore()
    bad = dispatch(_evt("POST", "/api/v1/operator/login", {"username": "operator-demo", "password": "wrong"}), store=store)
    assert bad["statusCode"] == 401

    tok = _login_operator(store)
    out = dispatch(_evt("POST", "/api/v1/operator/logout", headers={"Authorization": f"Bearer {tok}"}), store=store)
    assert out["statusCode"] == 200
    assert json.loads(out["body"])["revoked"] is True

    after = dispatch(_evt("GET", "/api/v1/dashboard/wards", headers={"Authorization": f"Bearer {tok}"}), store=store)
    assert after["statusCode"] == 401


def test_scenario_a_open_window_indoor_angithi_is_high_risk():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk = _trigger_one(store, op, household_id="hh-synth-a")
    r = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/respond",
            {"input_mode": "text", "text": "कमरे में अंगीठी जल रही है, खिड़की खुली है।"},
            headers={"Authorization": f"Bearer {chk['household_token']}"},
        ),
        store=store,
    )
    assert r["statusCode"] == 200
    body = json.loads(r["body"])
    assert body["processing_state"] == "ASSESSED"
    assert body["assessment"]["classification"] in ("HIGH_RISK", "EMERGENCY_PATHWAY")
    assert body["assessment"]["safety_message_text"] is None
    assert set(body.keys()).issubset(HOUSEHOLD_ALLOWED_FIELDS)


def test_scenario_b_symptoms_trigger_emergency_pathway():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk = _trigger_one(store, op, household_id="hh-synth-b")
    r = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/respond",
            {"input_mode": "text", "text": "कमरे में चक्कर और सिरदर्द हो रहा है।"},
            headers={"Authorization": f"Bearer {chk['household_token']}"},
        ),
        store=store,
    )
    assert r["statusCode"] == 200
    body = json.loads(r["body"])
    assert body["assessment"]["classification"] == "EMERGENCY_PATHWAY"
    assert body["assessment"]["emergency_flag"] is True
    assert body["assessment"]["emergency_help"]["india_emergency_number"] == "112"


def test_scenario_c_and_d_ambiguous_and_empty_never_safe():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk_c = _trigger_one(store, op, household_id="hh-synth-c", idem="trg-c")
    rc = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk_c['checkin_id']}/respond",
            {"input_mode": "text", "text": "शायद ठीक है, पता नहीं।"},
            headers={"Authorization": f"Bearer {chk_c['household_token']}"},
        ),
        store=store,
    )
    assert rc["statusCode"] == 200
    assert json.loads(rc["body"])["assessment"]["classification"] == "NEEDS_CLARIFICATION_CAUTION"

    chk_d = _trigger_one(store, op, household_id="hh-synth-d", idem="trg-d")
    rd = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk_d['checkin_id']}/respond",
            {"input_mode": "text", "text": "   "},
            headers={"Authorization": f"Bearer {chk_d['household_token']}"},
        ),
        store=store,
    )
    assert rd["statusCode"] == 200
    assert json.loads(rd["body"])["assessment"]["classification"] == "NEEDS_CLARIFICATION_CAUTION"


def test_scenario_e_voice_upload_url_and_async_202():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk = _trigger_one(store, op, household_id="hh-synth-e", idem="trg-e")
    hdr = {"Authorization": f"Bearer {chk['household_token']}"}

    # Oversized > 5MB rejected with 413
    too_big = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/upload-url",
            {"content_type": "audio/webm", "content_length": 6 * 1024 * 1024, "duration_seconds": 10},
            headers=hdr,
        ),
        store=store,
    )
    assert too_big["statusCode"] == 413

    up = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/upload-url",
            {"content_type": "audio/webm", "content_length": 120000, "duration_seconds": 12.5},
            headers=hdr,
        ),
        store=store,
    )
    assert up["statusCode"] == 200
    up_body = json.loads(up["body"])
    assert up_body["required_headers"]["If-None-Match"] == "*"

    # Wrong upload_attempt_id -> 412
    bad_att = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/respond",
            {"input_mode": "voice", "upload_attempt_id": "att-wrong"},
            headers=hdr,
        ),
        store=store,
    )
    assert bad_att["statusCode"] == 412

    # Valid upload_attempt_id -> 202 TRANSCRIBING
    acc = dispatch(
        _evt(
            "POST",
            f"/api/v1/checkins/{chk['checkin_id']}/respond",
            {"input_mode": "voice", "upload_attempt_id": up_body["upload_attempt_id"]},
            headers=hdr,
        ),
        store=store,
    )
    assert acc["statusCode"] == 202
    assert json.loads(acc["body"])["processing_state"] == "TRANSCRIBING"


def test_scenario_f_notification_failure_preserves_emergency_assessment():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk = _trigger_one(store, op, household_id="hh-synth-f", idem="trg-f")

    class _EmgPipe:
        def run_checkin(self, household_id, text):
            return {
                "parsed": {
                    "household_id": household_id,
                    "combustion_source": "coal_brazier",
                    "indoor_use": True,
                    "ventilation_reported": "closed",
                    "occupants_at_risk": True,
                    "symptoms_reported": True,
                    "confidence": 0.99,
                    "uncertain_fields": [],
                    "extraction_status": "complete",
                    "flags": [],
                }
            }

    def _failing_notifier(_record):
        raise RuntimeError("SNS unreachable")

    code, body = handle_respond(
        store,
        _evt("POST", f"/api/v1/checkins/{chk['checkin_id']}/respond", headers={"Authorization": f"Bearer {chk['household_token']}"}),
        chk["checkin_id"],
        {"input_mode": "text", "text": "severe headache"},
        ai_service=AIExtractionService(pipeline=_EmgPipe()),
        notifier=_failing_notifier,
    )
    assert code == 200
    assert body["processing_state"] == "ASSESSED"
    assert body["assessment"]["classification"] == "EMERGENCY_PATHWAY"
    assert body["notification_state"] == "DISPATCH_FAILED"


def test_scenario_g_cross_household_403_and_allowlist():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    c1 = _trigger_one(store, op, household_id="hh-synth-1", idem="trg-g1")
    c2 = _trigger_one(store, op, household_id="hh-synth-2", idem="trg-g2")

    cross = dispatch(
        _evt("GET", f"/api/v1/checkins/{c2['checkin_id']}", headers={"Authorization": f"Bearer {c1['household_token']}"}),
        store=store,
    )
    assert cross["statusCode"] == 403

    own = dispatch(
        _evt("GET", f"/api/v1/checkins/{c1['checkin_id']}", headers={"Authorization": f"Bearer {c1['household_token']}"}),
        store=store,
    )
    assert own["statusCode"] == 200
    own_body = json.loads(own["body"])
    assert "audio_s3_key" not in own_body
    assert "transcribe_job_name" not in own_body
    assert "sns_message_id" not in own_body

    # Household cannot view operator ward dashboard
    dash_hh = dispatch(
        _evt("GET", "/api/v1/dashboard/wards", headers={"Authorization": f"Bearer {c1['household_token']}"}),
        store=store,
    )
    assert dash_hh["statusCode"] == 403

    dash_op = dispatch(
        _evt("GET", "/api/v1/dashboard/wards", headers={"Authorization": f"Bearer {op}"}),
        store=store,
    )
    assert dash_op["statusCode"] == 200
    assert json.loads(dash_op["body"])["total_checkins"] == 2


def test_scenario_h_idempotent_respond_no_duplicate_assessment():
    store = InMemoryKhidkiStore()
    op = _login_operator(store)
    chk = _trigger_one(store, op, household_id="hh-synth-h", idem="trg-h")
    hdr = {"Authorization": f"Bearer {chk['household_token']}", "Idempotency-Key": "resp-idem-1"}

    r1 = dispatch(
        _evt("POST", f"/api/v1/checkins/{chk['checkin_id']}/respond", {"input_mode": "text", "text": "अंगीठी जल रही है"}, headers=hdr),
        store=store,
    )
    r2 = dispatch(
        _evt("POST", f"/api/v1/checkins/{chk['checkin_id']}/respond", {"input_mode": "text", "text": "अंगीठी जल रही है"}, headers=hdr),
        store=store,
    )
    assert r1["statusCode"] == 200 and r2["statusCode"] == 200
    assert json.loads(r1["body"])["assessment"] == json.loads(r2["body"])["assessment"]
