# -*- coding: utf-8 -*-
"""Canonical /api/v1 OpenAPI MVP compatibility adapters, Bearer auth, and HouseholdCheckInView projection."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import ApiError, new_id
from .services import AIExtractionService, SafetyAssessmentService, STATIC_EMERGENCY_HELP
from .storage import InMemoryKhidkiStore

_DEFAULT_AI = AIExtractionService()
_DEFAULT_SAFETY = SafetyAssessmentService()

ALLOWED_AUDIO_TYPES = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/mp4": "mp4",
}
MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_AUDIO_SECONDS = 30.0

HOUSEHOLD_ALLOWED_FIELDS = frozenset({
    "checkin_id",
    "household_id",
    "ward_id",
    "processing_state",
    "input_mode",
    "assessment",
    "notification_state",
    "user_retry_guidance",
    "emergency_help",
    "non_detector_disclaimer",
    "created_at",
    "updated_at",
})

NON_DETECTOR_DISCLAIMER = (
    "Self-reported check-in only. Not a CO measurement, medical diagnosis, or safety guarantee."
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_bearer(event: dict[str, Any]) -> str | None:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    auth = headers.get("authorization", "").strip()
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        return tok or None
    return None


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _get_idempotency_key(event: dict[str, Any]) -> str | None:
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    key = headers.get("idempotency-key", "").strip()
    return key or None


def _get_operator_credentials() -> tuple[str, str]:
    user = os.getenv("KHIDKI_OPERATOR_USER", "operator-demo")
    pw = os.getenv("KHIDKI_OPERATOR_PASSWORD", "khidki-demo-op")
    return user, pw


def _issue_session(
    store: InMemoryKhidkiStore,
    *,
    role: str,
    subject: str,
    ttl_minutes: int,
    household_id: str | None = None,
    checkin_id: str | None = None,
) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    session_id = new_id("ses")
    now = _utc_now()
    expires = now + timedelta(minutes=ttl_minutes)
    rec = {
        "session_id": session_id,
        "token_hash": _hash_token(token),
        "role": role,
        "subject": subject,
        "household_id": household_id,
        "checkin_id": checkin_id,
        "revoked": False,
        "created_at": _iso_utc(now),
        "expires_at": _iso_utc(expires),
    }
    store.put_item(f"CANON_SES#{rec['token_hash']}", "META", rec)
    return {
        "session_id": session_id,
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": rec["expires_at"],
    }


def authenticate_bearer(store: InMemoryKhidkiStore, event: dict[str, Any]) -> dict[str, Any]:
    token = _extract_bearer(event)
    if not token:
        raise ApiError(401, "UNAUTHENTICATED", "Bearer token is required.")
    rec = store.get_item(f"CANON_SES#{_hash_token(token)}", "META")
    if not rec or rec.get("revoked"):
        raise ApiError(401, "UNAUTHENTICATED", "Session token is invalid or revoked.")
    try:
        exp = datetime.strptime(rec["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        raise ApiError(401, "UNAUTHENTICATED", "Session expiration metadata invalid.")
    if _utc_now() >= exp:
        raise ApiError(401, "UNAUTHENTICATED", "Session token has expired.")
    return rec


def _project_household_view(record: dict[str, Any]) -> dict[str, Any]:
    """Allowlist projection excluding internal S3/Transcribe/SNS/failure fields."""
    return {k: record[k] for k in HOUSEHOLD_ALLOWED_FIELDS if k in record}


def _require_checkin_access(session: dict[str, Any], checkin: dict[str, Any]) -> None:
    if session["role"] == "OPERATOR":
        return
    if (
        session["role"] == "HOUSEHOLD"
        and session.get("household_id") == checkin.get("household_id")
        and session.get("checkin_id") == checkin.get("checkin_id")
    ):
        return
    raise ApiError(403, "FORBIDDEN", "Not authorized to access this check-in.")


def handle_operator_login(store: InMemoryKhidkiStore, body: dict[str, Any]) -> dict[str, Any]:
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    expected_user, expected_pw = _get_operator_credentials()
    if not username or not password:
        raise ApiError(400, "VALIDATION_ERROR", "username and password are required.")
    if not (
        hmac.compare_digest(username, expected_user)
        and hmac.compare_digest(password, expected_pw)
    ):
        raise ApiError(401, "INVALID_CREDENTIALS", "Invalid operator credentials.")
    issued = _issue_session(store, role="OPERATOR", subject=username, ttl_minutes=180)
    return {
        "session_id": issued["session_id"],
        "operator_id": username,
        "role": "OPERATOR",
        "access_token": issued["access_token"],
        "token_type": "Bearer",
        "expires_at": issued["expires_at"],
    }


def handle_operator_logout(store: InMemoryKhidkiStore, event: dict[str, Any]) -> dict[str, Any]:
    session = authenticate_bearer(store, event)
    if session["role"] != "OPERATOR":
        raise ApiError(403, "FORBIDDEN", "Operator role required.")
    rec = dict(session)
    rec["revoked"] = True
    rec["revoked_at"] = _iso_utc()
    store.put_item(f"CANON_SES#{rec['token_hash']}", "META", rec)
    return {
        "revoked": True,
        "session_id": rec["session_id"],
        "revoked_at": rec["revoked_at"],
    }


def handle_cold_wave_trigger(
    store: InMemoryKhidkiStore,
    event: dict[str, Any],
    body: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    session = authenticate_bearer(store, event)
    if session["role"] != "OPERATOR":
        raise ApiError(403, "FORBIDDEN", "Operator role required.")
    ward_id = str(body.get("ward_id") or "").strip()
    if not ward_id:
        raise ApiError(400, "VALIDATION_ERROR", "ward_id is required.")

    idem_key = _get_idempotency_key(event)
    if idem_key:
        existing = store.get_item(f"CANON_IDEM#TRIGGER#{idem_key}", "META")
        if existing:
            return 200, existing["response"]

    household_ids = body.get("household_ids") or []
    if not household_ids:
        h_items = store.query_prefix("HOUSEHOLD#", sk_exact="META")
        household_ids = [
            h["household_id"]
            for h in h_items
            if str(h.get("ward_id") or "").lower() == ward_id.lower() or ward_id == "ALL"
        ]
    if not household_ids:
        household_ids = ["hh-synth-ward07-001"]

    trigger_id = new_id("trg")
    now = _iso_utc()
    created_checkins = []
    for hid in household_ids:
        chk_id = new_id("chk")
        rec = {
            "checkin_id": chk_id,
            "household_id": str(hid),
            "ward_id": ward_id,
            "trigger_id": trigger_id,
            "processing_state": "PENDING_RESPONSE",
            "input_mode": None,
            "assessment": None,
            "notification_state": "NOT_REQUIRED",
            "user_retry_guidance": None,
            "emergency_help": dict(STATIC_EMERGENCY_HELP),
            "non_detector_disclaimer": NON_DETECTOR_DISCLAIMER,
            "audio_s3_key": None,
            "transcribe_job_name": None,
            "sns_message_id": None,
            "active_attempt_id": None,
            "upload_state": None,
            "processing_deadline_at": None,
            "failure_reason": None,
            "created_at": now,
            "updated_at": now,
        }
        store.put_item(f"CANON_CHK#{chk_id}", "META", rec)
        hh_tok = _issue_session(
            store,
            role="HOUSEHOLD",
            subject=str(hid),
            ttl_minutes=60,
            household_id=str(hid),
            checkin_id=chk_id,
        )
        created_checkins.append({
            "checkin_id": chk_id,
            "household_id": str(hid),
            "processing_state": "PENDING_RESPONSE",
            "household_token": hh_tok["access_token"],
            "token_expires_at": hh_tok["expires_at"],
        })

    resp = {
        "trigger_id": trigger_id,
        "ward_id": ward_id,
        "created_checkins": created_checkins,
        "created_at": now,
    }
    if idem_key:
        store.put_item(f"CANON_IDEM#TRIGGER#{idem_key}", "META", {"response": resp})
    return 201, resp


def handle_upload_url(
    store: InMemoryKhidkiStore,
    event: dict[str, Any],
    checkin_id: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    session = authenticate_bearer(store, event)
    chk = store.get_item(f"CANON_CHK#{checkin_id}", "META")
    if not chk:
        raise ApiError(404, "NOT_FOUND", "Check-in not found.")
    _require_checkin_access(session, chk)
    if chk["processing_state"] in ("ASSESSED", "TRANSCRIBING"):
        raise ApiError(409, "INVALID_STATE", f"Cannot upload audio in state {chk['processing_state']}.")

    ctype = str(body.get("content_type") or "").strip().lower()
    if ctype not in ALLOWED_AUDIO_TYPES:
        raise ApiError(400, "VALIDATION_ERROR", "Unsupported audio content_type.")
    try:
        clen = int(body.get("content_length") or 0)
        dur = float(body.get("duration_seconds") or 0.0)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "content_length and duration_seconds must be numeric.")
    if clen > MAX_AUDIO_BYTES:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "Audio file exceeds 5 MB limit.")
    if clen < 1 or dur <= 0 or dur > MAX_AUDIO_SECONDS:
        raise ApiError(400, "VALIDATION_ERROR", "Audio must be 1..5242880 bytes and >0..30 seconds.")

    attempt_id = new_id("att")
    ext = ALLOWED_AUDIO_TYPES[ctype]
    s3_key = f"raw-audio/{chk['household_id']}/{checkin_id}/{attempt_id}.{ext}"
    chk = dict(chk)
    chk["active_attempt_id"] = attempt_id
    chk["upload_state"] = "UPLOAD_READY"
    chk["audio_s3_key"] = s3_key
    chk["updated_at"] = _iso_utc()
    store.put_item(f"CANON_CHK#{checkin_id}", "META", chk)

    return {
        "upload_attempt_id": attempt_id,
        "upload_url": f"https://khidki-local-mock-s3.invalid/{s3_key}",
        "expires_in_seconds": 300,
        "required_headers": {
            "Content-Type": ctype,
            "If-None-Match": "*",
        },
    }


def handle_respond(
    store: InMemoryKhidkiStore,
    event: dict[str, Any],
    checkin_id: str,
    body: dict[str, Any],
    *,
    ai_service: AIExtractionService | None = None,
    safety_service: SafetyAssessmentService | None = None,
    notifier: Any | None = None,
) -> tuple[int, dict[str, Any]]:
    session = authenticate_bearer(store, event)
    chk = store.get_item(f"CANON_CHK#{checkin_id}", "META")
    if not chk:
        raise ApiError(404, "NOT_FOUND", "Check-in not found.")
    _require_checkin_access(session, chk)

    idem_key = _get_idempotency_key(event)
    if idem_key:
        prev = store.get_item(f"CANON_IDEM#RESP#{checkin_id}#{idem_key}", "META")
        if prev:
            out = prev["record"]
            return prev["status"], (
                _project_household_view(out) if session["role"] == "HOUSEHOLD" else out
            )

    if chk["processing_state"] == "ASSESSED":
        raise ApiError(409, "ALREADY_ASSESSED", "Check-in has already been assessed.")

    mode = str(body.get("input_mode") or "").strip().lower()
    if mode == "voice":
        att_id = str(body.get("upload_attempt_id") or "").strip()
        if not att_id or att_id != chk.get("active_attempt_id"):
            raise ApiError(412, "UPLOAD_PRECONDITION_FAILED", "upload_attempt_id does not match active upload.")
        chk = dict(chk)
        chk["input_mode"] = "voice"
        chk["processing_state"] = "TRANSCRIBING"
        chk["processing_deadline_at"] = _iso_utc(_utc_now() + timedelta(seconds=105))
        chk["updated_at"] = _iso_utc()
        store.put_item(f"CANON_CHK#{checkin_id}", "META", chk)
        accepted = {
            "checkin_id": checkin_id,
            "processing_state": "TRANSCRIBING",
            "upload_attempt_id": att_id,
            "poll_after_seconds": 3,
            "max_poll_seconds": 90,
        }
        if idem_key:
            store.put_item(f"CANON_IDEM#RESP#{checkin_id}#{idem_key}", "META", {"status": 202, "record": accepted})
        return 202, accepted

    if mode != "text":
        raise ApiError(400, "VALIDATION_ERROR", "input_mode must be 'text' or 'voice'.")

    text = str(body.get("text") or "").strip()
    if len(text) > 2000:
        raise ApiError(400, "VALIDATION_ERROR", "text must be <= 2000 characters.")

    ai_svc = ai_service or _DEFAULT_AI
    safety_svc = safety_service or _DEFAULT_SAFETY

    ext = ai_svc.extract(chk["household_id"], text)
    assessment = safety_svc.assess(ext["parsed"])

    # Persist assessment FIRST before attempting notification dispatch
    chk = dict(chk)
    chk["input_mode"] = "text"
    chk["processing_state"] = "ASSESSED"
    chk["assessment"] = assessment
    chk["updated_at"] = _iso_utc()
    if assessment["classification"] in ("EMERGENCY_PATHWAY", "HIGH_RISK"):
        chk["notification_state"] = "DISPATCH_PENDING"
    else:
        chk["notification_state"] = "NOT_REQUIRED"
    store.put_item(f"CANON_CHK#{checkin_id}", "META", chk)

    # Attempt notification dispatch without ever erasing the persisted assessment
    if chk["notification_state"] == "DISPATCH_PENDING" and notifier is not None:
        chk["notification_state"] = "DISPATCH_IN_PROGRESS"
        store.put_item(f"CANON_CHK#{checkin_id}", "META", chk)
        try:
            res = notifier(chk)
            chk["notification_state"] = "DISPATCH_ATTEMPTED"
            if isinstance(res, dict) and res.get("message_id"):
                chk["sns_message_id"] = str(res["message_id"])
        except Exception:
            chk["notification_state"] = "DISPATCH_FAILED"
        chk["updated_at"] = _iso_utc()
        store.put_item(f"CANON_CHK#{checkin_id}", "META", chk)

    if idem_key:
        store.put_item(f"CANON_IDEM#RESP#{checkin_id}#{idem_key}", "META", {"status": 200, "record": chk})

    return 200, (_project_household_view(chk) if session["role"] == "HOUSEHOLD" else chk)


def handle_get_checkin(
    store: InMemoryKhidkiStore,
    event: dict[str, Any],
    checkin_id: str,
) -> dict[str, Any]:
    session = authenticate_bearer(store, event)
    chk = store.get_item(f"CANON_CHK#{checkin_id}", "META")
    if not chk:
        raise ApiError(404, "NOT_FOUND", "Check-in not found.")
    _require_checkin_access(session, chk)
    return _project_household_view(chk) if session["role"] == "HOUSEHOLD" else chk


def handle_dashboard_wards(
    store: InMemoryKhidkiStore,
    event: dict[str, Any],
    qs: dict[str, Any],
) -> dict[str, Any]:
    session = authenticate_bearer(store, event)
    if session["role"] != "OPERATOR":
        raise ApiError(403, "FORBIDDEN", "Operator role required.")
    ward_filter = str(qs.get("ward_id") or "").strip()
    items = store.query_prefix("CANON_CHK#", sk_exact="META")
    if ward_filter:
        items = [c for c in items if c.get("ward_id") == ward_filter]

    risk_counts = {
        "EMERGENCY_PATHWAY": 0,
        "HIGH_RISK": 0,
        "NEEDS_CLARIFICATION_CAUTION": 0,
        "LOW_REPORTED_RISK_UNVERIFIED": 0,
        "PENDING_OR_FAILED": 0,
    }
    notif_counts = {
        "NOT_REQUIRED": 0,
        "DISPATCH_PENDING": 0,
        "DISPATCH_IN_PROGRESS": 0,
        "DISPATCH_ATTEMPTED": 0,
        "DISPATCH_FAILED": 0,
        "DISPATCH_UNKNOWN": 0,
    }
    active_emergencies = []
    for c in items:
        ns = c.get("notification_state") or "NOT_REQUIRED"
        if ns in notif_counts:
            notif_counts[ns] += 1
        a = c.get("assessment")
        if not a:
            risk_counts["PENDING_OR_FAILED"] += 1
        else:
            cls = a.get("classification")
            if cls in risk_counts:
                risk_counts[cls] += 1
            if cls == "EMERGENCY_PATHWAY":
                active_emergencies.append(c["checkin_id"])

    return {
        "ward_id": ward_filter or "ALL",
        "total_checkins": len(items),
        "counts_by_classification": risk_counts,
        "counts_by_notification_state": notif_counts,
        "active_emergencies": active_emergencies,
        "recent_checkins": items[:25],
        "non_detector_disclaimer": NON_DETECTOR_DISCLAIMER,
    }
