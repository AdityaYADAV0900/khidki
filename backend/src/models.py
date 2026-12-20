# -*- coding: utf-8 -*-
"""Canonical backend data models, validation, timestamps, and error types (v1.0)."""
from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Any

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

STATUSES = {"NO_HAZARD_REPORTED", "RISK_REPORTED", "URGENT_FOLLOWUP", "UNKNOWN", "UNREACHABLE"}
ADVICE_STATUSES = {"APPROVED_ADVICE", "NO_APPROVED_RULE"}
COMBUSTION_SOURCES = {
    "coal_brazier",
    "wood_fire",
    "charcoal",
    "other_combustion",
    "electric_heater",
    "none",
    "unknown",
}
VENTILATION_VALUES = {"open", "closed", "unknown"}
EXTRACTION_STATUSES = {"complete", "partial", "failed"}
FLAGS = {"contradiction", "unsupported_request", "myth_belief", "no_response", "unintelligible", "dialect"}
ROLES = {"ward_admin", "asha", "neighbour", "viewer"}
CHECKIN_STATES = {"SCHEDULED", "IN_PROGRESS", "COMPLETED", "NO_RESPONSE"}
ESCALATION_STATUSES = {"OPEN", "ACKNOWLEDGED", "CLOSED"}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message

    def to_body(self, request_id: str) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "request_id": request_id}}


def now_ist_iso() -> str:
    return dt.datetime.now(IST).replace(microsecond=0).isoformat()


def today_ist() -> str:
    return dt.datetime.now(IST).date().isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def mask_phone(phone: str | None) -> str:
    """Mask phone numbers so full PII is never exposed in API responses."""
    raw = str(phone or "").strip()
    if not raw:
        return ""
    digits = re.sub(r"\D", "", raw)
    if len(digits) <= 4:
        return "*" * len(raw)
    tail = digits[-4:]
    if raw.startswith("+91"):
        return f"+91-*****-*{tail}"
    return f"***-***-{tail}"


def validate_household_create(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    hid = str(payload.get("household_id") or "").strip() or new_id("HH")
    ward_id = str(payload.get("ward_id") or "").strip()
    if not ward_id:
        raise ApiError(400, "validation_error", "ward_id is required.")

    consent = payload.get("consent")
    if not isinstance(consent, dict):
        raise ApiError(400, "validation_error", "consent object with call, neighbour, asha booleans is mandatory.")
    for k in ("call", "neighbour", "asha"):
        if k not in consent or not isinstance(consent[k], bool):
            raise ApiError(400, "validation_error", f"consent.{k} must be a boolean.")

    phone = str(payload.get("phone") or payload.get("phone_masked") or "").strip()
    if not phone:
        raise ApiError(400, "validation_error", "phone (synthetic in demo) is required.")

    return {
        "household_id": hid,
        "ward_id": ward_id,
        "display_name": str(payload.get("display_name") or hid).strip(),
        "phone_masked": mask_phone(phone),
        "consent": {
            "call": consent["call"],
            "neighbour": consent["neighbour"],
            "asha": consent["asha"],
        },
        "language": str(payload.get("language") or "hi-IN").strip(),
        "bedtime_local": str(payload.get("bedtime_local") or "21:30").strip(),
        "created_at": now_ist_iso(),
    }


def validate_parsed_response(obj: Any) -> tuple[bool, list[str]]:
    """Validate ParsedResponse v1.0 strictly; returns (ok, errors)."""
    if not isinstance(obj, dict):
        return False, ["ParsedResponse must be an object"]
    required = {
        "household_id",
        "combustion_source",
        "indoor_use",
        "ventilation_reported",
        "occupants_at_risk",
        "symptoms_reported",
        "confidence",
        "uncertain_fields",
        "extraction_status",
        "flags",
    }
    missing = required - set(obj.keys())
    if missing:
        return False, [f"missing keys: {sorted(missing)}"]
    errs: list[str] = []
    if not isinstance(obj.get("household_id"), str) or not obj["household_id"]:
        errs.append("invalid household_id")
    if obj.get("combustion_source") not in COMBUSTION_SOURCES:
        errs.append("invalid combustion_source")
    for k in ("indoor_use", "occupants_at_risk", "symptoms_reported"):
        if obj.get(k) not in (True, False, None):
            errs.append(f"invalid {k}")
    if obj.get("ventilation_reported") not in VENTILATION_VALUES:
        errs.append("invalid ventilation_reported")
    conf = obj.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
        errs.append("invalid confidence")
    if not isinstance(obj.get("uncertain_fields"), list) or not all(isinstance(x, str) for x in obj["uncertain_fields"]):
        errs.append("invalid uncertain_fields")
    if obj.get("extraction_status") not in EXTRACTION_STATUSES:
        errs.append("invalid extraction_status")
    if not isinstance(obj.get("flags"), list) or not set(obj["flags"]) <= FLAGS:
        errs.append("invalid flags")
    if "transcript" in obj and obj["transcript"] is not None and not isinstance(obj["transcript"], str):
        errs.append("invalid transcript")
    return len(errs) == 0, errs
