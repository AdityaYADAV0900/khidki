# -*- coding: utf-8 -*-
"""Responses & Risk Assessment orchestration (B3): parser -> schema validate -> khidki_rules.evaluate -> persist -> escalate."""
from __future__ import annotations

import os
import sys
from typing import Any, Callable

_LAYERS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "layers")
if _LAYERS_DIR not in sys.path:
    sys.path.insert(0, _LAYERS_DIR)

from khidki_rules import assert_safe_output, evaluate  # noqa: E402

from .checkins import _find_checkin
from .escalations import maybe_escalate
from .models import ApiError, new_id, now_ist_iso, today_ist, validate_parsed_response
from .storage import InMemoryKhidkiStore

DEFAULT_DISCLAIMER = "Self-reported check-in only. Not a CO measurement, diagnosis or safety guarantee."

FORBIDDEN_PARSER_KEYS = {"status", "risk", "safe", "unsafe", "advice", "advice_text", "recommendation", "severity"}


def _failed_parsed(household_id: str, transcript: str = "", flags: list[str] | None = None) -> dict[str, Any]:
    return {
        "household_id": household_id,
        "combustion_source": "unknown",
        "indoor_use": None,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": None,
        "confidence": 0.0,
        "uncertain_fields": ["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
        "extraction_status": "failed",
        "flags": list(flags or []),
        "transcript": transcript,
    }


def warm_ai_pipeline() -> Any:
    """Load and cache the trained hybrid RAG+STaR AI pipeline once so requests stay fast."""
    global _CACHED_AI_PIPE
    if _CACHED_AI_PIPE is not None:
        return _CACHED_AI_PIPE
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ai_dir = os.path.join(repo_root, "ai")
    if os.path.isdir(os.path.join(ai_dir, "khidki_ai")):
        if ai_dir not in sys.path:
            sys.path.insert(0, ai_dir)
        from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS  # type: ignore

        preset = "F_trained_hybrid_rag_star" if "F_trained_hybrid_rag_star" in PIPELINE_PRESETS else "E_hybrid_rag_star"
        _CACHED_AI_PIPE = KhidkiPipeline(PIPELINE_PRESETS[preset])
    return _CACHED_AI_PIPE


def _sync_tenant_rag_memory(
    store: InMemoryKhidkiStore | None,
    pipe: Any,
    household_id: str,
    *,
    household: dict[str, Any] | None = None,
    write_back: bool = False,
) -> None:
    """Persist & isolate per-user TenantMemoryStore RAG history in store (`TENANT_RAG#<household_id>`)."""
    if store is None or pipe is None or not hasattr(pipe, "tenants"):
        return
    pk = f"TENANT_RAG#{household_id}"
    if not write_back:
        rec = store.get_item(pk, "PROFILE")
        consent = (household or {}).get("consent") or {}
        if rec:
            prof = pipe.tenants.register_user(
                household_id,
                preferred_dialect=rec.get("preferred_dialect"),
                opt_out=bool(rec.get("opt_out", False)),
                consent_neighbour_asha=bool(rec.get("consent_neighbour_asha", consent.get("neighbour") or consent.get("asha"))),
                asr_hints=list(rec.get("asr_hints") or []),
            )
            prof.history = list(rec.get("history") or [])[-20:]
        elif household is not None:
            pipe.tenants.register_user(
                household_id,
                consent_neighbour_asha=bool(consent.get("neighbour") or consent.get("asha")),
            )
    else:
        prof = pipe.tenants._tenants.get(household_id)
        if prof is not None:
            store.put_item(
                pk,
                "PROFILE",
                {
                    "household_id": household_id,
                    "preferred_dialect": prof.preferred_dialect,
                    "opt_out": prof.opt_out,
                    "consent_neighbour_asha": prof.consent_neighbour_asha,
                    "asr_hints": list(prof.asr_hints)[-12:],
                    "history": list(prof.history)[-20:],
                },
            )


def default_mock_parser(
    transcript: str,
    household_id: str,
    *,
    store: InMemoryKhidkiStore | None = None,
    household: dict[str, Any] | None = None,
    **_kwargs: Any,
) -> dict[str, Any]:
    """Use trained hybrid RAG+STaR AI pipeline when present in repo, else safe offline fallback."""
    if not str(transcript or "").strip():
        return _failed_parsed(household_id, transcript="", flags=["no_response"])
    try:
        pipe = warm_ai_pipeline()
        if pipe is not None:
            _sync_tenant_rag_memory(store, pipe, household_id, household=household, write_back=False)
            out = pipe.run_checkin(household_id, transcript, record_history=True)
            _sync_tenant_rag_memory(store, pipe, household_id, household=household, write_back=True)
            return out["parsed"]
    except Exception:
        pass
    return {
        "household_id": household_id,
        "combustion_source": "unknown",
        "indoor_use": None,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": None,
        "confidence": 0.2,
        "uncertain_fields": ["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
        "extraction_status": "partial",
        "flags": [],
        "transcript": str(transcript),
    }


_CACHED_AI_PIPE: Any = None


def evaluate_and_persist(
    store: InMemoryKhidkiStore,
    *,
    household: dict[str, Any],
    checkin_id: str,
    raw_parsed: Any,
    transcript: str = "",
    actor: str = "system",
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Validate ParsedResponse (fail-safe to failed->UNKNOWN), call khidki_rules.evaluate, persist & escalate."""
    hid = household["household_id"]
    schema_failed = False

    if isinstance(raw_parsed, dict):
        sanitized = {k: v for k, v in raw_parsed.items() if k not in FORBIDDEN_PARSER_KEYS}
        sanitized["household_id"] = hid
    else:
        sanitized = None

    ok, errs = validate_parsed_response(sanitized)
    if not ok or sanitized is None:
        schema_failed = True
        sanitized = _failed_parsed(hid, transcript=transcript)

    core = evaluate(sanitized)
    assert_safe_output(core)

    ts = now_ist_iso()
    assessment = {
        "assessment_id": new_id("ASM"),
        "household_id": hid,
        "checkin_id": checkin_id,
        "status": core["status"],
        "matched_rule_ids": list(core["matched_rule_ids"]),
        "advice_status": core["advice_status"],
        "advice_text": core["advice_text"],
        "rule_set_version": core["rule_set_version"],
        "evidence": dict(core.get("evidence") or {}),
        "disclaimer": core.get("disclaimer") or DEFAULT_DISCLAIMER,
        "created_at": ts,
    }

    store.put_item(f"HOUSEHOLD#{hid}", f"ASSESS#{ts}", {"assessment": assessment})

    # Update TONIGHT summary row for GSI1 ward dashboard queries
    date_str = today_ist()
    ward_id = household["ward_id"]
    store.put_item(
        f"WARD#{ward_id}",
        f"TONIGHT#{date_str}#{hid}",
        {
            "GSI1PK": f"WARD#{ward_id}",
            "GSI1SK": f"TONIGHT#{date_str}#{assessment['status']}#{hid}",
            "household_id": hid,
            "ward_id": ward_id,
            "date": date_str,
            "status": assessment["status"],
            "matched_rule_ids": assessment["matched_rule_ids"],
            "assessment_id": assessment["assessment_id"],
            "updated_at": ts,
        },
    )

    store.write_audit(
        actor=actor,
        action="ASSESS_RISK",
        entity=assessment["assessment_id"],
        rule_ids=assessment["matched_rule_ids"],
        detail={"household_id": hid, "status": assessment["status"], "schema_failed": schema_failed},
    )

    esc = maybe_escalate(store, household=household, assessment=assessment, actor=actor)
    return assessment, esc


def submit_checkin_response(
    store: InMemoryKhidkiStore,
    checkin_id: str,
    payload: dict[str, Any],
    *,
    parser_fn: Callable[..., dict[str, Any]] | None = None,
    actor: str = "call_adapter",
    allow_multiturn_update: bool = False,
) -> dict[str, Any]:
    """Handle POST /api/v1/checkins/{id}/responses."""
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")

    chk = _find_checkin(store, checkin_id)
    if not allow_multiturn_update and chk["state"] in ("COMPLETED", "NO_RESPONSE"):
        raise ApiError(409, "conflict", f"Check-in {checkin_id!r} is already in terminal state {chk['state']}.")

    hid = chk["household_id"]
    hh = store.get_item(f"HOUSEHOLD#{hid}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {hid!r} not found.")

    transcript = payload.get("transcript")
    parsed_override = payload.get("parsed_response")
    if transcript is None and parsed_override is None and not payload.get("no_response"):
        raise ApiError(400, "validation_error", "transcript or parsed_response is required.")

    if payload.get("no_response"):
        raw_parsed = _failed_parsed(hid, transcript="", flags=["no_response"])
        terminal_state = "NO_RESPONSE"
    elif parsed_override is not None:
        raw_parsed = parsed_override
        terminal_state = "COMPLETED"
    else:
        fn = parser_fn or default_mock_parser
        try:
            if fn is default_mock_parser:
                raw_parsed = fn(str(transcript), hid, store=store, household=hh)
            else:
                raw_parsed = fn(str(transcript), hid)
        except Exception:
            raw_parsed = _failed_parsed(hid, transcript=str(transcript))
        terminal_state = "NO_RESPONSE" if (
            isinstance(raw_parsed, dict) and "no_response" in (raw_parsed.get("flags") or [])
        ) else "COMPLETED"

    assessment, esc = evaluate_and_persist(
        store,
        household=hh,
        checkin_id=checkin_id,
        raw_parsed=raw_parsed,
        transcript=str(transcript or ""),
        actor=actor,
    )

    chk["state"] = terminal_state
    chk["ended_at"] = now_ist_iso()
    chk["transcript"] = transcript
    chk["parsed"] = raw_parsed if isinstance(raw_parsed, dict) else None
    chk["assessment"] = assessment
    if isinstance(payload.get("turns"), list):
        chk["turns"] = payload["turns"]
    store.put_item(chk["PK"], chk["SK"], chk)

    return {
        "checkin_id": checkin_id,
        "state": terminal_state,
        "assessment": assessment,
        "escalation": esc,
    }


def evaluate_risk_assessment(
    store: InMemoryKhidkiStore,
    payload: dict[str, Any],
    *,
    actor: str = "internal",
) -> dict[str, Any]:
    """Handle POST /api/v1/risk-assessments (evaluate a ParsedResponse directly)."""
    if not isinstance(payload, dict):
        raise ApiError(400, "validation_error", "Request body must be a JSON object.")
    parsed = payload.get("parsed_response") if "parsed_response" in payload else payload
    if not isinstance(parsed, dict):
        raise ApiError(422, "unparseable_response", "ParsedResponse payload must be a JSON object.")
    hid = str(parsed.get("household_id") or payload.get("household_id") or "").strip()
    if not hid:
        raise ApiError(400, "validation_error", "household_id is required.")

    hh = store.get_item(f"HOUSEHOLD#{hid}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {hid!r} not found.")

    chk_id = str(payload.get("checkin_id") or new_id("CHK"))
    assessment, esc = evaluate_and_persist(
        store,
        household=hh,
        checkin_id=chk_id,
        raw_parsed=parsed,
        transcript=str(parsed.get("transcript") or ""),
        actor=actor,
    )
    return {"assessment": assessment, "escalation": esc}
