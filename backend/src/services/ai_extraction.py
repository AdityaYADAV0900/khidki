# -*- coding: utf-8 -*-
"""Canonical backend-facing AI Extraction adapter wrapping ai/khidki_ai."""
from __future__ import annotations

import os
import sys
import threading
import time
from typing import Any

from ..models import validate_parsed_response

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_AI_DIR = os.path.join(_REPO_ROOT, "ai")

FORBIDDEN_EXTRACTION_KEYS = frozenset({
    "status",
    "risk",
    "safe",
    "unsafe",
    "advice",
    "advice_text",
    "recommendation",
    "severity",
})

APPROVED_EXTRACTION_KEYS = frozenset({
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
})


def _fail_safe_extraction(
    household_id: str,
    transcript: str = "",
    *,
    flags: list[str] | None = None,
    status: str = "failed",
) -> dict[str, Any]:
    """Conservative fail-safe extraction: unknown/null only, never False."""
    return {
        "household_id": household_id,
        "combustion_source": "unknown",
        "indoor_use": None,
        "ventilation_reported": "unknown",
        "occupants_at_risk": None,
        "symptoms_reported": None,
        "confidence": 0.0,
        "uncertain_fields": [
            "combustion_source",
            "indoor_use",
            "ventilation_reported",
            "occupants_at_risk",
            "symptoms_reported",
        ],
        "extraction_status": status if status in ("failed", "partial", "complete") else "failed",
        "flags": list(flags or []),
        "transcript": transcript,
    }


def _sanitize_parsed(raw: dict[str, Any], household_id: str, transcript: str) -> dict[str, Any]:
    """Strip forbidden keys, enforce approved schema fields, and never turn None into False."""
    if not isinstance(raw, dict):
        return _fail_safe_extraction(household_id, transcript, flags=["invalid_model_output"])

    forbidden_present = [k for k in FORBIDDEN_EXTRACTION_KEYS if k in raw]
    cleaned: dict[str, Any] = {k: v for k, v in raw.items() if k in APPROVED_EXTRACTION_KEYS}
    cleaned["household_id"] = household_id
    if "transcript" not in cleaned or not isinstance(cleaned.get("transcript"), str):
        cleaned["transcript"] = transcript

    # Ensure flags is a list of strings and record any forbidden-key stripping
    flags = [str(x) for x in (cleaned.get("flags") or []) if x is not None]
    if forbidden_present:
        flags.append("forbidden_model_fields_rejected")
    cleaned["flags"] = flags

    if "uncertain_fields" not in cleaned or not isinstance(cleaned.get("uncertain_fields"), list):
        cleaned["uncertain_fields"] = []

    try:
        validate_parsed_response(cleaned)
    except Exception:
        return _fail_safe_extraction(household_id, transcript, flags=flags + ["schema_validation_failed"])

    return cleaned


class AIExtractionService:
    """Managed, tenant-isolated adapter around the existing KhidkiPipeline."""

    def __init__(
        self,
        *,
        provider: str | None = None,
        timeout_seconds: float = 20.0,
        pipeline: Any | None = None,
    ) -> None:
        self.provider = (provider or os.getenv("KHIDKI_EXTRACTION_PROVIDER", "local")).strip().lower()
        self.timeout_seconds = float(timeout_seconds)
        self._pipeline = pipeline
        self._lock = threading.Lock()

    def _get_pipeline(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline
        with self._lock:
            if self._pipeline is not None:
                return self._pipeline
            if os.path.isdir(os.path.join(_AI_DIR, "khidki_ai")) and _AI_DIR not in sys.path:
                sys.path.insert(0, _AI_DIR)
            from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS  # type: ignore

            preset_name = (
                "F_trained_hybrid_rag_star"
                if "F_trained_hybrid_rag_star" in PIPELINE_PRESETS
                else "E_hybrid_rag_star"
            )
            self._pipeline = KhidkiPipeline(PIPELINE_PRESETS[preset_name])
            return self._pipeline

    def extract(
        self,
        household_id: str,
        transcript: str,
        language: str = "hi",
        asr_confidence: float | None = None,
    ) -> dict[str, Any]:
        """Extract structured facts only. Never returns safety classifications or advice."""
        hid = str(household_id or "").strip() or "unknown-household"
        text = str(transcript or "").strip()
        t0 = time.perf_counter()

        if not text:
            return {
                "parsed": _fail_safe_extraction(hid, "", flags=["empty_transcript"], status="failed"),
                "provider": self.provider,
                "language": language,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "ok": False,
                "error_code": "EMPTY_TRANSCRIPT",
            }

        try:
            pipe = self._get_pipeline()
            result = pipe.run_checkin(hid, text)
            parsed_raw = result.get("parsed") if isinstance(result, dict) else None
            parsed = _sanitize_parsed(parsed_raw or {}, hid, text)
            if asr_confidence is not None:
                try:
                    c = float(asr_confidence)
                    if 0.0 <= c <= 1.0:
                        parsed["confidence"] = round(min(float(parsed.get("confidence", 0.0)), c), 4)
                        if c < 0.6 and "low_asr_confidence" not in parsed["flags"]:
                            parsed["flags"].append("low_asr_confidence")
                except (TypeError, ValueError):
                    pass
            return {
                "parsed": parsed,
                "provider": self.provider,
                "language": language,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "ok": parsed.get("extraction_status") != "failed",
                "error_code": None,
            }
        except Exception:
            # Never leak internal model exception traces to callers/frontend.
            return {
                "parsed": _fail_safe_extraction(hid, text, flags=["extraction_exception"], status="failed"),
                "provider": self.provider,
                "language": language,
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "ok": False,
                "error_code": "EXTRACTION_FAILED",
            }
