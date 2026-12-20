# Phase 10 Backend Integration Requirements — Migrating `warm_ai_pipeline()` to `AiInferenceAdapter v2.0`

> **Scope Note:** `backend/` files were **not** modified in Phase 10 Steps 1–3. This specification documents the exact migration required in a coordinated backend change to eliminate the remaining `KhidkiPipeline` direct invocation path in `backend/src/responses.py`.

---

## 1. Current Invocation Path (Gap Found in Phase 9 Audit)

In `backend/src/responses.py`:
- `warm_ai_pipeline()` (lines `41–55`) directly imports `KhidkiPipeline` and instantiates `KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"])` into `_CACHED_AI_PIPE`.
- `default_mock_parser()` (lines `104–137`) calls `_sync_tenant_rag_memory(store, pipe, household_id, write_back=False)`, runs `pipe.run_checkin(household_id, transcript, record_history=True)`, writes back via `_sync_tenant_rag_memory(..., write_back=True)`, and returns `out["parsed"]` (`ParsedResponse v1.0`).
- **Bypassed capabilities:** Because it skips `AiInferenceAdapter v2.0`, backend callers lack `timeout_ms` enforcement (`timeout_fallback`), automated `corrupted_model_fallback`, `malformed_response_fallback`, structured `request_id` correlation, `evidence_spans`, `processing_latency_ms`, and `dashboard_modules` hints.

---

## 2. Proposed Adapter Invocation Path

Replace `warm_ai_pipeline()` / `_CACHED_AI_PIPE` with a singleton `warm_ai_adapter()` wrapping `AiInferenceAdapter`:

```text
default_mock_parser(transcript, household_id, store=..., household=...)
  └─> AiInferenceAdapter.infer(
          tenant_id=household_id,
          transcript=transcript,
          request_id=request_id,
          asr_confidence=asr_confidence,
          include_conversation=bool(...),
          weather_alert=latest_weather_alert,
      )
        ├─> Returns Contract v2.0 Envelope:
        │     structured_extraction -> evaluate_and_persist(..., raw_parsed=env["structured_extraction"])
        │     evidence_spans / telemetry / model_error_status -> stored on audit/response metadata
        └─> Safety Engine (`khidki_rules.evaluate`) in backend remains sole triage authority
```

### AI-Side Lambda Parity Already Applied (`ai/deploy/parser_handler.py` & Step 6 Package)
- `parser_handler.lambda_handler` now routes internally through `_get_adapter()` (`AiInferenceAdapter v2.0`) with `to_legacy_parsed_v1()` converting `envelope["structured_extraction"]` for strict `ParsedResponse v1.0` callers (`additionalProperties: false`) while allowing `contract_version: "2.0"` callers to consume the full envelope.
- `ai/dist/khidki_ai_layer_phase10_step6.zip` packages the Step 5 + Adapter v2.0 Lambda path (`18.53 MB`), while `backend/src/responses.py` (`warm_ai_pipeline()`) still operates as an independent legacy `KhidkiPipeline` path (`sys.path` import) until backend migration is executed.

---

## 3. Compatibility & Contract Mapping

| Adapter v2.0 Envelope Field | Backend Consumer / Target | Legacy Compatibility Rule |
|---|---|---|
| `structured_extraction` | `backend/src/models.validate_parsed_response()` + `evaluate_and_persist()` | Identical to `ParsedResponse v1.0` (`additionalProperties: false`; forbidden triage keys stripped). |
| `evidence_spans` | Risk Assessment / ASHA audit detail | Persist optionally alongside `assessment["evidence"]` without breaking `ParsedResponse` validation. |
| `model_version`, `request_id`, `processing_latency_ms` | `store.write_audit(...)` / analytics telemetry | Log in `ASSESS_RISK` audit entry for traceability across Lambda & FastAPI/local server. |
| `model_error_status` | Operations telemetry & error observability | Non-`"ok"` status (`timeout_fallback`, `corrupted_model_fallback`, `malformed_response_fallback`) still yields valid failed `ParsedResponse v1.0` -> `UNKNOWN`. |
| `conversational_response` | Nami Voice UI endpoints | Consumed when `include_conversation=True` without overriding `evaluate_and_persist` output. |
| `dashboard_modules` | Household / ASHA / Weather modules | Advisory projections only; backend retains persistence, authorization, and call scheduling. |

---

## 4. Tenant Propagation & Storage Sync

1. Backend `_sync_tenant_rag_memory()` currently accesses `pipe.tenants` directly.
2. When migrating to `AiInferenceAdapter`, sync household profile/preferences using:
   - `adapter.configure_tenant(tenant_id=hid, requester_id=hid, ...)` and
   - `adapter.get_tenant_profile(hid, requester_id=hid)` (or reading `adapter.safety_pipeline.tenants`), never passing another household's `requester_id`.
3. Cross-household write-back must key storage exclusively by `TENANT_RAG#<household_id>` and never copy previous tonight-safety facts into new check-in defaults.

---

## 5. Error & Timeout Behavior

- Backend timeout: configure `AiInferenceAdapter(timeout_ms=float(os.getenv("AI_TIMEOUT_MS", "2500")))`. On timeout, return `structured_extraction` (`extraction_status="failed"`, `confidence=0.0`) so `evaluate_and_persist()` assigns `UNKNOWN` (`TP-008`) instead of timing out the HTTP/webhook request.
- Corrupted artifact: `AiInferenceAdapter` degrades to `fallback-rules-only` (`model_error_status="corrupted_model_fallback"`) while still passing schema validation and `evaluate_and_persist()`.
- Malformed extractor output: rejected with `model_error_status="malformed_response_fallback"` -> `UNKNOWN` and audited via `store.write_audit(..., detail={"schema_failed": True, ...})`.

---

## 6. Required Backend Tests & Migration Risks

### Required Backend Test Additions (`backend/tests/`)
1. `test_warm_ai_adapter_used_by_default_mock_parser`: assert `default_mock_parser()` invokes `AiInferenceAdapter.infer(...)` and passes `validate_parsed_response` + `evaluate_and_persist`.
2. `test_backend_tenant_sync_through_adapter`: sequential requests for `HH-A` and `HH-B` verify strict `TENANT_RAG#<id>` isolation.
3. `test_backend_timeout_and_corrupt_model_persistence`: injected adapter timeout / corrupt JSON persists safe `UNKNOWN` assessment + records `model_error_status` in audit log.
4. `test_backend_legacy_v1_router_compatibility`: existing `/checkins/.../respond` and voice endpoints return unchanged public response schemas.

### Migration Risks to Monitor
- **Double cold-start:** Ensure `_CACHED_AI_ADAPTER` replaces `_CACHED_AI_PIPE` completely rather than instantiating both `KhidkiPipeline` and `AiInferenceAdapter` (`+64 MB` RAM if duplicated).
- **Thread-safety under ASGI/uvicorn workers:** Use a module lock during lazy adapter initialization and avoid mutating shared mutable defaults across async requests.
- **SQLite/DynamoDB schema growth:** Storing `evidence_spans` or `dashboard_modules` should use optional fields so existing ward query projections (`GSI1PK`/`GSI1SK`) remain unaffected.
