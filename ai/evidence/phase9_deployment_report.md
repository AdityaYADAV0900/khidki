# Phase 9 — Deployment Package Verification Report

> **Scope & Honesty Note:** Verifies local Lambda ZIP packaging, contents, `< 50 MB` limit, SHA-256 parity, secret absence, and isolated pure-Python `.venv` runtime import (`Python 3.12.10`, zero `torch`/`numpy`). Live AWS SAM/Lambda deployment was **not** executed (AWS credentials/infrastructure deployment out of scope).

## Built Artifacts (`ai/deploy/build_layer.py`)

| Package | Size | Under 50 MB? | SHA-256 |
|---|---:|:---:|---|
| `ai/dist/khidki_rules_layer.zip` | 5520 bytes (5.39 KB) | Yes | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` |
| `ai/dist/khidki_ai_layer.zip` | 19425127 bytes (18.53 MB) | Yes | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` |

## Verification Checks
- Bundled `python/models/khidki_trained_model.json` SHA-256 `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` matches disk artifact.
- Bundled `python/khidki_ai/inference_adapter.py`, `python/knowledge/emergency_first_aid_registry.json`, `python/khidki_rules/`, and `shared/contracts/parsed_response.schema.json` present (`53` entries in `khidki_ai_layer.zip`).
- Zero `.env` or secret files packaged.
- Isolated extraction test into clean temp directory succeeded: `LAYER_IMPORT_OK khidki-dl-v11-contextual ok charcoal`.
- AWS Lambda handler parity fixed in `ai/deploy/parser_handler.py` (`use_trained_model=base.use_trained_model`).
