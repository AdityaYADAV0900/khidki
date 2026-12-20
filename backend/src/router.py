# -*- coding: utf-8 -*-
"""API Gateway HTTP API v2 router covering all 13 contract endpoints + health, presence, Nami voice & telephony."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import urllib.parse
from typing import Any, Callable
from xml.sax.saxutils import escape

from .accounts import complete_onboarding, get_account_profile, login_or_signup, mark_master_registered
from .auth import ALL_AUTHENTICATED, require_role
from .canonical_api import (
    handle_cold_wave_trigger,
    handle_dashboard_wards,
    handle_get_checkin,
    handle_operator_login,
    handle_operator_logout,
    handle_respond,
    handle_upload_url,
)
from .checkins import create_checkin, get_checkin
from .dashboard import get_households_at_risk, get_summary
from .escalations import ack_escalation, list_escalations
from .health import get_health
from .households import create_household, get_household, list_households
from .models import ApiError, new_id
from .neural_voice import synthesize_neural_speech, transcribe_audio_base64
from .presence import list_presence, poll_nami_events, set_presence
from .responses import evaluate_risk_assessment, submit_checkin_response
from .rlhf import apply_rl_policy_update, distill_global_rlhf_lessons, get_chat_history, submit_nami_feedback
from .rules_api import get_rules
from .sensors import get_sensor_readings, record_sensor_reading
from .storage import InMemoryKhidkiStore
from .telephony_service import (
    NAMI_GREETING_HI,
    answer_mobile_call,
    check_due_auto_checkin,
    confirm_user_okay,
    delegate_checkin_to_family,
    end_nami_session,
    escalate_web_timeout_to_phone,
    list_calls,
    nami_converse,
    trigger_auto_checkin,
    trigger_smart_checkin,
)
from .weather import ingest_weather_alert

_DEFAULT_STORE = InMemoryKhidkiStore()


def _authorize_household(st: InMemoryKhidkiStore, caller: dict[str, str], hid: str) -> None:
    """Block cross-household snooping when an authenticated viewer account is bound to a specific household."""
    if caller.get("role") in ("ward_admin", "asha", "scheduler", "call_adapter"):
        return
    uid = str(caller.get("user_id") or "").strip().lower()
    if not uid or uid in ("local-user", "cognito-user"):
        return
    acc = st.get_item(f"ACCOUNT#{uid}", "META")
    if acc and acc.get("household_id") and acc["household_id"] != hid:
        raise ApiError(403, "forbidden", "Cannot access another household's private Nami data.")


def _verify_twilio_signature(event: dict[str, Any]) -> None:
    """Validate X-Twilio-Signature HMAC-SHA1 whenever TWILIO_AUTH_TOKEN is configured."""
    token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    if not token:
        return
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    sig = headers.get("x-twilio-signature", "").strip()
    base = os.getenv("KHIDKI_PUBLIC_BASE_URL", "").rstrip("/")
    path = (event.get("requestContext") or {}).get("http", {}).get("path") or event.get("rawPath") or "/api/v1/telephony/twiml"
    qs = event.get("queryStringParameters") or {}
    qstr = f"?{urllib.parse.urlencode(qs)}" if qs else ""
    url = f"{base}{path}{qstr}" if base else f"{path}{qstr}"
    mac = hmac.new(token.encode("utf-8"), url.encode("utf-8"), hashlib.sha1).digest()
    expected = base64.b64encode(mac).decode("ascii")
    if not sig or not hmac.compare_digest(sig, expected):
        raise ApiError(403, "forbidden", "Invalid Twilio webhook signature.")


def _json_resp(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Khidki-Role, X-Khidki-User",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        },
        "body": json.dumps(body, ensure_ascii=False),
    }


def _parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body")
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        return raw
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    ctype = headers.get("content-type", "")
    if "application/x-www-form-urlencoded" in ctype or (not raw.lstrip().startswith("{") and "=" in raw):
        parsed = urllib.parse.parse_qs(raw, keep_blank_values=True)
        return {k: v[0] if len(v) == 1 else v for k, v in parsed.items()}
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError("Root must be JSON object")
        return obj
    except Exception as exc:
        raise ApiError(400, "validation_error", f"Malformed JSON body: {exc}") from exc


def _extract_has_bearer(event: dict[str, Any]) -> bool:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    return headers.get("authorization", "").strip().lower().startswith("bearer ")


def dispatch(
    event: dict[str, Any],
    *,
    store: InMemoryKhidkiStore | None = None,
    parser_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    st = store if store is not None else _DEFAULT_STORE
    rc = event.get("requestContext") or {}
    http = rc.get("http") or {}
    method = str(http.get("method") or event.get("httpMethod") or "GET").upper()
    path = str(http.get("path") or event.get("rawPath") or event.get("path") or "/")
    qs = event.get("queryStringParameters") or {}
    req_id = str(rc.get("requestId") or new_id("REQ"))

    if method == "OPTIONS":
        return _json_resp(200, {"ok": True})

    try:
        if method == "GET" and path == "/api/v1/health":
            return _json_resp(200, get_health())

        # Canonical OpenAPI MVP /api/v1 compatibility routes
        if method == "POST" and path == "/api/v1/operator/login":
            return _json_resp(200, handle_operator_login(st, _parse_body(event)))
        if method == "POST" and path == "/api/v1/operator/logout":
            return _json_resp(200, handle_operator_logout(st, event))
        if method == "POST" and path == "/api/v1/triggers/cold-wave":
            code, payload = handle_cold_wave_trigger(st, event, _parse_body(event))
            return _json_resp(code, payload)
        cm_upload = re.fullmatch(r"/api/v1/checkins/([^/]+)/upload-url", path)
        if method == "POST" and cm_upload:
            return _json_resp(200, handle_upload_url(st, event, cm_upload.group(1), _parse_body(event)))
        cm_respond = re.fullmatch(r"/api/v1/checkins/([^/]+)/respond", path)
        if method == "POST" and cm_respond:
            code, payload = handle_respond(st, event, cm_respond.group(1), _parse_body(event))
            return _json_resp(code, payload)
        if method == "GET" and path == "/api/v1/dashboard/wards":
            return _json_resp(200, handle_dashboard_wards(st, event, qs))
        cm_get = re.fullmatch(r"/api/v1/checkins/([^/]+)", path)
        if method == "GET" and cm_get and _extract_has_bearer(event):
            return _json_resp(200, handle_get_checkin(st, event, cm_get.group(1)))

        # User Account Login, Onboarding & Master Registration
        if method == "POST" and path == "/api/v1/auth/login":
            return _json_resp(200, login_or_signup(st, _parse_body(event)))
        if method == "GET" and path == "/api/v1/accounts/profile":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(
                200,
                get_account_profile(st, username=qs.get("username"), household_id=qs.get("household_id")),
            )
        if method == "POST" and path == "/api/v1/onboarding":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            uname = str(body.get("username") or "").strip()
            if not uname:
                raise ApiError(400, "validation_error", "username is required.")
            return _json_resp(200, complete_onboarding(st, uname, body))
        if method == "POST" and path == "/api/v1/nami/first-visit":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            return _json_resp(
                200,
                mark_master_registered(st, username=body.get("username"), household_id=body.get("household_id")),
            )

        # Households
        if method == "POST" and path == "/api/v1/households":
            caller = require_role(event, {"ward_admin"})
            return _json_resp(201, create_household(st, _parse_body(event), actor=caller["user_id"]))
        if method == "GET" and path == "/api/v1/households":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(
                200,
                list_households(st, ward_id=qs.get("ward_id"), q=qs.get("q"), status=qs.get("status")),
            )
        m = re.fullmatch(r"/api/v1/households/([^/]+)", path)
        if method == "GET" and m:
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, get_household(st, m.group(1)))

        # Check-ins
        if method == "POST" and path == "/api/v1/checkins":
            caller = require_role(event, {"ward_admin", "scheduler", "asha"})
            return _json_resp(201, create_checkin(st, _parse_body(event), actor=caller["user_id"]))
        m = re.fullmatch(r"/api/v1/checkins/([^/]+)", path)
        if method == "GET" and m:
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, get_checkin(st, m.group(1)))
        m = re.fullmatch(r"/api/v1/checkins/([^/]+)/responses", path)
        if method == "POST" and m:
            caller = require_role(event, {"ward_admin", "call_adapter", "asha"})
            return _json_resp(
                200,
                submit_checkin_response(st, m.group(1), _parse_body(event), parser_fn=parser_fn, actor=caller["user_id"]),
            )

        # Internal / direct risk evaluation
        if method == "POST" and path == "/api/v1/risk-assessments":
            caller = require_role(event, {"ward_admin", "scheduler", "call_adapter"})
            return _json_resp(200, evaluate_risk_assessment(st, _parse_body(event), actor=caller["user_id"]))

        # Dashboard
        if method == "GET" and path == "/api/v1/dashboard/summary":
            require_role(event, ALL_AUTHENTICATED)
            ward_id = qs.get("ward_id")
            if not ward_id:
                raise ApiError(400, "validation_error", "ward_id query parameter is required.")
            return _json_resp(200, get_summary(st, ward_id=ward_id, date_str=qs.get("date")))
        if method == "GET" and path == "/api/v1/dashboard/households-at-risk":
            require_role(event, ALL_AUTHENTICATED)
            ward_id = qs.get("ward_id")
            if not ward_id:
                raise ApiError(400, "validation_error", "ward_id query parameter is required.")
            return _json_resp(200, get_households_at_risk(st, ward_id=ward_id, date_str=qs.get("date")))

        # Escalations
        if method == "GET" and path == "/api/v1/escalations":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, list_escalations(st, status=qs.get("status")))
        m = re.fullmatch(r"/api/v1/escalations/([^/]+)/ack", path)
        if method == "POST" and m:
            caller = require_role(event, {"ward_admin", "asha", "neighbour"})
            return _json_resp(200, ack_escalation(st, m.group(1), _parse_body(event), actor=caller["user_id"]))

        # Weather alerts & Rules
        if method == "POST" and path == "/api/v1/weather-alerts":
            caller = require_role(event, {"ward_admin", "scheduler"})
            return _json_resp(201, ingest_weather_alert(st, _parse_body(event), actor=caller["user_id"]))
        if method == "GET" and path == "/api/v1/rules":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, get_rules())

        # Presence, Nami Web Voice Assistant & Outbound Telephony Fallback
        if method == "POST" and path == "/api/v1/presence/heartbeat":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(200, set_presence(st, hid, online=bool(body.get("online", True))))
        if method == "GET" and path == "/api/v1/presence":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, list_presence(st))
        if method == "GET" and path == "/api/v1/presence/events":
            require_role(event, ALL_AUTHENTICATED)
            hid = qs.get("household_id")
            if not hid:
                raise ApiError(400, "validation_error", "household_id query parameter is required.")
            return _json_resp(200, {"events": poll_nami_events(st, hid)})

        if method == "POST" and path == "/api/v1/nami/converse":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(
                200,
                nami_converse(
                    st,
                    hid,
                    str(body.get("utterance") or ""),
                    checkin_id=body.get("checkin_id"),
                    reset_session=bool(body.get("reset_session", False)),
                    parser_fn=parser_fn,
                ),
            )
        if method == "POST" and path == "/api/v1/nami/end":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(200, end_nami_session(st, hid, reason=str(body.get("reason") or "timeout_20s")))
        if method == "GET" and path == "/api/v1/nami/history":
            caller = require_role(event, ALL_AUTHENTICATED)
            hid = qs.get("household_id")
            if not hid:
                raise ApiError(400, "validation_error", "household_id query parameter is required.")
            _authorize_household(st, caller, hid)
            return _json_resp(200, get_chat_history(st, hid))
        if method == "POST" and path == "/api/v1/nami/feedback":
            caller = require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            _authorize_household(st, caller, hid)
            return _json_resp(200, submit_nami_feedback(st, hid, body))
        if method == "POST" and path == "/api/v1/nami/rl-train":
            caller = require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            _authorize_household(st, caller, hid)
            return _json_resp(200, apply_rl_policy_update(st, hid))
        if method == "POST" and path == "/api/v1/nami/rl-distill":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, distill_global_rlhf_lessons(st))
        if path == "/api/v1/nami/speak" and method in ("GET", "POST"):
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event) if method == "POST" else {}
            txt = str(body.get("text") or qs.get("text") or "").strip()
            if not txt:
                raise ApiError(400, "validation_error", "text is required.")
            return _json_resp(
                200,
                synthesize_neural_speech(
                    txt,
                    voice=str(body.get("voice") or qs.get("voice") or "auto"),
                    rate=str(body.get("rate") or qs.get("rate") or "-8%"),
                    pitch=str(body.get("pitch") or qs.get("pitch") or "-2Hz"),
                ),
            )
        if method == "POST" and path == "/api/v1/nami/transcribe-audio":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            return _json_resp(
                200,
                transcribe_audio_base64(
                    str(body.get("audio_base64") or ""),
                    mime=str(body.get("mime") or "audio/webm"),
                    language=str(body.get("language") or "hi"),
                ),
            )
        if path == "/api/v1/telephony/twiml":
            _verify_twilio_signature(event)
            call_id = qs.get("call_id", "")
            action_url = f"/api/v1/telephony/calls/{escape(call_id)}/answer" if call_id else "/api/v1/telephony/calls/UNKNOWN/answer"
            twiml = (
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<Response><Gather input="speech" language="hi-IN" action="{action_url}" method="POST" timeout="8">'
                f'<Say language="hi-IN">{escape(NAMI_GREETING_HI)}</Say></Gather>'
                f'<Say language="hi-IN">धन्यवाद।</Say></Response>'
            )
            return {"statusCode": 200, "headers": {"Content-Type": "application/xml; charset=utf-8"}, "body": twiml}

        if method == "POST" and path == "/api/v1/checkin-flow/auto-trigger":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(
                200,
                trigger_auto_checkin(
                    st,
                    hid,
                    max_attempts=int(body.get("max_attempts") or 3),
                    force=bool(body.get("force", True)),
                ),
            )
        if method == "GET" and path == "/api/v1/checkin-flow/check-due":
            require_role(event, ALL_AUTHENTICATED)
            hid = qs.get("household_id")
            if not hid:
                raise ApiError(400, "validation_error", "household_id query parameter is required.")
            return _json_resp(200, check_due_auto_checkin(st, hid, now_hhmm=qs.get("now_hhmm")))
        if method == "POST" and path == "/api/v1/checkin-flow/web-timeout":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            cid = str(body.get("checkin_id") or "").strip()
            if not hid or not cid:
                raise ApiError(400, "validation_error", "household_id and checkin_id are required.")
            return _json_resp(
                200,
                escalate_web_timeout_to_phone(
                    st,
                    hid,
                    cid,
                    max_attempts=int(body.get("max_attempts") or 3),
                ),
            )
        if path == "/api/v1/checkin-flow/confirm-ok" and method in ("POST", "GET"):
            if method == "POST":
                require_role(event, ALL_AUTHENTICATED)
                body = _parse_body(event)
                hid = str(body.get("household_id") or "").strip() or None
                tok = str(body.get("token") or "").strip() or None
                cid = body.get("checkin_id")
            else:
                tok = str(qs.get("token") or "").strip() or None
                hid = str(qs.get("household_id") or "").strip() or None
                cid = qs.get("checkin_id")
                if not tok:
                    require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, confirm_user_okay(st, hid, checkin_id=cid, token=tok))

        # Hardware Sensor Companion Webhook (strictly separate from conversational risk rules)
        if method == "POST" and path == "/api/v1/sensors/reading":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            return _json_resp(201, record_sensor_reading(st, hid, body))
        m = re.fullmatch(r"/api/v1/sensors/([^/]+)", path)
        if method == "GET" and m:
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, get_sensor_readings(st, m.group(1)))
        if method == "POST" and path == "/api/v1/checkin-flow/delegate-family":
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(200, delegate_checkin_to_family(st, hid, member_name=body.get("member_name")))

        if method == "POST" and path == "/api/v1/telephony/trigger-checkin":
            require_role(event, {"ward_admin", "scheduler", "asha"})
            body = _parse_body(event)
            hid = str(body.get("household_id") or "").strip()
            if not hid:
                raise ApiError(400, "validation_error", "household_id is required.")
            return _json_resp(
                200,
                trigger_smart_checkin(
                    st,
                    hid,
                    simulated_phone_transcript=body.get("simulated_phone_transcript"),
                    no_answer=bool(body.get("no_answer", False)),
                    ring_interactive=bool(body.get("ring_interactive", False)),
                    parser_fn=parser_fn,
                ),
            )
        m = re.fullmatch(r"/api/v1/telephony/calls/([^/]+)/answer", path)
        if method == "POST" and m:
            require_role(event, ALL_AUTHENTICATED)
            body = _parse_body(event)
            return _json_resp(
                200,
                answer_mobile_call(
                    st,
                    m.group(1),
                    transcript=str(body.get("transcript") or body.get("SpeechResult") or ""),
                    no_answer=bool(body.get("no_answer", False)),
                    parser_fn=parser_fn,
                ),
            )
        if method == "GET" and path == "/api/v1/telephony/calls":
            require_role(event, ALL_AUTHENTICATED)
            return _json_resp(200, list_calls(st, outcome=qs.get("outcome")))

        # Audit & Outbox Notifications observability
        if method == "GET" and path == "/api/v1/audit":
            require_role(event, ALL_AUTHENTICATED)
            rows = st.query_prefix("AUDIT#")
            items = [{k: v for k, v in r.items() if k not in ("PK", "SK")} for r in rows]
            items.reverse()
            return _json_resp(200, {"items": items[:100], "count": len(items)})
        if method == "GET" and path == "/api/v1/notifications":
            require_role(event, ALL_AUTHENTICATED)
            rows = st.query_prefix("NOTIF#", sk_exact="META")
            items = [{k: v for k, v in r.items() if k not in ("PK", "SK")} for r in rows]
            items.reverse()
            return _json_resp(200, {"items": items, "count": len(items)})

        raise ApiError(404, "not_found", f"Route {method} {path} not found.")
    except ApiError as exc:
        return _json_resp(exc.status_code, exc.to_body(req_id))
    except Exception:
        return _json_resp(500, {"error": {"code": "internal", "message": "Internal server error.", "request_id": req_id}})


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    return dispatch(event)
