# Open Issues & Cross-Repository Backend Action Items (`OPEN_ISSUES_AND_BACKEND_ACTION_ITEMS.md`)

Because AI/ML finalization strictly avoided modifying `backend/`, `frontend/`, `shared/`, `khidki_rules/`, and AWS infra, the items below require coordinated action by the backend, infra, or clinical teams before production promotion.

---

## 1. Cross-Repository Technical Action Items (Blocked on Non-AI Scope)

| ID | Target File / Subsystem | Action Needed | Priority | Impact |
|---|---|---|---|---|
| **BE-1** | `backend/src/responses.py:41-55,104-137` (`warm_ai_pipeline` & `default_mock_parser`) | Migrate from direct `KhidkiPipeline` instantiation to singleton locked `AiInferenceAdapter` v2.0, passing `env["structured_extraction"]` to `evaluate_and_persist()` and storing `evidence_spans` / `confidence_provenance` / `model_error_status` in audit metadata. | **High** | Enables timeout fallback telemetry, corrupted-artifact safety fallback, verbatim evidence spans, and uncertainty tracking on local/FastAPI server paths. |
| **BE-2** | `ai/deploy/snippet.yaml:42` *(Infra/SAM promotion)* | Point `KhidkiAiLayer.ContentUri` from `../ai/dist/khidki_ai_layer.zip` to `../ai/dist/khidki_ai_layer_v2_1_rc.zip` when deploying the next Lambda layer stack. | **High** | Ensures deployed Lambda uses Phase 11/12 fixes + Adapter v2.0 entry point. |
| **RULE-1** | `ai/khidki_rules/engine.py` & `shared/contracts/` *(Requires cross-repo schema + clinical review)* | Support explicit `indoor_smoke_present` (or allow `RISK_REPORTED` when indoor smoke persists after extinguishment without fabricating a fuel category, i.e., `H038`). | **Medium** | Enables safe promotion of `khidki-dl-v12-experimental` without `H038` becoming `1/235` `hazard_to_unknown`. |
| **BE-3** | `backend/` Intent & Clarifier UX | Distinguish `interrogative_safety_question` vs `prompt_injection` vs `general_info` downstream of `unsupported_request` flag if UI needs targeted clarifying prompts for `IND_040`/`OOD09` questions. | **Medium** | Improves UX for genuine user questions (`Can smoke enter...?`) while keeping deterministic safety conservative. |

---

## 2. Pending Governance, Clinical & Data Collection Gates

1. **Clinical Sign-Off (`ai/knowledge/emergency_first_aid_registry.json`, `ai/registry/rules.json`):** `8/8` first-aid guidance entries remain `PENDING_CLINICAL_REVIEW` (`ADV-001`, `ADV-002`, `EMG-001` remain `PENDING`). Keep `EMERGENCY_TEXT_ENABLED=false` and preserve blocker behavior until physician sign-off.
2. **Native-Speaker Dialect Review (`ai/evidence/label_review.md`):** Regional dialect prompts/frames remain `PENDING_NATIVE_REVIEW`.
3. **Real Consented Household Audio & Transcripts:** `ai/dataset/audio/` has zero real rural field recordings; Phase 7 audio evaluation used synthetic TTS + DSP (`mean_wer=0.3363`). Conduct consented field validation before claiming real-world speech accuracy or clinical readiness.
