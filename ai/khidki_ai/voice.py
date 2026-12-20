# -*- coding: utf-8 -*-
"""AWS Polly synthesis (fixed Hindi strings only) and Transcribe hi-IN batch wrapper."""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.request
import uuid
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPTS_JSON_PATH = os.path.join(_AI_DIR, "prompts", "conversation_hi.json")
logger = logging.getLogger("khidki.voice")


class VoiceError(RuntimeError):
    """Raised on invalid prompt, disabled feature flag, or AWS voice failure."""


class VoiceTimeout(VoiceError):
    """Raised when a Transcribe batch job exceeds its timeout."""


@lru_cache(maxsize=1)
def load_prompts(path: str | None = None) -> dict[str, str]:
    p = path or PROMPTS_JSON_PATH
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _s3_exists(s3_client: Any, bucket: str, key: str) -> bool:
    try:
        s3_client.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def synthesize_prompt(
    prompt_id: str,
    *,
    force: bool = False,
    polly_client: Any = None,
    s3_client: Any = None,
) -> str:
    """Synthesize a fixed prompt from conversation_hi.json to S3 audio/prompts/<id>.mp3."""
    prompts = load_prompts()
    if prompt_id not in prompts:
        raise VoiceError(f"Unknown prompt_id {prompt_id!r}; free-text synthesis is prohibited.")
    if prompt_id == "EMERGENCY_LINE" and not _env_bool("EMERGENCY_TEXT_ENABLED", False):
        raise VoiceError("EMERGENCY_LINE synthesis blocked because EMERGENCY_TEXT_ENABLED is false.")

    bucket = os.getenv("AUDIO_BUCKET", "")
    if not bucket:
        raise VoiceError("AUDIO_BUCKET is not configured.")

    key = f"audio/prompts/{prompt_id}.mp3"
    s3 = s3_client or boto3.client("s3", region_name=os.getenv("POLLY_REGION") or "ap-south-1")
    if not force and _s3_exists(s3, bucket, key):
        return key

    polly = polly_client or boto3.client("polly", region_name=os.getenv("POLLY_REGION") or "ap-south-1")
    voice_id = os.getenv("POLLY_VOICE_ID") or "Kajal"
    engine = os.getenv("POLLY_ENGINE") or "neural"

    resp = polly.synthesize_speech(
        OutputFormat="mp3",
        VoiceId=voice_id,
        Engine=engine,
        LanguageCode="hi-IN",
        Text=prompts[prompt_id],
    )
    audio_bytes = resp["AudioStream"].read()
    s3.put_object(Bucket=bucket, Key=key, Body=audio_bytes, ContentType="audio/mpeg")
    return key


def _parse_transcript_payload(payload: dict[str, Any]) -> tuple[str, float | None]:
    results = payload.get("results", {})
    transcripts = results.get("transcripts") or []
    text = transcripts[0].get("transcript", "") if transcripts else ""
    confs: list[float] = []
    for item in results.get("items") or []:
        if item.get("type") == "pronunciation":
            alts = item.get("alternatives") or []
            if alts and alts[0].get("confidence") is not None:
                try:
                    confs.append(float(alts[0]["confidence"]))
                except (TypeError, ValueError):
                    pass
    mean_conf = round(sum(confs) / len(confs), 4) if confs else None
    return text, mean_conf


def _fetch_transcript_json(uri: str, s3_client: Any = None) -> dict[str, Any]:
    parsed = urlparse(uri)
    if parsed.scheme == "s3":
        s3 = s3_client or boto3.client("s3", region_name=os.getenv("TRANSCRIBE_REGION") or "ap-south-1")
        obj = s3.get_object(Bucket=parsed.netloc, Key=parsed.path.lstrip("/"))
        return json.loads(obj["Body"].read().decode("utf-8"))
    if parsed.scheme in ("http", "https"):
        with urllib.request.urlopen(uri, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    raise VoiceError(f"Unsupported transcript URI scheme: {uri!r}")


def start_transcription(
    s3_uri: str,
    *,
    transcribe_client: Any = None,
) -> str:
    if not s3_uri or not s3_uri.startswith("s3://"):
        raise VoiceError(f"Invalid s3_uri: {s3_uri!r}")
    region = os.getenv("TRANSCRIBE_REGION") or "ap-south-1"
    tc = transcribe_client or boto3.client("transcribe", region_name=region)
    job_name = f"khidki-{uuid.uuid4().hex[:8]}"
    kwargs: dict[str, Any] = {
        "TranscriptionJobName": job_name,
        "LanguageCode": "hi-IN",
        "Media": {"MediaFileUri": s3_uri},
    }
    bucket = os.getenv("AUDIO_BUCKET", "")
    if bucket:
        kwargs["OutputBucketName"] = bucket
    tc.start_transcription_job(**kwargs)
    return job_name


def get_transcription_status(
    job_name: str,
    *,
    transcribe_client: Any = None,
    s3_client: Any = None,
) -> dict[str, Any]:
    region = os.getenv("TRANSCRIBE_REGION") or "ap-south-1"
    tc = transcribe_client or boto3.client("transcribe", region_name=region)
    resp = tc.get_transcription_job(TranscriptionJobName=job_name)
    job = resp["TranscriptionJob"]
    state = job["TranscriptionJobStatus"]
    if state == "COMPLETED":
        uri = job["Transcript"]["TranscriptFileUri"]
        payload = _fetch_transcript_json(uri, s3_client=s3_client)
        text, asr_conf = _parse_transcript_payload(payload)
        return {"state": "COMPLETED", "text": text, "asr_confidence": asr_conf, "job_name": job_name}
    if state == "FAILED":
        return {
            "state": "FAILED",
            "reason": job.get("FailureReason", "Transcription failed"),
            "job_name": job_name,
        }
    return {"state": state, "job_name": job_name}


def transcribe_audio(
    s3_uri: str,
    *,
    transcribe_client: Any = None,
    s3_client: Any = None,
    poll_interval: float = 3.0,
    timeout: float = 120.0,
) -> dict[str, Any]:
    """Start hi-IN batch transcription, poll until completion, and return text + mean word confidence."""
    region = os.getenv("TRANSCRIBE_REGION") or "ap-south-1"
    tc = transcribe_client or boto3.client("transcribe", region_name=region)
    job_name = start_transcription(s3_uri, transcribe_client=tc)

    deadline = time.monotonic() + timeout
    while True:
        res = get_transcription_status(job_name, transcribe_client=tc, s3_client=s3_client)
        if res["state"] == "COMPLETED":
            return {"text": res["text"], "asr_confidence": res["asr_confidence"], "job_name": job_name}
        if res["state"] == "FAILED":
            raise VoiceError(f"Transcription job {job_name} failed: {res.get('reason')}")
        if time.monotonic() >= deadline:
            raise VoiceTimeout(f"Transcription job {job_name} timed out after {timeout}s.")
        time.sleep(min(poll_interval, max(0.0, deadline - time.monotonic())))
