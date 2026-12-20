# -*- coding: utf-8 -*-
"""User account login, first-time onboarding, master registration & emergency contact storage."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from typing import Any

from .households import create_household
from .mobile_bridge import normalize_e164_in, save_mobile_target
from .models import ApiError, mask_phone, new_id, now_ist_iso
from .storage import InMemoryKhidkiStore

_SALT = "khidki-local-salt-v1"


def _clean_username(raw: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_.-]+", "", (raw or "").strip().lower())
    return slug


def _hash_password(password: str, salt: str | None = None) -> str:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${s}${dk}"


def _verify_password(password: str, stored_hash: str) -> tuple[bool, bool]:
    """Return (valid, needs_rehash)."""
    if stored_hash.startswith("pbkdf2_sha256$"):
        parts = stored_hash.split("$", 2)
        if len(parts) != 3:
            return False, False
        _, salt, expected = parts
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(actual, expected), False
    legacy = hashlib.sha256(f"{_SALT}:{password}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored_hash), True


def _public_account(acc: dict[str, Any]) -> dict[str, Any]:
    return {
        "username": acc["username"],
        "household_id": acc["household_id"],
        "onboarding_completed": bool(acc.get("onboarding_completed", False)),
        "master_registered": bool(acc.get("master_registered", False)),
        "full_name": acc.get("full_name", ""),
        "age": acc.get("age"),
        "phone_masked": acc.get("phone_masked", ""),
        "checkin_time_local": acc.get("checkin_time_local", "22:00"),
        "morning_checkin_time": acc.get("morning_checkin_time", "08:00"),
        "extra_checkin_times": list(acc.get("extra_checkin_times") or ["14:00"]),
        "checkin_times_local": list(acc.get("checkin_times_local") or ["08:00", "14:00", acc.get("checkin_time_local", "22:00")]),
        "household_members_count": int(acc.get("household_members_count", 1)),
        "household_members": list(acc.get("household_members") or []),
        "neighbor_contacts": list(acc.get("neighbor_contacts") or []),
        "location": acc.get("location", ""),
        "emergency_contacts": list(acc.get("emergency_contacts") or []),
        "created_at": acc.get("created_at"),
        "updated_at": acc.get("updated_at"),
    }


def _account_by_household(store: InMemoryKhidkiStore, household_id: str) -> dict[str, Any] | None:
    for r in store.query_prefix("ACCOUNT#", sk_exact="META"):
        if r.get("household_id") == household_id:
            return r
    return None


def login_or_signup(store: InMemoryKhidkiStore, payload: dict[str, Any]) -> dict[str, Any]:
    """Authenticate an existing account or create a new user account cleanly."""
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    username = _clean_username(str(payload.get("username") or ""))
    password = str(payload.get("password") or "").strip()
    mode = str(payload.get("mode") or "auto").strip().lower()
    if len(username) < 2:
        raise ApiError(400, "validation_error", "Username must be at least 2 alphanumeric characters.")
    if not password:
        raise ApiError(400, "validation_error", "Password is required.")

    pk = f"ACCOUNT#{username}"
    existing = store.get_item(pk, "META")
    pw_hash = _hash_password(password)

    if existing is not None:
        if mode == "signup":
            raise ApiError(409, "conflict", f"Account {username!r} already exists. Please log in.")
        ok_pw, needs_rehash = _verify_password(password, str(existing.get("password_hash") or ""))
        if not ok_pw:
            raise ApiError(401, "unauthorized", "Invalid username or password.")
        if needs_rehash:
            existing["password_hash"] = pw_hash
            store.put_item(pk, "META", existing)
        token = new_id("TOK")
        store.put_item(
            f"SESSION#{token}",
            "META",
            {"token": token, "username": username, "household_id": existing["household_id"], "created_at": now_ist_iso()},
        )
        return {
            "token": token,
            "is_new_account": False,
            "requires_onboarding": not bool(existing.get("onboarding_completed", False)),
            "account": _public_account(existing),
        }

    if mode == "login":
        raise ApiError(404, "not_found", f"Account {username!r} not found. Sign up first.")

    hid = str(payload.get("household_id") or f"USR-{username.upper()}")
    ts = now_ist_iso()
    acc = {
        "username": username,
        "password_hash": pw_hash,
        "household_id": hid,
        "onboarding_completed": False,
        "master_registered": False,
        "full_name": "",
        "age": None,
        "phone_masked": "",
        "checkin_time_local": "22:00",
        "household_members_count": 1,
        "household_members": [],
        "location": "",
        "emergency_contacts": [],
        "created_at": ts,
        "updated_at": ts,
    }
    store.put_item(pk, "META", acc, condition_absent=True)
    token = new_id("TOK")
    store.put_item(
        f"SESSION#{token}",
        "META",
        {"token": token, "username": username, "household_id": hid, "created_at": ts},
    )
    store.write_audit(actor=username, action="ACCOUNT_SIGNUP", entity=pk, detail={"household_id": hid})
    return {
        "token": token,
        "is_new_account": True,
        "requires_onboarding": True,
        "account": _public_account(acc),
    }


def get_account_profile(store: InMemoryKhidkiStore, *, username: str | None = None, household_id: str | None = None) -> dict[str, Any]:
    acc = None
    if username:
        acc = store.get_item(f"ACCOUNT#{_clean_username(username)}", "META")
    elif household_id:
        acc = _account_by_household(store, household_id)
    if acc is None:
        raise ApiError(404, "not_found", "Account not found.")
    return _public_account(acc)


def complete_onboarding(store: InMemoryKhidkiStore, username: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Save first-time onboarding profile and register/update the linked household + emergency targets."""
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    uname = _clean_username(username)
    pk = f"ACCOUNT#{uname}"
    acc = store.get_item(pk, "META")
    if acc is None:
        raise ApiError(404, "not_found", f"Account {uname!r} not found.")

    full_name = str(payload.get("full_name") or "").strip()
    phone = str(payload.get("phone") or "").strip()
    checkin_time = str(payload.get("checkin_time_local") or "").strip()
    location = str(payload.get("location") or "").strip()
    raw_age = payload.get("age")

    if not full_name:
        raise ApiError(400, "validation_error", "full_name is required.")
    if not phone:
        raise ApiError(400, "validation_error", "phone is required.")
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", checkin_time):
        raise ApiError(400, "validation_error", "checkin_time_local must be HH:MM (24-hour, e.g. 22:00).")
    if not location:
        raise ApiError(400, "validation_error", "location is required.")
    try:
        age = int(raw_age)
        if age < 1 or age > 120:
            raise ValueError()
    except Exception:
        raise ApiError(400, "validation_error", "age must be an integer between 1 and 120.")

    members_raw = payload.get("household_members") or []
    members_clean: list[dict[str, Any]] = []
    members_internal: list[dict[str, Any]] = []
    if isinstance(members_raw, list):
        for m in members_raw:
            if not isinstance(m, dict):
                continue
            m_name = str(m.get("name") or "").strip()
            m_phone = str(m.get("phone") or "").strip()
            if not m_name:
                continue
            rel = str(m.get("relation") or "family").strip()
            masked_m = mask_phone(m_phone) if m_phone else ""
            members_clean.append({
                "name": m_name,
                "phone_masked": masked_m,
                "relation": rel,
            })
            if m_phone:
                members_internal.append({
                    "name": m_name,
                    "phone_masked": masked_m,
                    "e164": normalize_e164_in(m_phone),
                    "relation": rel,
                })

    # Optional neighbor contacts (partitioned internally, masked publicly)
    neighbors_raw = payload.get("neighbor_contacts") or []
    neighbors_clean: list[dict[str, Any]] = []
    neighbors_internal: list[dict[str, Any]] = []
    if isinstance(neighbors_raw, list):
        for nb in neighbors_raw:
            if not isinstance(nb, dict):
                continue
            n_name = str(nb.get("name") or "").strip()
            n_phone = str(nb.get("phone") or "").strip()
            if not n_name or not n_phone:
                continue
            masked_n = mask_phone(n_phone)
            neighbors_clean.append({"name": n_name, "phone_masked": masked_n, "relation": "neighbor"})
            neighbors_internal.append({"name": n_name, "phone_masked": masked_n, "e164": normalize_e164_in(n_phone), "relation": "neighbor"})

    # Check-in slots: 2 mandatory (morning + night) + optional 3rd, 4th+ user check-ins
    morning_time = str(payload.get("morning_checkin_time") or "08:00").strip()
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", morning_time):
        raise ApiError(400, "validation_error", "morning_checkin_time must be HH:MM (24-hour, e.g. 08:00).")
    extra_raw = payload.get("extra_checkin_times")
    if extra_raw is None:
        extra_clean = ["14:00"]
    else:
        extra_clean = []
        for t in (extra_raw if isinstance(extra_raw, list) else []):
            ts_item = str(t or "").strip()
            if ts_item:
                if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", ts_item):
                    raise ApiError(400, "validation_error", f"Invalid extra check-in time {ts_item!r}.")
                if ts_item not in (morning_time, checkin_time) and ts_item not in extra_clean:
                    extra_clean.append(ts_item)
    all_slots = sorted({morning_time, checkin_time, *extra_clean})

    try:
        members_count = int(payload.get("household_members_count") or max(1, len(members_clean) + 1))
    except Exception:
        members_count = max(1, len(members_clean) + 1)

    emerg_raw = payload.get("emergency_contacts") or []
    emerg_public: list[dict[str, Any]] = []
    emerg_internal: list[dict[str, Any]] = []
    if isinstance(emerg_raw, list):
        for ec in emerg_raw:
            if not isinstance(ec, dict):
                continue
            e_name = str(ec.get("name") or "").strip()
            e_phone = str(ec.get("phone") or "").strip()
            if not e_name or not e_phone:
                continue
            e_rel = str(ec.get("relation") or "emergency").strip()
            masked = mask_phone(e_phone)
            emerg_public.append({"name": e_name, "phone_masked": masked, "relation": e_rel})
            emerg_internal.append({"name": e_name, "phone_masked": masked, "e164": normalize_e164_in(e_phone), "relation": e_rel})

    if not emerg_internal:
        raise ApiError(400, "validation_error", "At least one emergency contact with name and phone is required.")

    hid = acc["household_id"]
    ward_id = str(payload.get("ward_id") or "WARD-DEMO-1").strip()
    ts = now_ist_iso()

    acc.update({
        "onboarding_completed": True,
        "full_name": full_name,
        "age": age,
        "phone_masked": mask_phone(phone),
        "checkin_time_local": checkin_time,
        "morning_checkin_time": morning_time,
        "extra_checkin_times": extra_clean,
        "checkin_times_local": all_slots,
        "household_members_count": max(1, members_count),
        "household_members": members_clean,
        "neighbor_contacts": neighbors_clean,
        "location": location,
        "emergency_contacts": emerg_public,
        "updated_at": ts,
    })
    store.put_item(pk, "META", acc)

    # Store internal dial targets cleanly partitioned away from public GET responses
    save_mobile_target(store, hid, phone)
    store.put_item(f"FAMILY#{hid}", "CONTACTS", {"household_id": hid, "contacts": members_internal, "updated_at": ts})
    store.put_item(f"NEIGHBORS#{hid}", "CONTACTS", {"household_id": hid, "contacts": neighbors_internal, "updated_at": ts})
    store.put_item(f"EMERGENCY#{hid}", "CONTACTS", {"household_id": hid, "contacts": emerg_internal, "updated_at": ts})

    # Link or update HOUSEHOLD#<hid>
    hh_pk = f"HOUSEHOLD#{hid}"
    existing_hh = store.get_item(hh_pk, "META")
    if existing_hh is None:
        create_household(
            store,
            {
                "household_id": hid,
                "ward_id": ward_id,
                "display_name": full_name,
                "phone": phone,
                "bedtime_local": checkin_time,
                "consent": {"call": True, "neighbour": True, "asha": True},
            },
            actor=uname,
        )
    else:
        existing_hh["display_name"] = full_name
        existing_hh["phone_masked"] = mask_phone(phone)
        existing_hh["bedtime_local"] = checkin_time
        store.put_item(hh_pk, "META", existing_hh)

    store.write_audit(actor=uname, action="COMPLETE_ONBOARDING", entity=pk, detail={"household_id": hid, "checkin_time_local": checkin_time})
    return {"ok": True, "account": _public_account(acc)}


def mark_master_registered(store: InMemoryKhidkiStore, *, username: str | None = None, household_id: str | None = None) -> dict[str, Any]:
    """Greet the user once on first Voice Assistant visit and register them as Nami's master."""
    acc = None
    if username:
        acc = store.get_item(f"ACCOUNT#{_clean_username(username)}", "META")
    elif household_id:
        acc = _account_by_household(store, household_id)

    if acc is None:
        return {"first_time_voice_visit": False, "master_registered": False, "greeting": None}

    name = acc.get("full_name") or acc.get("username") or "Master"
    if not acc.get("master_registered", False):
        acc["master_registered"] = True
        acc["master_registered_at"] = now_ist_iso()
        store.put_item(f"ACCOUNT#{acc['username']}", "META", acc)
        store.write_audit(actor=acc["username"], action="NAMI_REGISTER_MASTER", entity=acc["household_id"])
        greeting = (
            f"Hello {name}! I am Nami, your winter safety assistant. "
            f"I have registered you as my master. From now on, just say 'Nami' anywhere in the app to talk casually or start a check-in!"
        )
        return {
            "first_time_voice_visit": True,
            "master_registered": True,
            "user_name": name,
            "greeting": greeting,
            "reply_lang": "en-IN",
        }

    return {
        "first_time_voice_visit": False,
        "master_registered": True,
        "user_name": name,
        "greeting": None,
    }


def get_family_targets(store: InMemoryKhidkiStore, household_id: str) -> list[dict[str, Any]]:
    rec = store.get_item(f"FAMILY#{household_id}", "CONTACTS")
    return list(rec.get("contacts") or []) if rec else []


def get_neighbor_targets(store: InMemoryKhidkiStore, household_id: str) -> list[dict[str, Any]]:
    rec = store.get_item(f"NEIGHBORS#{household_id}", "CONTACTS")
    return list(rec.get("contacts") or []) if rec else []


def get_emergency_targets(store: InMemoryKhidkiStore, household_id: str) -> list[dict[str, Any]]:
    rec = store.get_item(f"EMERGENCY#{household_id}", "CONTACTS")
    return list(rec.get("contacts") or []) if rec else []


def update_checkin_schedule(store: InMemoryKhidkiStore, household_id: str, checkin_time_local: str) -> dict[str, Any] | None:
    """Update auto check-in HH:MM via voice command or settings and allow firing today at the new time."""
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", checkin_time_local):
        return None
    acc = _account_by_household(store, household_id)
    if acc:
        acc["checkin_time_local"] = checkin_time_local
        morn = str(acc.get("morning_checkin_time") or "08:00")
        ext = [t for t in (acc.get("extra_checkin_times") or []) if t not in (morn, checkin_time_local)]
        acc["checkin_times_local"] = sorted({morn, checkin_time_local, *ext})
        acc["last_auto_checkin_date"] = ""  # allow new schedule to trigger today
        acc["last_auto_checkin_slots"] = {}
        acc["updated_at"] = now_ist_iso()
        store.put_item(f"ACCOUNT#{acc['username']}", "META", acc)
    hh_pk = f"HOUSEHOLD#{household_id}"
    hh = store.get_item(hh_pk, "META")
    if hh:
        hh["bedtime_local"] = checkin_time_local
        store.put_item(hh_pk, "META", hh)
    store.write_audit(actor="nami_voice", action="UPDATE_CHECKIN_SCHEDULE", entity=household_id, detail={"checkin_time_local": checkin_time_local})
    return _public_account(acc) if acc else {"household_id": household_id, "checkin_time_local": checkin_time_local}
