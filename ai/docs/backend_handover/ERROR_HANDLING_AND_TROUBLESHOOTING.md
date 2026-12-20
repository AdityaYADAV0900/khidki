# Error Handling & Troubleshooting (`ERROR_HANDLING_AND_TROUBLESHOOTING.md`)

---

## 1. Failure-Resilient Fallback Table (`model_error_status`)

`AiInferenceAdapter.infer(...)` and `parser_handler.lambda_handler(...)` are designed **never to raise unhandled exceptions**. Every failure produces a schema-valid `ParsedResponse v1.0` inside `structured_extraction` that passes `validate_parsed_response()` and routes safely through `evaluate_and_persist()`:

| `model_error_status` | Trigger Condition | `extraction_status` | Resulting Triage Behavior | Backend Action Required |
|---|---|---|---|---|
| `"ok"` | Normal inference completion | `"complete"` or `"partial"` | Deterministic rules evaluate extracted facts | Persist & monitor `calibrated_risk_confidence` |
| `"failed_input"` | Empty/whitespace/non-string transcript and empty `turns` | `"failed"` (`flags=["no_response"]`) | `TP-005` -> `UNREACHABLE` | Trigger retry / call escalation workflow if unreachable |
| `"corrupted_model_fallback"` | Model JSON missing, unreadable, truncated JSON, or missing required `heads` | `"complete"` or `"partial"` | Degrades to `E_hybrid_rag_star_fallback` (rules+RAG+STaR without NN weights); active indoor hazards still caught (`URGENT_FOLLOWUP`/`RISK_REPORTED`) | Page MLOps to check `ai/models/khidki_trained_model.json` SHA-256 (`8b6a1075...`) |
| `"timeout_fallback"` | Extractor exceeded `timeout_ms` (default `2500.0` ms) | `"failed"` | `TP-008` -> `UNKNOWN` | Increase `AI_TIMEOUT_MS` on cold workers or inspect CPU throttling |
| `"malformed_response_fallback"` | Extractor returned non-dict, invalid enums, forbidden keys (`status`, `advice`, etc.), or internal RAG/store exception | `"failed"` | `TP-008` -> `UNKNOWN` | Log `request_id` and audit `detail`; never cache malformed payload |

---

## 2. Common Integration Errors & Fixes

1. **`validate_parsed_response()` fails with unexpected key error:**
   - **Cause:** Caller passed the outer Contract `2.0` envelope (or added `evidence_spans` / `confidence_provenance`) directly into `evaluate_and_persist()`.
   - **Fix:** Pass `raw_parsed=env["structured_extraction"]`, NOT `env`. Store `evidence_spans` and `confidence_provenance` separately.
2. **`PermissionError: Cross-tenant access denied`:**
   - **Cause:** `configure_household`, `read_profile`, `prune_retention`, or `delete_household` received `requester_id != household_id`.
   - **Fix:** Ensure the authenticated caller's canonical `household_id` matches `requester_id` (audit log records all denials automatically).
3. **`ModuleNotFoundError: No module named 'khidki_ai'` or `'khidki_rules'`:**
   - **Fix:** Ensure BOTH `khidki_ai` (or extracted `python/` from `khidki_ai_layer_v2_1_rc.zip`) AND `khidki_rules` (`khidki_rules_layer.zip`) are on `PYTHONPATH` (`ai/` + repo root locally, or `/opt/python` on Lambda).
4. **Unexpected `VoiceError` on `synthesize_prompt("EMERGENCY_LINE")`:**
   - **Cause:** Expected safeguard (`EMERGENCY_TEXT_ENABLED=false` while `EMG-001` is `PENDING`).
   - **Fix:** Do **not** flip `EMERGENCY_TEXT_ENABLED=true` until medical review approves `EMG-001`.
5. **Slow first inference (~4.4s cold init):**
   - **Cause:** Loading the `61.28 MB` pure-Python model JSON (`v11`).
   - **Fix:** Initialize `AiInferenceAdapter` once per worker/process as a locked singleton (as done via `@lru_cache` in `parser_handler.py`), never per HTTP request! Warm inference runs in `36–49 ms` p50 (`37–83 ms` p95).
