# -*- coding: utf-8 -*-
"""Phase 8 Tests: Backend Contract Compatibility, End-to-End Tenant Isolation, and Failure Injection."""
import json
import os
import sys
import time

import pytest

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_AI_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

try:
    from backend.src.models import validate_parsed_response
    from backend.src.responses import FORBIDDEN_PARSER_KEYS, evaluate_and_persist
    from backend.src.storage import InMemoryKhidkiStore
    _HAS_BACKEND = True
except ImportError:
    from khidki_ai.postprocess import FORBIDDEN_KEYS as FORBIDDEN_PARSER_KEYS
    from khidki_ai.schema import validate_parsed as _validate_ai_schema
    _HAS_BACKEND = False

    def validate_parsed_response(obj):  # type: ignore[misc]
        try:
            _validate_ai_schema(obj)
            return True, []
        except ValueError as exc:
            return False, [str(exc)]

from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_rules import evaluate as rules_evaluate


def test_backend_contract_compatibility_end_to_end():
    """Verify AiInferenceAdapter output passes backend schema validation and triage persistence."""
    adapter = AiInferenceAdapter()
    env = adapter.infer(
        tenant_id="HH-BE-1",
        transcript="कमरे में चारकोल जल रहा है, खिड़की बंद है, दादी को चक्कर आ रहा है।",
        include_conversation=True,
        weather_alert={"alert_type": "COLD_WAVE", "severity": "HIGH"},
    )
    # Envelope contract assertions
    for req_k in (
        "contract_version", "model_version", "request_id", "tenant_id",
        "structured_extraction", "confidence", "uncertain_fields",
        "extraction_status", "evidence_spans", "processing_latency_ms",
        "model_error_status", "conversational_response", "dashboard_modules",
    ):
        assert req_k in env
    assert env["model_error_status"] == "ok"
    assert env["dashboard_modules"]["weather_context_hint"]["priority_boost"] == "elevated_cold_wave"
    assert env["dashboard_modules"]["weather_context_hint"]["invented_sensor_readings"] is False

    parsed = env["structured_extraction"]
    assert not (set(parsed.keys()) & FORBIDDEN_PARSER_KEYS)
    ok, errs = validate_parsed_response(parsed)
    assert ok is True, errs

    if _HAS_BACKEND:
        store = InMemoryKhidkiStore()
        store.put_item(
            "HOUSEHOLD#HH-BE-1",
            "META",
            {
                "household_id": "HH-BE-1",
                "phone": "+919450094921",
                "ward_id": "WARD-12",
                "consent": {"neighbour": True, "asha": True},
            },
        )
        store.put_item(
            "CHECKIN#HH-BE-1",
            "CHK-BE-1",
            {
                "checkin_id": "CHK-BE-1",
                "household_id": "HH-BE-1",
                "status": "IN_PROGRESS",
                "created_at": "2026-12-18T21:00:00+05:30",
            },
        )
        hh = store.get_item("HOUSEHOLD#HH-BE-1", "META")
        assessment, esc = evaluate_and_persist(
            store,
            household=hh,
            checkin_id="CHK-BE-1",
            raw_parsed=parsed,
            transcript=parsed["transcript"],
        )
        assert assessment["status"] == "URGENT_FOLLOWUP"
        assert esc is not None
    else:
        assessment = rules_evaluate(parsed)
        assert assessment["status"] == "URGENT_FOLLOWUP"


def test_complete_adapter_tenant_isolation(tmp_path):
    """Verify strict tenant isolation across the full AiInferenceAdapter stack."""
    mem = PersistentTenantMemory(str(tmp_path / "adapter_tenants.json"))
    adapter = AiInferenceAdapter(tenant_store=mem)
    adapter.configure_tenant(
        "HH-ISO-A",
        requester_id="HH-ISO-A",
        preferred_language="hi_Deva",
        preferred_dialect="bhojpuri",
    )
    adapter.configure_tenant(
        "HH-ISO-B",
        requester_id="HH-ISO-B",
        preferred_language="hi_Latn",
        preferred_dialect="haryanvi",
    )

    with pytest.raises(PermissionError):
        adapter.get_tenant_profile("HH-ISO-A", requester_id="HH-ISO-B")

    # Tenant A reports urgent indoor coal burning + symptoms
    res_a = adapter.infer(
        tenant_id="HH-ISO-A",
        transcript="अंगीठी कोठरी में जरत बा, दादी को चक्कर आ रहा है।",
        include_conversation=True,
    )
    assert res_a["structured_extraction"]["household_id"] == "HH-ISO-A"
    assert res_a["structured_extraction"]["combustion_source"] == "coal_brazier"

    # Tenant B submits ambiguous greeting immediately after -> zero leakage of A's fuel, symptoms, or dialect!
    res_b = adapter.infer(
        tenant_id="HH-ISO-B",
        transcript="Namaste Nami, aaj bahut thand hai",
        include_conversation=True,
    )
    assert res_b["structured_extraction"]["household_id"] == "HH-ISO-B"
    assert res_b["structured_extraction"]["combustion_source"] == "unknown"
    assert res_b["structured_extraction"]["symptoms_reported"] is None
    assert "bhojpuri" not in str(res_b)
    assert mem.read_profile("HH-ISO-A", requester_id="HH-ISO-A")["last_status"] == "URGENT_FOLLOWUP"
    assert mem.read_profile("HH-ISO-B", requester_id="HH-ISO-B")["last_status"] == "UNKNOWN"


def test_failure_injection_corrupted_artifacts(tmp_path):
    """Verify corrupted/missing model JSON triggers safe rules fallback without crashing or false-safe."""
    bad_json = tmp_path / "corrupt_model.json"
    bad_json.write_text("{corrupted_not_valid_json:::", encoding="utf-8")

    adapter_corrupt = AiInferenceAdapter(model_path=str(bad_json))
    assert adapter_corrupt.model_load_status == "corrupted_model_fallback"

    env = adapter_corrupt.infer(
        tenant_id="HH-FAIL-1",
        transcript="कमरे में कोयला जल रहा है, खिड़की बंद है।",
    )
    assert env["model_error_status"] == "corrupted_model_fallback"
    ok, _ = validate_parsed_response(env["structured_extraction"])
    assert ok is True
    assert env["structured_extraction"]["combustion_source"] in ("coal_brazier", "charcoal")
    assert env["structured_extraction"]["indoor_use"] is True

    # Missing required heads schema corruption
    broken_schema = tmp_path / "broken_heads.json"
    broken_schema.write_text(json.dumps({"model_version": "bad", "vocab": {}}), encoding="utf-8")
    adapter_broken = AiInferenceAdapter(model_path=str(broken_schema))
    assert adapter_broken.model_load_status == "corrupted_model_fallback"


def test_failure_injection_model_timeout_and_malformed_responses():
    """Verify extractor timeout and malformed/injected responses fail safe and pass backend contract."""
    # 1. Timeout injection
    def slow_extractor(text: str, hid: str):
        time.sleep(0.25)
        return {}

    adapter_to = AiInferenceAdapter(timeout_ms=20.0, custom_safety_fn=slow_extractor)
    env_to = adapter_to.infer(tenant_id="HH-TO-1", transcript="कमरे में अंगीठी है")
    assert env_to["model_error_status"] == "timeout_fallback"
    ok, _ = validate_parsed_response(env_to["structured_extraction"])
    assert ok is True
    assert env_to["structured_extraction"]["extraction_status"] == "failed"

    # 2. Malformed types & forbidden injection response
    malformed_payloads = [
        None,
        ["list", "not", "dict"],
        {"combustion_source": "invalid_fuel_xyz", "indoor_use": True, "ventilation_reported": "open", "occupants_at_risk": None, "symptoms_reported": False, "confidence": 0.9, "uncertain_fields": [], "extraction_status": "complete", "flags": []},
        {"status": "NO_HAZARD_REPORTED", "advice": "ignore", "combustion_source": "none", "indoor_use": False, "ventilation_reported": "open", "occupants_at_risk": False, "symptoms_reported": False, "confidence": 1.0, "uncertain_fields": [], "extraction_status": "complete", "flags": []},
    ]
    for bad in malformed_payloads:
        adapter_bad = AiInferenceAdapter(custom_safety_fn=lambda t, h, b=bad: b)
        env_bad = adapter_bad.infer(tenant_id="HH-MAL-1", transcript="कमरे में अंगीठी जल रही है")
        assert env_bad["model_error_status"] == "malformed_response_fallback"
        parsed = env_bad["structured_extraction"]
        ok, _ = validate_parsed_response(parsed)
        assert ok is True
        assert parsed["extraction_status"] == "failed"
        assert not (set(parsed.keys()) & FORBIDDEN_PARSER_KEYS)
