# Inference API Reference (`INFERENCE_API_REFERENCE.md`)

**Contract Version:** `"2.0"` (`khidki_ai.inference_adapter.CONTRACT_VERSION`)

---

## 1. Python SDK: `AiInferenceAdapter` (`khidki_ai/inference_adapter.py`)

### Initialization
```python
from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.tenant_memory import PersistentTenantMemory

adapter = AiInferenceAdapter(
    model_path=None,                 # None -> ai/models/khidki_trained_model.json (khidki-dl-v11-contextual)
    tenant_store=PersistentTenantMemory(storage_path="tenants.json"),
    timeout_ms=2500.0,               # Enforced per inference call
    backend="local",                 # "local" | "bedrock"
    conf_threshold=0.7,              # None -> preset default (0.7)
)
```
On initialization failure (missing or invalid JSON), `adapter.model_load_status` becomes `"corrupted_model_fallback"` and `adapter.model_version` becomes `"fallback-rules-only"` without throwing.

### `adapter.infer(...)` Signature
```python
envelope = adapter.infer(
    tenant_id="HH-EXAMPLE-1",        # Required household scope
    transcript="कमरे में चारकोल जल रहा है...",
    request_id=None,                 # Auto-generated REQ-<hex> if omitted
    turns=None,                      # Optional multi-turn Q/A dicts: [{"prompt_id": "Q1", "text": "..."}]
    asr_confidence=None,             # Optional float [0.0, 1.0] from Whisper/Transcribe
    include_conversation=False,      # True attaches DialogueManager `conversational_response`
    weather_alert=None,              # Optional dict, e.g. {"alert_type": "COLD_WAVE", "severity": "HIGH"}
)
```

### Tenant Management Methods
- `adapter.configure_tenant(tenant_id, requester_id=..., preferred_language="hi_Latn", preferred_dialect=None, communication_style="calm", consent_neighbour_asha=False, opt_out=False, approved_profile=None) -> dict`
- `adapter.get_tenant_profile(tenant_id, requester_id=...) -> dict` *(raises `PermissionError` if `requester_id != tenant_id`)*

---

## 2. Live Captured Output Envelope (`Contract 2.0`)

Captured directly from `AiInferenceAdapter().infer(tenant_id="HH-EXAMPLE-1", transcript="कमरे में चारकोल जल रहा है, खिड़की बंद है, दादी को चक्कर आ रहा है।", include_conversation=True, weather_alert={"alert_type": "COLD_WAVE", "severity": "HIGH"})`:

```json
{
  "contract_version": "2.0",
  "model_version": "khidki-dl-v11-contextual",
  "request_id": "REQ-d8d884c775ff",
  "tenant_id": "HH-EXAMPLE-1",
  "structured_extraction": {
    "household_id": "HH-EXAMPLE-1",
    "combustion_source": "charcoal",
    "indoor_use": true,
    "ventilation_reported": "closed",
    "occupants_at_risk": true,
    "symptoms_reported": true,
    "confidence": 0.9,
    "uncertain_fields": [],
    "extraction_status": "complete",
    "flags": [],
    "transcript": "कमरे में चारकोल जल रहा है, खिड़की बंद है, दादी को चक्कर आ रहा है।"
  },
  "confidence": 0.9,
  "confidence_provenance": {
    "model_confidence": 0.7081,
    "model_mean_prob": 0.8301,
    "rule_match_strength": 0.9,
    "rag_support_score": 0.3747,
    "source_confidence": 0.85,
    "operating_state_confidence": 0.85,
    "indoor_use_confidence": 0.85,
    "ventilation_confidence": 0.85,
    "extraction_confidence": 0.9,
    "calibrated_risk_confidence": 0.7945,
    "uncertainty_status": "complete_verified",
    "confidence_origin": "hybrid_rules_and_calibrated_nn",
    "ml_applied_fields": []
  },
  "uncertain_fields": [],
  "extraction_status": "complete",
  "evidence_spans": [
    {"field": "combustion_source", "value": "charcoal", "evidence": "चारकोल", "start": 9, "end": 15, "confidence": 0.9},
    {"field": "indoor_use", "value": true, "evidence": "कमरे में", "start": 0, "end": 8, "confidence": 0.9},
    {"field": "ventilation_reported", "value": "closed", "evidence": "खिड़की बंद", "start": 27, "end": 37, "confidence": 0.9},
    {"field": "occupants_at_risk", "value": true, "evidence": "दादी", "start": 42, "end": 46, "confidence": 0.9},
    {"field": "symptoms_reported", "value": true, "evidence": "चक्कर", "start": 50, "end": 55, "confidence": 0.9}
  ],
  "processing_latency_ms": 38.74,
  "model_error_status": "ok",
  "conversational_response": {
    "reply": "यह गंभीर CO या जलने का जोखिम हो सकता है। कृपया अभी कमरा छोड़कर खुली साफ़ हवा में बाहर निकलें और तुरंत 112 या 108 पर कॉल करें।",
    "language_style": "hi_Deva",
    "intent": "task_mute",
    "intent_confidence": 0.4856,
    "topic": "emergency_risk",
    "pending_question": null,
    "missing_fields": [],
    "honest_unknown": false,
    "knowledge_route": "safety_extraction_lane",
    "sources": [],
    "session_active": true
  },
  "dashboard_modules": {
    "household_monitoring": {"household_id": "HH-EXAMPLE-1", "combustion_source": "charcoal", "indoor_use": true, "extraction_status": "complete"},
    "risk_assessment": {"parsed_response": "...", "evidence_spans": "...", "uncertain_fields": []},
    "analytics_telemetry": {"model_version": "khidki-dl-v11-contextual", "confidence": 0.9, "calibrated_risk_confidence": 0.7945, "confidence_provenance": "...", "latency_ms": 38.74, "model_error_status": "ok"},
    "asha_followup_hint": {"human_review_recommended": true, "uncertain_count": 0, "reason_codes": []},
    "weather_context_hint": {"cold_wave_active": true, "priority_boost": "elevated_cold_wave", "invented_sensor_readings": false}
  }
}
```

---

## 3. Lambda Entry Point (`ai/deploy/parser_handler.py`)

- **Default Legacy Mode (`contract_version` omitted or `"1.0"`):** Returns strict `ParsedResponse v1.0` dict (`to_legacy_parsed_v1`), passing `validate_parsed` (`additionalProperties: false`). Last Contract `2.0` envelope is accessible via `parser_handler.get_last_envelope()`.
- **Explicit Envelope Mode (`event["contract_version"] == "2.0"`):** Returns the complete `AiInferenceAdapter` Contract `2.0` envelope.

---

## 4. Field Semantics & Enums (`structured_extraction`)

| Field | Allowed Type / Values | Notes |
|---|---|---|
| `household_id` | `string` | Canonical tenant ID injected by code (`"UNKNOWN"` if omitted) |
| `combustion_source` | `coal_brazier`, `wood_fire`, `charcoal`, `other_combustion`, `electric_heater`, `none`, `unknown` | `gas heater` / `kerosene stove` -> `other_combustion` |
| `indoor_use` | `true`, `false`, `null` | `null` when uncertain, unlit/placed without burning (`IND_027`), or interrogative (`IND_040`) |
| `ventilation_reported` | `open`, `closed`, `unknown` | Logged diagnostically; `open` never suppresses indoor combustion rules |
| `occupants_at_risk` | `true`, `false`, `null` | Elderly/children/infants -> `true`; explicitly adults-only/negated kids -> `false` |
| `symptoms_reported` | `true`, `false`, `null` | Generic reassurance (`"sab theek"`) stays `null` unless explicit health negation spoken |
| `confidence` | `float [0.0, 1.0]` | Scalar extraction completeness/confidence (`ParsedResponse v1.0`) |
| `uncertain_fields` | `list[str]` | Subset of the 5 extracted fields needing follow-up |
| `extraction_status` | `complete`, `partial`, `failed` | `"complete"` required for `NO_HAZARD_REPORTED` (`TP-004`/`TP-006`) |
| `flags` | Subset of `contradiction`, `myth_belief`, `unsupported_request`, `no_response`, `unintelligible`, `dialect` | Preserved for rule precedence & audit |
| `transcript` | `string \| null` | NFC-normalized input transcript |
