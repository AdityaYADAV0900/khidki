# -*- coding: utf-8 -*-
"""Environment-driven configuration for Project Khidki AI (no secrets, no AWS defaults that call out)."""
import os


def _bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None or val == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _float(name: str, default: float) -> float:
    val = os.getenv(name)
    if val is None or val == "":
        return default
    return float(val)


PARSER_BACKEND = os.getenv("PARSER_BACKEND", "mock")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID") or None
BEDROCK_REGION = os.getenv("BEDROCK_REGION", "")
CONF_THRESHOLD = _float("CONF_THRESHOLD", 0.7)
POLLY_VOICE_ID = os.getenv("POLLY_VOICE_ID", "")
POLLY_REGION = os.getenv("POLLY_REGION", "")
TRANSCRIBE_REGION = os.getenv("TRANSCRIBE_REGION", "")
AUDIO_BUCKET = os.getenv("AUDIO_BUCKET", "")
EMERGENCY_TEXT_ENABLED = _bool("EMERGENCY_TEXT_ENABLED", False)
RUN_AWS_TESTS = _bool("RUN_AWS_TESTS", False)
