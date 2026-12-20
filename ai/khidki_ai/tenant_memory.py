# -*- coding: utf-8 -*-
"""Phase 6 Multi-Tenant Memory Engineering (Isolation, Retention, Audit & Erasure).

Invariants:
1. Strict tenant boundary: Household A may NEVER read or write Household B's memory.
2. Long-term vs Current-Session separation: Yesterday's heating/symptom facts NEVER
   silently populate tonight's safety extraction (`ParsedResponse`).
3. Explicit access control, audit log, retention pruning, and deletion support.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any

from .rag import TenantMemoryStore


class PersistentTenantMemory(TenantMemoryStore):
    """Access-controlled, auditable, file-backed extension of TenantMemoryStore."""

    def __init__(self, storage_path: str | None = None) -> None:
        super().__init__()
        self.storage_path = storage_path
        self._extended: dict[str, dict[str, Any]] = {}
        self._sessions: dict[str, dict[str, Any]] = {}
        self._audit_log: list[dict[str, Any]] = []
        if storage_path and os.path.exists(storage_path):
            self._load_from_disk()

    def _now_iso(self) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%S")

    def _log_audit(self, action: str, household_id: str, requester_id: str, allowed: bool) -> None:
        self._audit_log.append({
            "timestamp": self._now_iso(),
            "action": action,
            "household_id": household_id,
            "requester_id": requester_id,
            "allowed": allowed,
        })
        if len(self._audit_log) > 500:
            self._audit_log = self._audit_log[-500:]

    def _authorize(self, household_id: str, requester_id: str, action: str) -> None:
        ok = bool(requester_id) and (requester_id == household_id or requester_id == "system_triage_audit")
        self._log_audit(action, household_id, requester_id or "<empty>", ok)
        self._save_to_disk()
        if not ok:
            raise PermissionError(f"Cross-tenant access denied: requester={requester_id!r} cannot {action} household={household_id!r}")

    def _save_to_disk(self) -> None:
        if not self.storage_path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.storage_path)), exist_ok=True)
        payload = {
            "tenants": {
                hid: {
                    "preferred_dialect": p.preferred_dialect,
                    "opt_out": p.opt_out,
                    "consent_neighbour_asha": p.consent_neighbour_asha,
                    "asr_hints": p.asr_hints,
                    "history": p.history,
                    "ext": self._extended.get(hid, {}),
                }
                for hid, p in self._tenants.items()
            },
            "audit_log": self._audit_log,
        }
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def _load_from_disk(self) -> None:
        with open(self.storage_path, encoding="utf-8") as f:
            payload = json.load(f)
        for hid, rec in (payload.get("tenants") or {}).items():
            prof = self.register_user(
                hid,
                preferred_dialect=rec.get("preferred_dialect"),
                opt_out=bool(rec.get("opt_out", False)),
                consent_neighbour_asha=bool(rec.get("consent_neighbour_asha", False)),
                asr_hints=list(rec.get("asr_hints") or []),
            )
            prof.history = list(rec.get("history") or [])
            self._extended[hid] = dict(rec.get("ext") or {})
        self._audit_log = list(payload.get("audit_log") or [])

    def configure_household(
        self,
        household_id: str,
        *,
        requester_id: str,
        preferred_language: str = "hi_Latn",
        preferred_dialect: str | None = None,
        communication_style: str = "calm",
        consent_neighbour_asha: bool = False,
        opt_out: bool = False,
        approved_profile: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Store household-specific preferences & consent (strictly caller-scoped)."""
        self._authorize(household_id, requester_id, "configure_household")
        self.register_user(
            household_id,
            preferred_dialect=preferred_dialect,
            opt_out=opt_out,
            consent_neighbour_asha=consent_neighbour_asha,
        )
        self._extended[household_id] = {
            "preferred_language": preferred_language,
            "communication_style": communication_style,
            "approved_profile": dict(approved_profile or {}),
            "updated_at": self._now_iso(),
        }
        self._save_to_disk()
        return self.read_profile(household_id, requester_id=requester_id)

    def read_profile(self, household_id: str, *, requester_id: str) -> dict[str, Any]:
        """Return ONLY this household's long-term profile and history after access check."""
        self._authorize(household_id, requester_id, "read_profile")
        base = super().get_user_context(household_id)
        ext = self._extended.get(household_id, {})
        base["long_term_memory"] = {
            "preferred_language": ext.get("preferred_language", "hi_Latn"),
            "communication_style": ext.get("communication_style", "calm"),
            "approved_profile": dict(ext.get("approved_profile") or {}),
            "longitudinal_risk_history": list(self._tenants[household_id].history) if household_id in self._tenants else [],
        }
        base["current_session"] = dict(self._sessions.get(household_id) or {})
        return base

    def start_new_session(self, household_id: str, *, session_id: str) -> dict[str, Any]:
        """Reset current-session facts so prior nights NEVER populate tonight's safety fields."""
        fresh = {
            "session_id": session_id,
            "started_at": self._now_iso(),
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
        }
        self._sessions[household_id] = fresh
        return dict(fresh)

    def record_checkin(
        self,
        household_id: str,
        assessment: dict[str, Any],
        detected_flags: list[str] | None = None,
    ) -> None:
        super().record_checkin(household_id, assessment, detected_flags)
        self._save_to_disk()

    def prune_retention(self, household_id: str, *, requester_id: str, max_history: int = 30) -> int:
        """Retain only the newest `max_history` longitudinal entries for privacy minimization."""
        self._authorize(household_id, requester_id, "prune_retention")
        prof = self._tenants.get(household_id)
        if prof is None or len(prof.history) <= max_history:
            return 0
        removed = len(prof.history) - max(0, max_history)
        prof.history = prof.history[-max_history:] if max_history > 0 else []
        self._save_to_disk()
        return removed

    def delete_household(self, household_id: str, *, requester_id: str) -> bool:
        """Erase all stored household memory and active session state."""
        self._authorize(household_id, requester_id, "delete_household")
        existed = household_id in self._tenants or household_id in self._extended or household_id in self._sessions
        self._tenants.pop(household_id, None)
        self._extended.pop(household_id, None)
        self._sessions.pop(household_id, None)
        self._save_to_disk()
        return existed

    def get_audit_log(self, household_id: str | None = None) -> list[dict[str, Any]]:
        if household_id is None:
            return list(self._audit_log)
        return [e for e in self._audit_log if e["household_id"] == household_id]
