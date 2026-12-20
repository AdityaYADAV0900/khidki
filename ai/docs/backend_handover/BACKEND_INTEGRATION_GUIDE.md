# Backend Integration Guide (`BACKEND_INTEGRATION_GUIDE.md`)

This guide explains how `backend/` consumes the AI subsystem safely while keeping deterministic triage, persistence, escalation, and auth exclusively in `backend/`.

---

## 1. Current Backend Integration vs. Recommended Migration

1. **What already works (`backend/src/responses.py:142-214`, `backend/src/models.py:103-143`):**
   - `evaluate_and_persist()` accepts `raw_parsed = env["structured_extraction"]`, strips `FORBIDDEN_PARSER_KEYS`, validates via `validate_parsed_response()`, evaluates `khidki_rules.evaluate()`, verifies `assert_safe_output()`, persists `HOUSEHOLD#.../ASSESS#...` and `WARD#.../TONIGHT#...`, writes audit logs, and triggers `maybe_escalate()`.
   - Tested end-to-end across `V11`, `V12`, empty inputs, prompt injections, long inputs, timeouts, corrupt artifacts, RAG failures, and memory failures in `ai/tests/test_backend_compatibility_and_security.py`.
2. **Remaining Legacy Gap to Update in `backend/src/responses.py`:**
   - Lines `41–55` (`warm_ai_pipeline()`) and `104–137` (`default_mock_parser()`) currently instantiate `KhidkiPipeline` directly into `_CACHED_AI_PIPE` instead of calling `AiInferenceAdapter`.
   - **Why migrate:** Calling `AiInferenceAdapter` adds per-request `timeout_ms` isolation, automatic `corrupted_model_fallback`, `malformed_response_fallback`, verbatim `evidence_spans`, and separated `confidence_provenance` telemetry.

---

## 2. Recommended Backend Adapter Wrapper Pattern

Replace `_CACHED_AI_PIPE` / `warm_ai_pipeline()` with a singleton protected by a threading lock (never instantiate both `KhidkiPipeline` and `AiInferenceAdapter`, which would double the `~64 MB` model memory footprint):

```python
import os
import threading
from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.tenant_memory import PersistentTenantMemory

_ADAPTER_LOCK = threading.Lock()
_CACHED_ADAPTER: AiInferenceAdapter | None = None

def warm_ai_adapter() -> AiInferenceAdapter:
    global _CACHED_ADAPTER
    with _ADAPTER_LOCK:
        if _CACHED_ADAPTER is None:
            _CACHED_ADAPTER = AiInferenceAdapter(
                tenant_store=PersistentTenantMemory(),
                timeout_ms=float(os.getenv("AI_TIMEOUT_MS", "2500")),
                backend=os.getenv("PARSER_BACKEND", "local"),
            )
        return _CACHED_ADAPTER
```

### Passing Result Into `evaluate_and_persist()`
```python
env = adapter.infer(
    tenant_id=household_id,
    transcript=transcript,
    request_id=request_id,
    asr_confidence=asr_confidence,
    include_conversation=include_conversation,
    weather_alert=latest_weather_alert,
)

# Pass ONLY structured_extraction (ParsedResponse v1.0) into evaluate_and_persist:
assessment, escalation = evaluate_and_persist(
    store,
    household=household,
    checkin_id=checkin_id,
    raw_parsed=env["structured_extraction"],
    transcript=transcript,
)

# Optional non-blocking metadata for audit & UI display:
# - env["evidence_spans"]
# - env["confidence_provenance"]
# - env["model_version"], env["processing_latency_ms"], env["model_error_status"]
```

---

## 3. Tenant Isolation & Storage Sync Rules

- Always pass `tenant_id=household_id` and `requester_id=household_id` when calling `adapter.configure_tenant(...)` or `adapter.get_tenant_profile(...)`. Never allow user A's JWT/session to pass `household_id` B.
- Call `adapter.tenant_store.start_new_session(household_id, session_id=checkin_id)` when beginning a new nightly check-in so previous check-in context never leaks into the new session.
- Never persist `evidence_spans` or `dashboard_modules` inside `ParsedResponse v1.0` passed to `validate_parsed_response()` (`models.py` checks strict key equality against the 10 core keys + `transcript`). Store them in sidecar assessment metadata or audit `detail`!
