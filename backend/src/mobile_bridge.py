# -*- coding: utf-8 -*-
"""Outbound mobile phone bridge (Twilio Voice/SMS, Webhook, or Interactive Simulated Mobile)."""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.parse
import urllib.request
from typing import Any
from xml.sax.saxutils import escape

from .storage import InMemoryKhidkiStore


def normalize_e164_in(phone: str | None) -> str:
    digits = re.sub(r"\D", "", str(phone or ""))
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    if digits:
        return f"+{digits}"
    return ""


def save_mobile_target(store: InMemoryKhidkiStore, household_id: str, raw_phone: str | None) -> str:
    """Persist normalized E.164 dial target in an internal-only partition (never returned in public GET)."""
    e164 = normalize_e164_in(raw_phone)
    if e164:
        store.put_item(f"TELEPHONY#{household_id}", "TARGET", {"household_id": household_id, "phone_e164": e164})
    return e164


def get_mobile_target(store: InMemoryKhidkiStore, household_id: str) -> str:
    rec = store.get_item(f"TELEPHONY#{household_id}", "TARGET")
    return str(rec.get("phone_e164") or "") if rec else ""


def active_provider() -> str:
    if os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_FROM_NUMBER"):
        return "twilio"
    if os.getenv("KHIDKI_TELEPHONY_WEBHOOK_URL"):
        return "webhook"
    return "simulated_mobile"


def place_outbound_mobile_call(
    *,
    to_e164: str,
    household_id: str,
    checkin_id: str,
    call_id: str,
    prompt_hindi: str,
    webhook_callback_url: str = "",
) -> dict[str, Any]:
    """Place an outbound mobile call via Twilio, custom webhook, or simulated mobile fallback."""
    provider = active_provider()
    if not to_e164:
        return {"provider": provider, "dispatched": False, "simulated": True, "reason": "no_phone_target"}

    if provider == "twilio":
        sid = os.environ["TWILIO_ACCOUNT_SID"]
        tok = os.environ["TWILIO_AUTH_TOKEN"]
        frm = os.environ["TWILIO_FROM_NUMBER"]
        twiml = (
            f'<Response><Say language="hi-IN">{escape(prompt_hindi)}</Say>'
            + (
                f'<Gather input="speech" language="hi-IN" action="{escape(webhook_callback_url)}" method="POST"/>'
                if webhook_callback_url
                else ""
            )
            + "</Response>"
        )
        form = urllib.parse.urlencode({"To": to_e164, "From": frm, "Twiml": twiml}).encode("utf-8")
        auth = base64.b64encode(f"{sid}:{tok}".encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
            data=form,
            headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return {
            "provider": "twilio",
            "dispatched": True,
            "simulated": False,
            "provider_call_sid": payload.get("sid"),
            "status": payload.get("status"),
        }

    if provider == "webhook":
        url = os.environ["KHIDKI_TELEPHONY_WEBHOOK_URL"]
        data = json.dumps({
            "to_e164": to_e164,
            "household_id": household_id,
            "checkin_id": checkin_id,
            "call_id": call_id,
            "prompt_hindi": prompt_hindi,
            "callback_url": webhook_callback_url,
        }).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
        return {"provider": "webhook", "dispatched": True, "simulated": False, "response": body[:300]}

    # Local interactive simulated mobile phone fallback (no external PSTN credentials set)
    return {
        "provider": "simulated_mobile",
        "dispatched": True,
        "simulated": True,
        "status": "RINGING_SIMULATED_MOBILE",
        "note": "Set TWILIO_ACCOUNT_SID/TWILIO_AUTH_TOKEN/TWILIO_FROM_NUMBER or KHIDKI_TELEPHONY_WEBHOOK_URL for live PSTN dialing.",
    }
