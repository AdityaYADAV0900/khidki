# -*- coding: utf-8 -*-
"""AWS Lambda handler for Khidki parser routed through AiInferenceAdapter v2.0 (never raises)."""
from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Any

from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.parser import failed_response
from khidki_ai.pipeline import KhidkiPipeline
from khidki_ai.postprocess import FORBIDDEN_KEYS

logger = logging.getLogger(__name__)

_V1_KEYS = {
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
_LAST_ENVELOPE: dict[str, Any] | None = None


@lru_cache(maxsize=1)
def _get_adapter() -> AiInferenceAdapter:
    """Lazily initialize and reuse warm AiInferenceAdapter v2.0 across Lambda invocations."""
    backend = "bedrock" if (os.getenv("PARSER_BACKEND", "mock").lower() == "bedrock" and os.getenv("BEDROCK_MODEL_ID")) else "local"
    conf_thr = float(os.getenv("CONF_THRESHOLD")) if os.getenv("CONF_THRESHOLD") else None
    timeout_ms = float(os.getenv("AI_TIMEOUT_MS") or 2500.0)
    return AiInferenceAdapter(
        timeout_ms=timeout_ms,
        backend=backend,
        conf_threshold=conf_thr,
    )


def _get_pipeline() -> KhidkiPipeline:
    """Backward-compatible accessor returning the adapter's safety pipeline."""
    return _get_adapter().safety_pipeline


def get_last_envelope() -> dict[str, Any] | None:
    """Inspect the latest Contract v2.0 envelope produced inside Lambda without mutating v1 output."""
    return _LAST_ENVELOPE


def to_legacy_parsed_v1(envelope: dict[str, Any], household_id: str = "UNKNOWN") -> dict[str, Any]:
    """Convert AiInferenceAdapter v2.0 envelope to strict ParsedResponse v1.0 (additionalProperties=false)."""
    ext = envelope.get("structured_extraction")
    if not isinstance(ext, dict):
        return failed_response(household_id, transcript="")
    clean = {k: v for k, v in ext.items() if k in _V1_KEYS and k not in FORBIDDEN_KEYS}
    clean["household_id"] = str(clean.get("household_id") or household_id or "UNKNOWN")
    return clean


def invoke_adapter_v2(event: dict[str, Any] | None, context: Any = None) -> dict[str, Any]:
    """Execute Lambda event through AiInferenceAdapter v2.0 and return full Contract v2.0 envelope."""
    global _LAST_ENVELOPE
    adapter = _get_adapter()
    req_id = getattr(context, "aws_request_id", None) if context is not None else None
    if not isinstance(event, dict):
        env = adapter.infer(tenant_id="UNKNOWN", transcript="", request_id=req_id)
        _LAST_ENVELOPE = env
        return env

    hid = str(event.get("household_id") or event.get("tenant_id") or "UNKNOWN")
    req_id = event.get("request_id") or req_id
    transcript = event.get("transcript")
    turns = event.get("turns")
    if (transcript is not None and not isinstance(transcript, str)) or (turns is not None and not isinstance(turns, list)):
        parsed_fail = failed_response(hid, transcript="")
        env = {
            "contract_version": "2.0",
            "model_version": adapter.model_version,
            "request_id": str(req_id or "REQ-INVALID"),
            "tenant_id": hid,
            "structured_extraction": parsed_fail,
            "confidence": float(parsed_fail["confidence"]),
            "uncertain_fields": list(parsed_fail["uncertain_fields"]),
            "extraction_status": "failed",
            "evidence_spans": [],
            "processing_latency_ms": 0.0,
            "model_error_status": "failed_input",
            "conversational_response": None,
            "dashboard_modules": {},
        }
        _LAST_ENVELOPE = env
        return env

    asr_conf = event.get("asr_confidence")
    try:
        parsed_asr_conf = float(asr_conf) if asr_conf is not None else None
    except (TypeError, ValueError):
        parsed_asr_conf = None
    env = adapter.infer(
        tenant_id=hid,
        transcript=transcript,
        turns=turns,
        request_id=req_id,
        asr_confidence=parsed_asr_conf,
        include_conversation=bool(event.get("include_conversation", False)),
        weather_alert=event.get("weather_alert") if isinstance(event.get("weather_alert"), dict) else None,
    )
    _LAST_ENVELOPE = env
    logger.info(
        "khidki_parser_v2 request_id=%s tenant_id=%s model_version=%s error_status=%s latency_ms=%s",
        env.get("request_id"),
        env.get("tenant_id"),
        env.get("model_version"),
        env.get("model_error_status"),
        env.get("processing_latency_ms"),
    )
    return env


def lambda_handler(event: dict[str, Any] | None, context: Any = None) -> dict[str, Any]:
    """Lambda parser entrypoint routed via AiInferenceAdapter v2.0.

    Returns ParsedResponse v1.0 by default for backward compatibility, or the full
    Contract v2.0 envelope when `event['contract_version'] == '2.0'`. Never raises.
    """
    hid = "UNKNOWN"
    transcript = ""
    try:
        if isinstance(event, dict):
            hid = str(event.get("household_id") or event.get("tenant_id") or "UNKNOWN")
            if isinstance(event.get("transcript"), str):
                transcript = event["transcript"]
        env = invoke_adapter_v2(event, context=context)
        if isinstance(event, dict) and str(event.get("contract_version") or "") == "2.0":
            return env
        return to_legacy_parsed_v1(env, household_id=hid)
    except Exception:
        return failed_response(hid, transcript=transcript)
