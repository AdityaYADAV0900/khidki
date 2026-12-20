# Backend Handover Verification Checklist (`BACKEND_HANDOVER_CHECKLIST.md`)

Use this checklist when integrating `v2.1.0-rc1` into `backend/` and infra stacks.

---

## 1. Artifact & Security Verification
- [ ] Verify SHA-256 of `khidki_ai_layer_v2_1_rc.zip` (`2a6811b60540fb5f15444e427047a4307e6c7cceb629b25adec6bf283b8c84c9`) and `khidki_rules_layer.zip` (`3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a`).
- [ ] Confirm `khidki_trained_model.json` SHA-256 (`8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`).
- [ ] Confirm `.env` / secrets are injected at runtime only (`EMERGENCY_TEXT_ENABLED=false` until clinical review).

## 2. Backend Code Integration (`backend/src/responses.py`)
- [ ] Replace `KhidkiPipeline` singleton in `warm_ai_pipeline()` with thread-safe singleton `AiInferenceAdapter(timeout_ms=2500.0)` (`BACKEND_INTEGRATION_GUIDE.md`).
- [ ] Pass **strictly** `env["structured_extraction"]` to `validate_parsed_response()` and `evaluate_and_persist()`.
- [ ] Persist `env["model_version"]`, `env["model_error_status"]`, `env["processing_latency_ms"]`, `env["evidence_spans"]`, and `env["confidence_provenance"]` cleanly in sidecar/audit fields without mutating `ParsedResponse v1.0`.
- [ ] Enforce `requester_id == household_id` on every `configure_tenant` / `get_tenant_profile` call and reset per-night session via `start_new_session`.

## 3. Automated Validation Prior to Merge
- [ ] Run `pytest -q` in `ai/` -> confirm `0` failures (`test_live_polly_synthesize_q1` skipped only when offline).
- [ ] Run `pytest tests/test_ai_smoke.py backend/tests -q` in `khidki/` -> confirm `100%` pass.
- [ ] Verify new backend tests covering `warm_ai_adapter()`, cross-tenant sync, timeout persistence (`UNKNOWN`), and corrupt model persistence (`URGENT_FOLLOWUP`).

## 4. Safety Sign-Off Before Production Deployment
- [ ] Confirm `khidki_rules.evaluate` remains sole authority for triage status (zero UI/LLM overrides).
- [ ] Update AWS SAM template `ai/deploy/snippet.yaml` layer pointer to `khidki_ai_layer_v2_1_rc.zip` when infra team deploys.
- [ ] Obtain clinician & native-speaker approvals before flipping `EMERGENCY_TEXT_ENABLED` or claiming clinical validation.
