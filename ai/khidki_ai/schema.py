# -*- coding: utf-8 -*-
"""Schema loading, validation (with zero-dependency Lambda fallback), and construction helpers."""
from __future__ import annotations

import json
import os
from functools import lru_cache

try:
    import jsonschema  # type: ignore
except ImportError:  # AWS Lambda runtime without bundled jsonschema
    jsonschema = None

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_AI_DIR)
_CANDIDATE_SCHEMAS = (
    os.path.join(_REPO_ROOT, "shared", "contracts", "parsed_response.schema.json"),
    os.path.join(_REPO_ROOT, "shared_contracts", "parsed_response.schema.json"),
)

CRITICAL_FIELDS = ("combustion_source", "indoor_use", "symptoms_reported")
_VALID_SRCS = {"coal_brazier", "wood_fire", "charcoal", "other_combustion", "electric_heater", "none", "unknown"}
_VALID_VENTS = {"open", "closed", "unknown"}
_VALID_EXT = {"complete", "partial", "failed"}
_VALID_FLAGS = {"contradiction", "unsupported_request", "myth_belief", "no_response", "unintelligible", "dialect"}
_VALID_UNCERTAIN = {"combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported"}
_REQUIRED = {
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
_ALLOWED = _REQUIRED | {"transcript"}


@lru_cache(maxsize=1)
def load_schema(path: str | None = None) -> dict:
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    for cand in _CANDIDATE_SCHEMAS:
        if os.path.exists(cand):
            with open(cand, encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError(f"ParsedResponse schema not found in {_CANDIDATE_SCHEMAS}")


def _validate_fallback(obj: dict) -> None:
    missing = _REQUIRED - set(obj.keys())
    if missing:
        raise ValueError(f"ParsedResponse missing required keys: {sorted(missing)}")
    extra = set(obj.keys()) - _ALLOWED
    if extra:
        raise ValueError(f"ParsedResponse unexpected keys: {sorted(extra)}")
    if not isinstance(obj["household_id"], str) or not obj["household_id"]:
        raise ValueError("ParsedResponse invalid household_id")
    if obj["combustion_source"] not in _VALID_SRCS:
        raise ValueError(f"Invalid combustion_source: {obj['combustion_source']!r}")
    for k in ("indoor_use", "occupants_at_risk", "symptoms_reported"):
        if obj[k] not in (True, False, None):
            raise ValueError(f"Invalid {k}: {obj[k]!r}")
    if obj["ventilation_reported"] not in _VALID_VENTS:
        raise ValueError(f"Invalid ventilation_reported: {obj['ventilation_reported']!r}")
    conf = obj["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
        raise ValueError(f"Invalid confidence: {conf!r}")
    if not isinstance(obj["uncertain_fields"], list) or not set(obj["uncertain_fields"]) <= _VALID_UNCERTAIN:
        raise ValueError("Invalid uncertain_fields")
    if obj["extraction_status"] not in _VALID_EXT:
        raise ValueError(f"Invalid extraction_status: {obj['extraction_status']!r}")
    if not isinstance(obj["flags"], list) or not set(obj["flags"]) <= _VALID_FLAGS:
        raise ValueError("Invalid flags")
    if "transcript" in obj and not isinstance(obj["transcript"], str):
        raise ValueError("Invalid transcript type")


def validate_parsed(obj: dict) -> None:
    """Validate a ParsedResponse dict against shared ParsedResponse v1.0 schema."""
    if not isinstance(obj, dict):
        raise ValueError(f"ParsedResponse must be a dict, got {type(obj).__name__}")
    if jsonschema is not None:
        try:
            jsonschema.validate(instance=obj, schema=load_schema())
            return
        except jsonschema.ValidationError as exc:
            loc = ".".join(str(x) for x in exc.absolute_path) or "<root>"
            raise ValueError(f"ParsedResponse invalid at {loc}: {exc.message}") from exc
    _validate_fallback(obj)


def make_parsed(household_id: str, **fields) -> dict:
    """Build a schema-valid ParsedResponse dict with safe defaults."""
    obj = {
        "household_id": household_id,
        "combustion_source": fields.get("combustion_source", "unknown"),
        "indoor_use": fields.get("indoor_use", None),
        "ventilation_reported": fields.get("ventilation_reported", "unknown"),
        "occupants_at_risk": fields.get("occupants_at_risk", None),
        "symptoms_reported": fields.get("symptoms_reported", None),
        "confidence": float(fields.get("confidence", 0.0)),
        "uncertain_fields": list(fields.get("uncertain_fields", [])),
        "extraction_status": fields.get("extraction_status", "partial"),
        "flags": list(fields.get("flags", [])),
    }
    if "transcript" in fields and fields["transcript"] is not None:
        obj["transcript"] = fields["transcript"]
    return obj
