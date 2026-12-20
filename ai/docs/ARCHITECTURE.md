# System Architecture — Project Khidki / Nami AI (`ai/`)

Khidki enforces strict separation between **Lane A (Conversational Intelligence)** and **Lane B (Safety-Critical Decision Pipeline)**. No generative LLM output, conversational prompt, user feedback, RAG exemplar, or STaR rationale can ever downgrade or bypass deterministic safety rules.

```mermaid
flowchart TD
    IN["User Input: Hindi / Hinglish / English / Dialect\n(+ optional ASR confidence & household_id)"]
    IN --> ADAPTER["AiInferenceAdapter v2.0\n(Timeout Guard, Schema Coercion, Error Status)"]

    subgraph LANE_B["Lane B — Safety-Critical Decision Pipeline"]
        NORM["Input Normalization + Phonetic Folding\n(NFC Unicode, chandrabindu/nukta, Q/A isolation)"]
        EXT["Multi-Stage Fact Extractor\n- khidki-dl-v11-contextual (SeqAttn+SwiGLU Q8)\n- Lexicon Hinglish/Dialect Cues\n- HybridTuneRAG (split='tune' voting ONLY)"]
        STAR["STaR Refinement & Asymmetric Postprocess (R1-R9)\nNever nulls DANGER facts; degrades low-conf SAFE to UNKNOWN"]
        SPAN["Verified Evidence Span Extractor\n(Substring check: span in transcript)"]
        RULES["Deterministic Khidki Rules Engine\n(khidki_rules.evaluate + assert_safe_output Guard)"]
        NORM --> EXT --> STAR --> SPAN --> RULES
    end

    subgraph LANE_A["Lane A — Conversational Intelligence"]
        LANG["Language Register Detector (hi_Deva / hi_Latn / en)"]
        INT["NamiIntentModel (khidki-nami-intent-dl-v1, 12 intents)"]
        DM["DialogueManager & State\n(topic, missing_fields, pending_question, clarification count)"]
        LANG --> INT --> DM
    end

    subgraph STORES["Strictly Separated Knowledge & Memory Stores"]
        S1["Linguistic RAG: HybridTuneRAG (tune-only)"]
        S2["Safety Knowledge RAG: emergency_first_aid_registry.json\n(APPROVED-only serving; 8 items PENDING_CLINICAL_REVIEW)"]
        S3["Personal Memory: PersistentTenantMemory\n(Household-isolated + audit_log + session reset)"]
        FB["Offline Feedback Queue: PENDING_REVIEW -> reviewer -> tune"]
    end

    ADAPTER --> LANE_B
    ADAPTER --> LANE_A
    S1 -.-> EXT
    S2 -.-> DM
    S3 -.-> DM
    ADAPTER --> ENV["Standard Envelope -> Backend evaluate_and_persist()"]
    ENV --> BE["Backend (SQLite/DynamoDB, Twilio Escalation, Dashboard API)"]
```

## Component Responsibilities

1. **Input Normalization & Fact Extraction:** `parser._normalise_input` normalizes NFC Unicode and formats multi-turn Q/A transcripts. `lexicon_backend.extract_raw` (chandrabindu/nukta-tolerant) combines with `khidki-dl-v11-contextual` and `HybridTuneRAG` (`split='tune'` exemplars only) inside `KhidkiPipeline` (`ai/khidki_ai/pipeline.py`).
2. **STaR & Asymmetric Fail-Safe (`star.py`, `postprocess.py`):** Applies third-party speaker contrast filtering, temporal/cooking-only isolation, and R1–R9 invariants (low confidence or `asr_confidence < 0.70` nulls SAFE fields to `UNKNOWN`/`partial` while protecting DANGER signals).
3. **Deterministic Authority (`khidki_rules.engine`):** Maps validated `ParsedResponse v1.0` strictly to `URGENT_FOLLOWUP`, `RISK_REPORTED`, `UNKNOWN`, `UNREACHABLE`, or `NO_HAZARD_REPORTED` and runs `assert_safe_output`. Open windows never downgrade indoor coal/charcoal/wood combustion.
4. **Evidence Spans (`evidence_spans.py`):** Locates exact substrings inside raw `transcript` (`evidence in transcript`) for extracted fields (`combustion_source`, `indoor_use`, `ventilation_reported`, `occupants_at_risk`, `symptoms_reported`).
5. **Separated RAG & Registry (`knowledge_rag.py`, `knowledge/emergency_first_aid_registry.json`):** Safety-critical and medical queries never reach web search. Pending registry entries fall back safely to `block_advice` (`NO_APPROVED_RULE`) plus immediate open-air evacuation & `112`/`108` direction.
6. **Multi-Tenant Memory & Audit (`tenant_memory.py`):** Enforces `requester_id == household_id` (flushing denied attempts to persistent `audit_log`), isolates long-term preferences from ephemeral `current_session` safety fields, and supports retention pruning and deletion.
7. **Offline Feedback Staging (`feedback_pipeline.py`):** Logs ratings as `PENDING_REVIEW`; promotion to `split='tune'` requires explicit reviewer ID and deterministic oracle check (`khidki_rules.evaluate`).
8. **Fault-Tolerant Inference Adapter (`inference_adapter.py`) & Voice (`voice.py`, `voice_metrics.py`):** Wraps inference with missing/corrupt model fallback (`E_hybrid_rag_star_fallback`), `timeout_ms` enforcement (`timeout_fallback`), and malformed-payload rejection (`malformed_response_fallback`), outputting clean JSON compatible with `backend/src/responses.py::evaluate_and_persist`.
