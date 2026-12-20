# -*- coding: utf-8 -*-
"""AWS Lambda handler for Khidki voice actions (synthesize | start_transcription | get_transcription)."""
from __future__ import annotations

from typing import Any

from khidki_ai.voice import (
    VoiceError,
    get_transcription_status,
    start_transcription,
    synthesize_prompt,
)


def lambda_handler(event: dict[str, Any] | None, context: Any = None) -> dict[str, Any]:
    if not isinstance(event, dict):
        return {"error": "unknown_action"}
    action = event.get("action")
    try:
        if action == "synthesize":
            key = synthesize_prompt(str(event.get("prompt_id") or ""), force=bool(event.get("force", False)))
            return {"audio_key": key}
        if action == "start_transcription":
            job = start_transcription(str(event.get("s3_uri") or ""))
            return {"job_name": job}
        if action == "get_transcription":
            return get_transcription_status(str(event.get("job_name") or ""))
        return {"error": "unknown_action"}
    except VoiceError as exc:
        return {"error": "voice_error", "message": str(exc)}
    except Exception as exc:
        return {"error": "internal_error", "message": str(exc)}
