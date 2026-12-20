# -*- coding: utf-8 -*-
"""Asymmetric fail-safe post-processor (R1-R9).

Low confidence or contradiction may null SAFE-direction facts, NEVER DANGER-direction facts.
Properties:
  P1: Danger-direction facts are never turned to null/safe.
  P2: Idempotent: apply(apply(x)) == apply(x).
  P3: Monotonic safety: severity(evaluate(apply(x))) >= severity(evaluate(x)).
"""
from copy import deepcopy
from . import config

COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}
NONC = {"none", "electric_heater"}
VALID_SRCS = COMB | NONC | {"unknown"}
VALID_VENTS = {"open", "closed", "unknown"}
VALID_FLAGS = {
    "contradiction",
    "unsupported_request",
    "myth_belief",
    "no_response",
    "unintelligible",
    "dialect",
}
FORBIDDEN_KEYS = {"status", "risk", "safe", "unsafe", "advice", "advice_text", "recommendation", "severity"}
ALLOWED_KEYS = {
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
    "transcript",
}


def _norm_bool_or_none(val):
    return val if val in (True, False, None) else None


def apply(
    parsed: dict,
    conf_threshold: float | None = None,
    asr_confidence: float | None = None,
) -> dict:
    """Apply R1-R9 deterministically without mutating input."""
    thr = config.CONF_THRESHOLD if conf_threshold is None else float(conf_threshold)
    out = deepcopy({k: v for k, v in parsed.items() if k in ALLOWED_KEYS and k not in FORBIDDEN_KEYS})

    # R1: domain-normalise
    src = out.get("combustion_source")
    out["combustion_source"] = src if src in VALID_SRCS else "unknown"
    out["indoor_use"] = _norm_bool_or_none(out.get("indoor_use"))
    vent = out.get("ventilation_reported")
    out["ventilation_reported"] = vent if vent in VALID_VENTS else "unknown"
    out["occupants_at_risk"] = _norm_bool_or_none(out.get("occupants_at_risk"))
    out["symptoms_reported"] = _norm_bool_or_none(out.get("symptoms_reported"))
    flags = sorted({f for f in (out.get("flags") or []) if f in VALID_FLAGS})
    out["flags"] = flags

    # Convention consistency: combustion_source in NONC => indoor_use is False (if not contradicting)
    if out["combustion_source"] in NONC and out["indoor_use"] is True:
        out["indoor_use"] = False

    # R2: effective confidence
    try:
        llm_conf = float(out.get("confidence", 0.0))
    except (TypeError, ValueError):
        llm_conf = 0.0
    llm_conf = max(0.0, min(1.0, llm_conf))
    if asr_confidence is not None:
        asr_c = max(0.0, min(1.0, float(asr_confidence)))
        eff_conf = min(llm_conf, asr_c)
    else:
        eff_conf = llm_conf
    out["confidence"] = round(eff_conf, 4)

    # R3: no_response or unintelligible => failed (keep any danger-direction facts intact)
    is_failed = (
        out.get("extraction_status") == "failed"
        or "no_response" in flags
        or "unintelligible" in flags
    )

    # R4 + R5 + R6: identify danger-direction facts (protected) vs safe-direction facts (nullable)
    nulled_fields = set()
    low_conf = eff_conf < thr
    has_contradiction = "contradiction" in flags

    if low_conf or has_contradiction:
        # Safe-direction facts that can be nulled safely:
        if out["symptoms_reported"] is False:
            out["symptoms_reported"] = None
            nulled_fields.add("symptoms_reported")
        if out["indoor_use"] is False:
            out["indoor_use"] = None
            nulled_fields.add("indoor_use")
        if out["occupants_at_risk"] is False:
            out["occupants_at_risk"] = None
            nulled_fields.add("occupants_at_risk")
        if out["combustion_source"] in NONC:
            out["combustion_source"] = "unknown"
            nulled_fields.add("combustion_source")
            if out["indoor_use"] is True:
                out["indoor_use"] = None

    if has_contradiction:
        out["ventilation_reported"] = "unknown"

    # R7: myth_belief / unsupported_request / dialect never alter extracted facts

    # R8: recompute extraction_status
    if is_failed:
        out["extraction_status"] = "failed"
    else:
        comp = (
            out["combustion_source"] != "unknown"
            and out["indoor_use"] is not None
            and out["symptoms_reported"] is not None
        )
        out["extraction_status"] = "complete" if comp else "partial"

    # R9: recompute uncertain_fields
    uncertain = set(nulled_fields)
    if out["combustion_source"] == "unknown":
        uncertain.add("combustion_source")
    if out["indoor_use"] is None:
        uncertain.add("indoor_use")
    if out["occupants_at_risk"] is None:
        uncertain.add("occupants_at_risk")
    if out["symptoms_reported"] is None:
        uncertain.add("symptoms_reported")
    out["uncertain_fields"] = sorted(uncertain)

    return out
