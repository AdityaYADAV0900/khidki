# -*- coding: utf-8 -*-
"""Mocked AWS Polly, Transcribe, S3, and SimulatedAdapter tests using botocore Stubber."""
import io
import json
import logging

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber

from khidki_ai.telephony import SimulatedAdapter
from khidki_ai.voice import VoiceError, VoiceTimeout, synthesize_prompt, transcribe_audio


def test_synthesize_skips_if_cached_and_uploads_when_missing(monkeypatch):
    monkeypatch.setenv("AUDIO_BUCKET", "khidki-test-audio")
    monkeypatch.setenv("POLLY_VOICE_ID", "Kajal")
    monkeypatch.setenv("POLLY_REGION", "ap-south-1")

    s3 = boto3.client("s3", region_name="ap-south-1")
    polly = boto3.client("polly", region_name="ap-south-1")

    # Case 1: already exists -> head_object succeeds, no Polly call
    with Stubber(s3) as s3_stub, Stubber(polly):
        s3_stub.add_response("head_object", {"ContentLength": 123}, {"Bucket": "khidki-test-audio", "Key": "audio/prompts/Q1.mp3"})
        key = synthesize_prompt("Q1", polly_client=polly, s3_client=s3)
        assert key == "audio/prompts/Q1.mp3"

    # Case 2: 404 on head_object -> calls Polly + put_object
    with Stubber(s3) as s3_stub, Stubber(polly) as p_stub:
        s3_stub.add_client_error("head_object", service_error_code="404", http_status_code=404)
        p_stub.add_response(
            "synthesize_speech",
            {"AudioStream": StreamingBody(io.BytesIO(b"ID3mp3"), 6)},
            {
                "OutputFormat": "mp3",
                "VoiceId": "Kajal",
                "Engine": "neural",
                "LanguageCode": "hi-IN",
                "Text": ANY,
            },
        )
        s3_stub.add_response(
            "put_object",
            {"ETag": '"abc"'},
            {"Bucket": "khidki-test-audio", "Key": "audio/prompts/Q1.mp3", "Body": b"ID3mp3", "ContentType": "audio/mpeg"},
        )
        key2 = synthesize_prompt("Q1", polly_client=polly, s3_client=s3)
        assert key2 == "audio/prompts/Q1.mp3"


def test_synthesize_refuses_emergency_when_flag_off_and_unknown_text(monkeypatch):
    monkeypatch.setenv("AUDIO_BUCKET", "khidki-test-audio")
    monkeypatch.setenv("EMERGENCY_TEXT_ENABLED", "false")
    with pytest.raises(VoiceError):
        synthesize_prompt("EMERGENCY_LINE")
    with pytest.raises(VoiceError):
        synthesize_prompt("ARBITRARY_FREE_TEXT")


def test_transcribe_happy_path_failed_and_timeout(monkeypatch):
    monkeypatch.setenv("AUDIO_BUCKET", "khidki-test-audio")
    monkeypatch.setenv("TRANSCRIBE_REGION", "ap-south-1")

    tc = boto3.client("transcribe", region_name="ap-south-1")
    s3 = boto3.client("s3", region_name="ap-south-1")

    payload = {
        "results": {
            "transcripts": [{"transcript": "अंगीठी कमरे में है"}],
            "items": [
                {"type": "pronunciation", "alternatives": [{"confidence": "0.90"}]},
                {"type": "pronunciation", "alternatives": [{"confidence": "0.80"}]},
            ],
        }
    }

    with Stubber(tc) as tc_stub, Stubber(s3) as s3_stub:
        tc_stub.add_response("start_transcription_job", {"TranscriptionJob": {"TranscriptionJobName": "khidki-1"}})
        tc_stub.add_response(
            "get_transcription_job",
            {"TranscriptionJob": {"TranscriptionJobName": "khidki-1", "TranscriptionJobStatus": "IN_PROGRESS"}},
        )
        tc_stub.add_response(
            "get_transcription_job",
            {
                "TranscriptionJob": {
                    "TranscriptionJobName": "khidki-1",
                    "TranscriptionJobStatus": "COMPLETED",
                    "Transcript": {"TranscriptFileUri": "s3://khidki-test-audio/out.json"},
                }
            },
        )
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        s3_stub.add_response(
            "get_object",
            {"Body": StreamingBody(io.BytesIO(raw), len(raw))},
            {"Bucket": "khidki-test-audio", "Key": "out.json"},
        )
        res = transcribe_audio("s3://khidki-test-audio/in.wav", transcribe_client=tc, s3_client=s3, poll_interval=0.0, timeout=5.0)
        assert res["text"] == "अंगीठी कमरे में है"
        assert res["asr_confidence"] == 0.85
        assert res["job_name"].startswith("khidki-")

    # Failed job
    with Stubber(tc) as tc_stub:
        tc_stub.add_response("start_transcription_job", {"TranscriptionJob": {"TranscriptionJobName": "khidki-2"}})
        tc_stub.add_response(
            "get_transcription_job",
            {"TranscriptionJob": {"TranscriptionJobName": "khidki-2", "TranscriptionJobStatus": "FAILED", "FailureReason": "Bad audio"}},
        )
        with pytest.raises(VoiceError):
            transcribe_audio("s3://khidki-test-audio/in.wav", transcribe_client=tc, s3_client=s3, poll_interval=0.0, timeout=5.0)

    # Timeout
    with Stubber(tc) as tc_stub:
        tc_stub.add_response("start_transcription_job", {"TranscriptionJob": {"TranscriptionJobName": "khidki-3"}})
        tc_stub.add_response(
            "get_transcription_job",
            {"TranscriptionJob": {"TranscriptionJobName": "khidki-3", "TranscriptionJobStatus": "IN_PROGRESS"}},
        )
        with pytest.raises(VoiceTimeout):
            transcribe_audio("s3://khidki-test-audio/in.wav", transcribe_client=tc, s3_client=s3, poll_interval=0.0, timeout=0.0)


def test_simulated_adapter_labelling(caplog):
    caplog.set_level(logging.INFO)
    adapter = SimulatedAdapter({"Q1": "अंगीठी जल रही है", "Q2": "कमरे के अंदर"})
    cid = adapter.place_call("DEMO-001", ["Q1", "Q2"])
    turns = adapter.get_turns(cid)
    assert len(turns) == 2
    assert all(t["simulated"] is True for t in turns)
    assert all("SIMULATED" in rec.message for rec in caplog.records)
