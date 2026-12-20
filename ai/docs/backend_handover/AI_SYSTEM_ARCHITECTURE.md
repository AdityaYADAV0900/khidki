# AI System Architecture (`AI_SYSTEM_ARCHITECTURE.md`)

Khidki / Nami uses a strictly separated **dual-lane neuro-symbolic architecture** inside `ai/`. No neural prediction, conversational reply, RAG snippet, or feedback item can downgrade or override deterministic safety rules.

---

## 1. End-to-End Inference Flow

```text
Caller (Backend / Lambda Event / Transcript)
  └─> AiInferenceAdapter (v2.0, timeout_ms guard, schema coercion)
        ├─[Lane B: Safety-Critical Fact Extraction]───────────────────────────────
        │   1. Input Normalization (parser._normalise_input: NFC, Q/A formatting)
        │   2. Clause & ASR Normalization + Lexicon Extraction (lexicon_backend.extract_raw)
        │   3. Linguistic Support (HybridTuneRAG: split="tune" ONLY, sim>=0.58 / >=0.78)
        │   4. STaR Reasoning + ML Fallback (star.generate_rationale -> TrainedExtractorModel v11)
        │   5. Asymmetric Fail-Safe Postprocessing (postprocess.apply: R1-R9, strips FORBIDDEN_KEYS)
        │   6. Verbatim Span Locator (evidence_spans.extract_evidence_spans: substring check)
        │   7. Authoritative Triage Oracle (khidki_rules.evaluate + guard.assert_safe_output)
        │
        ├─[Lane A: Conversational Assistant (optional: include_conversation=True)]─
        │   • DialogueManager + NamiIntentModel (12 intents) + hi_Deva/hi_Latn/en detector
        │   • Emergency/Medical Queries -> SafetyKnowledgeRAG (APPROVED-only; blocks web search)
        │
        └─[Envelope Output]───────────────────────────────────────────────────────
            • structured_extraction (strict ParsedResponse v1.0)
            • confidence_provenance (neural vs rule strength vs risk confidence)
            • evidence_spans, model_error_status, processing_latency_ms
            • conversational_response (optional), dashboard_modules (advisory hints only)
```

---

## 2. Three Strictly Separated Stores (`knowledge_rag.py` & `tenant_memory.py`)

| Store | Class | Data Allowed | Strict Isolation Guarantee |
|---|---|---|---|
| **Linguistic Exemplar Store** | `HybridTuneRAG` | `split="tune"` examples only (`utterances.json`) | Raises `ValueError` if any non-`tune` item is indexed; assists extraction only |
| **Safety Knowledge Store** | `SafetyKnowledgeRAG` | `ai/knowledge/emergency_first_aid_registry.json` (`APPROVED` entries only) | Never serves `PENDING_CLINICAL_REVIEW` items (`8/8` currently pending); blocks web search on medical/safety queries |
| **Tenant Memory Store** | `PersistentTenantMemory` | Household dialect, consent flags, longitudinal status log (`audit_log` recorded) | Enforces `requester_id == household_id`; `start_new_session` prevents prior nights from filling tonight's safety fields |

---

## 3. Runtime Dependencies (Lambda / Backend Compatible)

- **Zero PyTorch / NumPy at Inference:** `TrainedExtractorModel` (`khidki_ai/trainer.py`) and `NamiIntentModel` (`khidki_ai/intent_model.py`) dequantize INT8/sparse JSON weights in pure Python stdlib.
- **Required Python packages:** `jsonschema>=4.20`, `boto3>=1.34` (only needed when invoking Bedrock/Polly/Transcribe AWS APIs; local mock/hybrid inference runs offline).
