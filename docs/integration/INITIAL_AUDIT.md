# KHIDKI (Angithi Alert) — Phase 0 Initial Repository Audit

**Date:** 20 December 2026  
**Branch:** `integrated` (HEAD `f3cff40`, local only — **not** present on `origin`)  
**Backup Branch:** `backup/pre-master-integration` (`f3cff40`)  
**Uncommitted Working Tree Changes (preserved):**
- Modified: `backend/src/neural_voice.py`, `frontend/src/App.jsx`, `frontend/src/components/layout/Sidebar.jsx`, `frontend/src/pages/VoiceCheckins.jsx`, `frontend/src/services/api.js`
- Untracked: `frontend/src/pages/NamiLiveConsole.jsx`

---

## 1. Existing Architecture & Contributor Mapping

| Contributor | Branch | Implemented Assets | Current State |
| --- | --- | --- | --- |
| **Syed Mohammad Hamzah** | `hamzah` (`431e286`) | `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, `docs/architecture/`, `docs/decisions/ADR-001-architecture.md`, `docs/api/openapi.yaml`, `shared/contracts/*.schema.json`, `docs/aws/` (17 docs + 8 Mermaid diagrams), `docs/reports/` | Complete documentation & contracts; AWS provisioning/deployment pending |
| **Shyam Singh** | `shyam` (`01dc5fa`) | `frontend/` (React 19 + Vite 8 + React Router 7 + Leaflet + Recharts + GSAP; Admin, ASHA & Family portals) | Builds cleanly (`exit 0`); mostly `DEMO_LOCAL` mock data except `/nami-console` |
| **Aditya Pratap Singh** | `aditya:khidki/backend` | `backend/src/` (19 Python modules: `router.py`, `local_server.py`, `storage.py`, `auth.py`, `accounts.py`, `households.py`, `checkins.py`, `responses.py`, `escalations.py`, `notify.py`, `scheduler_handler.py`, `telephony_service.py`, `neural_voice.py`, `mobile_bridge.py`, `presence.py`, `rlhf.py`, `rules_api.py`, `sensors.py`, `weather.py`) + `backend/tests/` (23 passing) | Working locally over SQLite & InMemory; uses legacy `/api/v1/*` routes |
| **Aditya Yadav** | `aditya:khidki/ai`, `risk_engine/`, `data/`, `docs/dev4/` | `ai/khidki_ai/` (`KhidkiPipeline`, `DialogueManager`, `AiInferenceAdapter`, `HybridTuneRAG`, `TenantMemoryStore`, `STaR`, `cross_script.py`, `intent_model.py`, `bedrock_backend.py`, `lexicon_backend.py`), `ai/khidki_rules/` (`engine.py`, `guard.py`, `blocker.py`, `registry.py`), `faster-whisper-small` (`model.bin`, 461.15 MiB), `data/synthetic/`, `ai/tests/` (100 passed, 1 skipped) | Working locally; `test_live_polly_synthesize_q1` skipped without live AWS flag |

---

## 2. Working Modules (Verified Locally)
- **Root Integration Smoke Test:** `tests/test_ai_smoke.py` — **1 passed** (`3.15s`).
- **Backend Test Suite:** `backend/tests/` — **23 passed** (`15.52s`).
- **AI & Safety Test Suite:** `ai/tests/` — **100 passed, 1 skipped** (`9m28s`).
- **Frontend Production Build:** `frontend/` `npm run build` — **passed** (`exit 0`, `3.09s`).
- **Live Local Servers:** Backend at `http://127.0.0.1:8000` (SQLite) + Vite frontend at `http://127.0.0.1:5173` (`/api` proxied to `:8000`).
- **Live Nami Integration:** `/nami-console` connects to `/api/v1/health`, `/api/v1/households`, `/api/v1/nami/converse`, `/api/v1/nami/speak`, `/api/v1/nami/transcribe-audio`, and embeds the `:8000` console.

---

## 3. Incomplete Modules, Broken Integrations & Conflicting Contracts

### A. Duplicate / Competing Safety Engines (CRITICAL)
1. `frontend/src/utils/riskEngine.js` independently computes scores and classifies households as `"SAFE / No reported risk factors"` (`demoScore: 12`), violating `AGENTS.md` Rule 1 & Rule 3.
2. `frontend/src/utils/familySafetyEngine.js` independently classifies family check-ins in the browser (`SAFETY_LEVELS`).
3. `backend/layers/khidki_rules/` duplicates `ai/khidki_rules/` instead of delegating to the single canonical `risk_engine/` entrypoint.

### B. Canonical API Contract Mismatch (HIGH)
- **Canonical OpenAPI (`docs/api/openapi.yaml`):** 7 MVP endpoints:
  - `POST /api/v1/operator/login`
  - `POST /api/v1/operator/logout`
  - `POST /api/v1/triggers/cold-wave`
  - `POST /api/v1/checkins/{checkin_id}/upload-url`
  - `POST /api/v1/checkins/{checkin_id}/respond`
  - `GET /api/v1/checkins/{checkin_id}`
  - `GET /api/v1/dashboard/wards`
- **Current `backend/src/router.py`:** Implements `/api/v1/auth/login`, `/api/v1/households`, `/api/v1/checkins`, `/api/v1/dashboard/summary`, `/api/v1/nami/*`, `/api/v1/telephony/*`, etc. The 7 canonical OpenAPI endpoints are not yet exposed via compatibility adapters.

### C. Safety Classification Enum Mismatch (HIGH)
- **Legacy (`khidki_rules`):** `URGENT_FOLLOWUP`, `RISK_REPORTED`, `UNKNOWN`, `UNREACHABLE`, `NO_HAZARD_REPORTED`.
- **Canonical (`shared/contracts/common-enums.schema.json`):** `EMERGENCY_PATHWAY`, `HIGH_RISK`, `NEEDS_CLARIFICATION_CAUTION`, `LOW_REPORTED_RISK_UNVERIFIED`.
- Requires a single tested compatibility bridge that evaluates canonical evidence precedence **before** mapping any legacy label.

### D. Security & Auth Gaps (HIGH)
- `frontend/src/context/AuthContext.jsx` uses hardcoded demo accounts (`admin`/`Admin@123`, `asha`/`Asha@123`) and stores sessions in `localStorage`.
- `frontend/src/services/api.js` sends a static `X-Khidki-Role: ward_admin` header.
- Canonical contract requires server-side operator sessions, in-memory `Bearer` tokens, scoped household tokens, and `HouseholdCheckInView` field allowlisting.

### E. Frontend/Backend Gaps (MEDIUM)
- Shyam's dashboards (`/dashboard`, `/households`, `/alerts`, `/risk-assessment`, `/family-dashboard`, `/reports`) still read local mock arrays (`frontend/src/data/*`).
- Whisper transcription on short English clips previously forced Devanagari `HINDI_DOMAIN_PROMPT` (fixed in working tree: only applied when `language == "hi"`).

### F. Technical Debt & Repository Hygiene (MEDIUM)
- `ai/models/whisper/.../model.bin` (461.15 MiB) is stored as a raw Git blob on `integrated` (`f3cff40`) rather than a Git LFS pointer — must be tracked via LFS before pushing `integrated` to any GitHub remote.
- `frontend/` `npm run lint` (`oxlint`) exits `1` with 14 errors and 10 warnings in `SplashCursor.jsx` and `PillNav.jsx`.
- No AWS CLI (`aws`) or SAM CLI (`sam`) is installed locally; AWS deployment remains pending Hamzah's approval.

---

## 4. Prioritized Implementation Plan
1. **Phase 1 (Canonical Services):** Create `AIExtractionService` adapter (`backend/src/services/ai_extraction.py`) and `SafetyAssessmentService` (`backend/src/services/safety_assessment.py`) wrapping `ai/khidki_ai` and canonical `risk_engine` with strict schema validation and legacy-to-canonical mapping.
2. **Phase 2 (API Compatibility):** Add canonical `/api/v1` MVP route adapters (`operator/login`, `operator/logout`, `triggers/cold-wave`, `checkins/{id}/upload-url`, `checkins/{id}/respond`, `checkins/{id}`, `dashboard/wards`) with `HouseholdCheckInView` projection while preserving existing `/api/v1/nami/*` and `/api/v1/households` routes.
3. **Phase 3 (Frontend Integration):** Deprecate client-side safety classification authority in `riskEngine.js` / `familySafetyEngine.js`, add modular `frontend/src/api/` client, and ensure static Emergency Help Card is always accessible.
4. **Phase 4 (End-to-End & Safety Tests):** Add targeted tests covering Scenarios A–H (open window, emergency symptoms, missing data, extraction failure, duplicate idempotency, cross-household 403, notification failure persistence).
5. **Phase 5 (Verification & Docs):** Re-run pytest suites and `npm run build`, and document verified status in `docs/integration/`.
