# Phase 9 — Release Integrity Checklist

- **Release Audit Timestamp:** 2026-12-18
- **Target Model Version:** `khidki-dl-v11-contextual`
- **Model Artifact SHA-256:** `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6`

| Check | Outcome | Evidence |
|---|---|---|
| Model SHA-256 matches `MODEL_CARD.md`, `training_config_v11.json`, & bundled Lambda ZIP | **PASS** | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` |
| Model internal `model_version` matches release card | **PASS** | `khidki-dl-v11-contextual` (`DL_MultiTask_SeqAttn_SwiGLU_32_40_Q8`) |
| Dataset references & provenance gaps documented in `DATASET_CARD.md` | **PASS** | Matches `manifests/raw_sources.json` & `processed_manifest.json` |
| `eval --full-eval` & `eval --multi-suite` reproduced on `khidki-dl-v11-contextual` | **PASS** | `evaluation/ai-evaluation-report.md`, `evaluation/multi_suite_report.md` |
| 6 competition demo scenarios + assertions passed | **PASS** | `evidence/phase9_demo_results.json`, `evidence/phase9_demo_report.md` |
| Lambda layer packages rebuilt (`< 50 MB`) & runtime import verified | **PASS** | `khidki_ai_layer.zip` (`18.53 MB`), `khidki_rules_layer.zip` (`5.39 KB`) |
| Zero secrets/credentials or `.env` packaged | **PASS** | Verified inside `phase9_deployment_report.md` |
| Zero real household recordings or PII included | **PASS** | `dataset/audio/` placeholder; all tests use synthetic IDs |
| Clinical knowledge registry remains `PENDING_CLINICAL_REVIEW` (`0` fabricated approvals) | **PASS** | `8 of 8` items in `knowledge/emergency_first_aid_registry.json` |
| Dialect native-speaker audit remains `PENDING_NATIVE_REVIEW` (honestly reported) | **PASS** | `evidence/label_review.md` |
| Synthetic TTS+DSP voice benchmark labeled honestly (not real rural audio) | **PASS** | `evidence/voice_robustness_report.md` (`20` TTS+DSP clips) |
| Conversational model / RAG / feedback cannot override `khidki_rules` | **PASS** | Enforced in `pipeline.py`, `conversation_manager.py`, `inference_adapter.py` |
| Tenant isolation & non-backfill verified across `PersistentTenantMemory` & `AiInferenceAdapter` | **PASS** | `test_tenant_personalization.py`, `test_inference_adapter.py` |
| Feedback queued as `PENDING_REVIEW` (no live online weight mutation) | **PASS** | `feedback_pipeline.py` |
| Zero edits to unrelated `frontend/`, `backend/`, or AWS infrastructure | **PASS** | `git status --short` shows `ai/` changes only |
| No direct commits to `main` or `demo` | **PASS** | `demo` unchanged at `a0bed4d`, `main` unchanged at `92c2d5b` |
