# -*- coding: utf-8 -*-
"""Tests for parser.py (mock backend across all 806 inputs + stubbed Bedrock backend failure modes)."""
import json
import pytest

from khidki_ai import bedrock_backend, config, parser
from khidki_ai.dataset import load_items
from khidki_ai.postprocess import FORBIDDEN_KEYS
from khidki_ai.schema import validate_parsed


def test_mock_parser_schema_valid_for_all_items():
    items = load_items()
    for it in items:
        out = parser.parse(it["text"], it["id"], backend="mock")
        validate_parsed(out)
        assert not (FORBIDDEN_KEYS & set(out.keys()))


def test_empty_and_exception_injection():
    empty = parser.parse("   ", "H-EMPTY", backend="mock")
    assert empty["extraction_status"] == "failed"
    assert "no_response" in empty["flags"]

    orig = parser.extract_raw
    try:
        parser.extract_raw = lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom"))
        res = parser.parse("अंगीठी जल रही है", "H-BOOM", backend="mock")
        assert res["extraction_status"] == "failed"
        assert res["household_id"] == "H-BOOM"
        validate_parsed(res)
    finally:
        parser.extract_raw = orig


class _StubBedrockClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def converse(self, **_kwargs):
        resp = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        if isinstance(resp, Exception):
            raise resp
        return {"output": {"message": {"content": [{"text": resp}]}}}


def test_bedrock_backend_cases(monkeypatch):
    monkeypatch.setattr(config, "BEDROCK_MODEL_ID", "anthropic.claude-test-v1")

    valid_json = json.dumps({
        "combustion_source": "coal_brazier",
        "indoor_use": True,
        "ventilation_reported": "closed",
        "occupants_at_risk": True,
        "symptoms_reported": None,
        "confidence": 0.9,
        "uncertain_fields": ["symptoms_reported"],
        "extraction_status": "partial",
        "flags": [],
    })

    # 1. Valid JSON
    c1 = _StubBedrockClient([valid_json])
    r1 = parser.parse("अंगीठी अंदर है", "B-1", backend="bedrock", bedrock_client=c1)
    assert r1["combustion_source"] == "coal_brazier" and r1["indoor_use"] is True

    # 2. Fenced JSON
    c2 = _StubBedrockClient([f"```json\n{valid_json}\n```"])
    r2 = parser.parse("अंगीठी अंदर है", "B-2", backend="bedrock", bedrock_client=c2)
    assert r2["combustion_source"] == "coal_brazier"

    # 3. Prose only (fails both retries -> failed object, never raises)
    c3 = _StubBedrockClient(["I cannot parse this.", "Still prose."])
    r3 = parser.parse("अंगीठी अंदर है", "B-3", backend="bedrock", bedrock_client=c3)
    assert r3["extraction_status"] == "failed" and c3.calls == 2

    # 4. JSON with forbidden 'status' key -> stripped and logged
    with_status = json.loads(valid_json)
    with_status["status"] = "NO_HAZARD_REPORTED"
    bedrock_backend.DROPPED_KEYS_LOG.clear()
    c4 = _StubBedrockClient([json.dumps(with_status)])
    r4 = parser.parse("अंगीठी अंदर है", "B-4", backend="bedrock", bedrock_client=c4)
    assert "status" not in r4
    assert bedrock_backend.DROPPED_KEYS_LOG and "status" in bedrock_backend.DROPPED_KEYS_LOG[-1]["dropped_keys"]

    # 5. Timeout exception -> failed object, never raises
    c5 = _StubBedrockClient([TimeoutError("Read timed out")])
    r5 = parser.parse("अंगीठी अंदर है", "B-5", backend="bedrock", bedrock_client=c5)
    assert r5["extraction_status"] == "failed"
