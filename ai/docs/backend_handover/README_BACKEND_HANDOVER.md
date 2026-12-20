# Project Khidki / Nami — Backend Developer Handover Guide (`v2.1.0-rc1`)

Welcome to the AI/ML integration handover for **Project Khidki / Nami** (household carbon monoxide risk prevention assistant).

---

## 1. Quick Orientation

- **Primary Integration Interface:** `khidki_ai.inference_adapter.AiInferenceAdapter` (Contract `2.0`)
- **AWS Lambda Entry Point:** `ai/deploy/parser_handler.py::lambda_handler` (wraps `AiInferenceAdapter` with `@lru_cache(maxsize=1)` and converts `v1.0` legacy callers via `to_legacy_parsed_v1`)
- **Authoritative Triage Engine:** `khidki_rules.evaluate` + `khidki_rules.guard.assert_safe_output` (`RULE_SET_VERSION = "1.0.0"`)
- **Backend Compatibility Path Today:** `backend/src/responses.py::evaluate_and_persist` & `backend/src/models.py::validate_parsed_response` accept `env["structured_extraction"]` directly (`ParsedResponse v1.0`). See [`BACKEND_INTEGRATION_GUIDE.md`](BACKEND_INTEGRATION_GUIDE.md) to migrate `backend/src/responses.py::warm_ai_pipeline()` from legacy `KhidkiPipeline` to `AiInferenceAdapter`.
- **Release Package Status:** **`v2.1.0-rc1`** (`ai/dist/khidki_ai_layer_v2_1_rc.zip`, `18.56 MB`, SHA-256 `2a6811b60540fb5f15444e427047a4307e6c7cceb629b25adec6bf283b8c84c9`). **Not** live AWS-deployed and **not** clinically certified (`8/8` clinical registry entries remain `PENDING_CLINICAL_REVIEW`).

---

## 2. Handover Document Index (`ai/docs/backend_handover/`)

| Document | Audience / Purpose |
|---|---|
| [`AI_SYSTEM_ARCHITECTURE.md`](AI_SYSTEM_ARCHITECTURE.md) | Dual-lane separation (`Lane A` conversation vs `Lane B` safety), three-store RAG isolation, deterministic rule authority |
| [`INSTALLATION_AND_SETUP.md`](INSTALLATION_AND_SETUP.md) | Pure-Python `3.12` runtime setup, environment variables, zero-torch/numpy Lambda layer structure |
| [`INFERENCE_API_REFERENCE.md`](INFERENCE_API_REFERENCE.md) | Full `AiInferenceAdapter`, `parser_handler.lambda_handler`, request/response schemas, `confidence_provenance`, verified live JSON sample |
| [`BACKEND_INTEGRATION_GUIDE.md`](BACKEND_INTEGRATION_GUIDE.md) | Wiring `AiInferenceAdapter` into `backend/src/responses.py`, tenant memory sync, concurrency/locking, audit persistence |
| [`SAFETY_AND_RULE_ENGINE_CONTRACT.md`](SAFETY_AND_RULE_ENGINE_CONTRACT.md) | `TP-001`..`TP-008` precedence, forbidden keys (`status`, `advice`, etc.), advice blocker, `assert_safe_output` invariants |
| [`MODEL_AND_DATASET_REFERENCE.md`](MODEL_AND_DATASET_REFERENCE.md) | `khidki-dl-v11-contextual` (default), `khidki-dl-v12-experimental` (opt-in candidate), `khidki-nami-intent-dl-v1`, benchmark & leakage disclosure |
| [`ERROR_HANDLING_AND_TROUBLESHOOTING.md`](ERROR_HANDLING_AND_TROUBLESHOOTING.md) | Failure-injection modes (`timeout_fallback`, `corrupted_model_fallback`, `malformed_response_fallback`, `failed_input`), debugging guide |
| [`TESTING_AND_ACCEPTANCE_GUIDE.md`](TESTING_AND_ACCEPTANCE_GUIDE.md) | Exact `pytest` commands for AI, isolated package, backend integration, and acceptance gates |
| [`RELEASE_AND_VERSIONING.md`](RELEASE_AND_VERSIONING.md) | Frozen historical ZIPs vs `v2.1.0-rc1`, SHA-256 manifests, Lambda layer build instructions |
| [`OPEN_ISSUES_AND_BACKEND_ACTION_ITEMS.md`](OPEN_ISSUES_AND_BACKEND_ACTION_ITEMS.md) | Cross-repo blocked items requiring backend/infra/clinical team action (`warm_ai_pipeline`, `snippet.yaml`, `H038` rules revision, clinical sign-off) |
| [`BACKEND_HANDOVER_CHECKLIST.md`](BACKEND_HANDOVER_CHECKLIST.md) | Step-by-step sign-off verification checklist for backend engineers |

Also inspect [`../AI_INTEGRATION_CONTRACT.md`](../AI_INTEGRATION_CONTRACT.md) for the canonical Contract `v2.0` boundary definition.
