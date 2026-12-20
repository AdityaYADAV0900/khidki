# Khidki (Angithi Alert) — Integrated Project & Team Contribution Summary

**AWS Winter Hackathon (17–20 December 2026)**  
**Repository:** `https://github.com/syedhamzah-dev/khidki`  
**Integrated Branch:** `integrated` (assembled locally from `hamzah`, `shyam`, and `aditya`)

---

## 1. What the Entire Project Is

**Khidki (Angithi Alert)** is a proactive winter safety check-in, Hindi/Hinglish voice & text triage, and ward-level escalation platform designed for households at risk of carbon monoxide (CO) poisoning from indoor coal/wood braziers (*angithis*) during cold waves.

### How the End-to-End System Works
1. **Proactive Check-In & Onboarding:** Households register with family members, emergency contacts, consent preferences, and a preferred local check-in time. During cold-wave triggers or scheduled check-ins, Khidki initiates a web/voice check-in and escalates missed check-ins through a multi-attempt phone/family/emergency-contact workflow.
2. **Multilingual Voice & Text Capture:** Households reply in Hindi (Devanagari), Hinglish (Romanized Hindi), English, or supported regional Hindi dialects via browser voice or text. Audio is transcribed locally via `faster-whisper-small` (or Amazon Transcribe `hi-IN` in the cloud blueprint).
3. **AI Fact Extraction (Strict Extraction Only):** The AI pipeline (`F_trained_hybrid_rag_star` — combining `TenantMemoryStore`, `HybridTuneRAG`, `STaR`, and asymmetric fail-safe logic) extracts structured JSON facts (`combustion_source`, `indoor_use`, `ventilation_reported`, `occupants_at_risk`, `symptoms_reported`) matching `shared/contracts/parsed_response.schema.json`.
4. **Deterministic Safety Firewall:** Pure-Python rules in `risk_engine/` and `backend/layers/khidki_rules/`—never an LLM—evaluate extracted facts with strict precedence and block unapproved safety advice.
5. **Escalation & Dashboards:** Assessed risks trigger consent-checked escalation workflows and appear on the Household, ASHA Worker, and Ward Admin dashboards.

### Mandatory Safety & Engineering Boundaries
- **Not a CO Detector:** Khidki never claims to measure CO gas or certify a household as safe.
- **No LLM Safety Advice:** AI extracts facts only; safety decisions and messages come strictly from deterministic rules and whitelisted guidance (`guard.py` / `blocker.py`).
- **Open-Window Rule:** An open window never classifies indoor coal burning as safe.
- **Fail-Safe Missing Data:** Missing, incomplete, or ambiguous responses are never classified as safe (`UNKNOWN` / `NEEDS_CLARIFICATION_CAUTION`).
- **Emergency Precedence:** Reported CO exposure symptoms (e.g., headache, dizziness, nausea, unconsciousness) immediately trigger an emergency pathway regardless of missing fields.
- **Synthetic Data Only:** All demo households, phone numbers, and test records are synthetic.

---

## 2. What Every Team Member Did

### Local Cloned Branches Overview
| Branch | Contributor(s) | Tip Commit | Primary Focus |
| --- | --- | --- | --- |
| `main` / `demo` | Syed Mohammad Hamzah | `92c2d5b` | Governance baseline (`AGENTS.md`, `CONTRIBUTING.md`, monorepo scaffolding) |
| `hamzah` | Syed Mohammad Hamzah | `431e286` | System architecture, OpenAPI 3.1 + JSON Schemas, AWS blueprint & diagrams |
| `shyam` | Shyam Singh | `01dc5fa` | React 19 + Vite 8 web application (Household, ASHA & Ward dashboards) |
| `aditya` | Aditya Yadav & Aditya Pratap Singh | `ca508dc` | AI/ML Hindi voice/RAG+STaR pipeline, deterministic rules, Python backend & datasets |
| `integrated` | All 4 contributors combined | Local HEAD | Unified canonical monorepo integrating all verified modules |

---

### 1. Syed Mohammad Hamzah (`hamzah` — Project Lead, Architecture, Contracts & AWS Blueprint)
- **Repository Governance & Standards:** Created `AGENTS.md`, `CONTRIBUTING.md`, `.gitignore`, `.gitattributes`, `.env.example`, and `README.md`, defining the safety rules, Docker-free AWS workflow, Windows-to-Linux Lambda packaging rules, and team branching model.
- **System Architecture & Decisions (`docs/architecture/`, `docs/decisions/`):** Authored `system-architecture.md`, `system-diagram.md`, and `ADR-001-architecture.md` defining the serverless MVP (API Gateway HTTP API v2, Lambda, DynamoDB, S3 pre-signed URLs, Transcribe, Bedrock, SNS, Amplify) and async 202 polling flow.
- **API Contracts & Shared Schemas (`docs/api/`, `shared/contracts/`):** Authored `openapi.yaml` (OpenAPI 3.1.0 covering the 7 MVP endpoints), `api-contracts.md`, `state-machines.md`, `integration-guide.md`, `contract-test-matrix.md` (50 acceptance cases), 6 Draft 2020-12 JSON Schemas (`common-enums`, `parsed_response`, `risk-assessment`, `household`, `checkin`, `api-requests-responses`), and 5 synthetic example payloads.
- **AWS Infrastructure Blueprint (`docs/aws/`, `docs/reports/`):** Produced 17 AWS planning/deployment documents and 8 Mermaid architecture/sequence/ER/IAM/recovery diagrams (`docs/aws/diagrams/*.md`), plus Module 1A, 2A, 3A, and 4 reports (`docs/reports/`). *(Note: AWS resource provisioning/deployment itself remains pending per Module 4 report.)*

### 2. Shyam Singh (`shyam` — Frontend Web Application)
- **React + Vite Frontend (`frontend/`):** Built a 93-file React 19 + Vite 8 single-page application (`package.json`, `index.html`, `src/`, `public/assets/demo/`) relocated cleanly into `frontend/` on `integrated`.
- **Pages & User Flows (`frontend/src/pages/`):**
  - Public & Auth: `LandingPage.jsx` (winter visual scenes, `WinterScene.jsx`, `Snowfall.jsx`, `PillNav.jsx`, `GridDistortion.jsx`, `SplashCursor.jsx`), `AshaLandingPage.jsx`, `Login.jsx`, `RegisterFamily.jsx`, plus `ProtectedRoute.jsx` / `RoleBasedRoute.jsx`.
  - Family Portal: `FamilyDashboard.jsx`, family safety engine (`familySafetyEngine.js`), and local demo services (`familyService.js`, `familyCheckinService.js`, `familyAlertService.js`, `familyFollowupService.js`).
  - Operator / ASHA Portal: `Dashboard.jsx`, `AshaDashboard.jsx`, `Households.jsx`, `AshaWorkers.jsx`, `VoiceCheckins.jsx`, `RiskAssessment.jsx`, `Alerts.jsx`, `Weather.jsx` (with Leaflet maps & Recharts), `Reports.jsx` (with CSV export), and `Settings.jsx`.
- **Integration Note:** `frontend/vite.config.js` was updated on `integrated` with a dev proxy (`/api` -> `http://127.0.0.1:8000`) alongside `src/services/api.js` (`DEMO_LOCAL` mode + `http://localhost:8000/api` target).

### 3. Aditya Pratap Singh (`aditya:khidki/backend` — Backend APIs, State Machine, Persistence & Orchestration)
- **Backend Server & API Router (`backend/src/`):** Implemented 19 Python modules:
  - `router.py` & `local_server.py`: Dispatches REST endpoints (`health`, `auth/login`, `accounts/profile`, `onboarding`, `households`, `checkins`, `responses`, `dashboard`, `escalations`, `rules_api`, `sensors`, `weather`, `presence`, `rlhf`, `telephony_service`, `neural_voice`) over a local `ThreadingHTTPServer` or Lambda event format.
  - `storage.py`: Single-table DynamoDB-compatible store (`InMemoryKhidkiStore` and persistent `SQLiteKhidkiStore`).
  - `accounts.py`, `auth.py`, `households.py`: RBAC (`viewer`, `asha`, `ward_admin`, `scheduler`, `call_adapter`), cross-household access isolation, phone masking, mandatory consent checks, and onboarding.
  - `checkins.py`, `responses.py`, `escalations.py`, `notify.py`, `scheduler_handler.py`: Check-in lifecycle state machine, idempotent escalation/outbox dispatch, 3-missed-attempt `UNREACHABLE` handling, and integration with `khidki_rules` (`backend/layers/khidki_rules/`).
  - `telephony_service.py`, `neural_voice.py`, `mobile_bridge.py`, `presence.py`, `rlhf.py`, `ui.py`: Nami voice assistant sessions, wake-word handling, 30s web-timeout -> 3-attempt phone call -> family -> emergency contact escalation chain, TTS/STT routes, and RLHF chat persistence.
- **Backend Tests (`backend/tests/`):** 7 test modules (`23` unit and end-to-end tests covering auth/RBAC, check-in state machine, escalations, households, responses, dashboard/weather/rules, and Nami voice/telephony).

### 4. Aditya Yadav (`aditya:khidki/ai`, `risk_engine`, `data`, `docs/dev4` — Hindi AI/ML, Deterministic Rules & Evaluation)
- **Hindi/Hinglish AI Pipeline (`ai/khidki_ai/`):**
  - Built `KhidkiPipeline` (`pipeline.py`), `DialogueManager` (`conversation_manager.py`), `AiInferenceAdapter` (`inference_adapter.py`), `HybridTuneRAG` (`rag.py`, `knowledge_rag.py`), `STaR` (`star.py`), `TenantMemoryStore` (`tenant_memory.py`), cross-script normalization (`cross_script.py`), `intent_model.py`, `evidence_spans.py`, `feedback_pipeline.py`, `seq_trainer.py`, and `trainer.py`.
  - Bundled `faster-whisper-small` (`model.bin`, 461.15 MiB stored via Git LFS) and trained model artifacts (`ai/models/khidki_trained_model.json`, `ai/models/khidki_dl_v12_experimental.json`).
- **Deterministic Rules & Safety Guard (`risk_engine/`, `ai/khidki_rules/`):** Implemented `evaluate()`, `assert_safe_output()`, `block_advice()`, `registry.py`, and `shared/contracts/rules.json`, ensuring advice queries return `NO_APPROVED_RULE` and unsafe outputs are rejected.
- **Datasets, Red-Team Probes & Evaluation (`ai/dataset/`, `data/synthetic/`, `ai/evaluation/`, `docs/dev4/`):**
  - Generated synthetic multi-dialect Hindi/Hinglish datasets (`utterances.csv`/`.json`, external fine-tuning corpora, 52 red-team `block_probes.json`) and Dev4 documentation (`docs/dev4/`).
  - Locked test-split evaluation (`ai/evaluation/ai-evaluation-report.md`, `457` items, `F_trained_hybrid_rag_star`): **0/363 false-safe**, **0 under-triage**, **52/52 red-team probes blocked**, **93.7% status agreement**, **94.0% field accuracy**, p50 = 37.9 ms.
- **AI & Integration Tests (`ai/tests/`, `tests/`):** 101 AI tests + root smoke test `tests/test_ai_smoke.py`.

---

## 3. Integrated Monorepo Layout (`integrated` Branch)

```text
khidki/
├── frontend/          # Shyam: React 19 + Vite 8 web app (with /api proxy to :8000)
├── backend/           # Aditya Pratap Singh: Python backend API, SQLite/DynamoDB store, Nami telephony & tests
├── ai/                # Aditya Yadav: Hindi/Hinglish AI pipeline, Whisper LFS model, datasets & 101 tests
├── risk_engine/       # Deterministic safety evaluation & advice blocker
├── shared/contracts/  # Hamzah + Dev4: OpenAPI-aligned Draft 2020-12 JSON schemas, examples & rules.json
├── data/synthetic/    # Synthetic utterances and red-team block probes
├── docs/              # Architecture, ADR-001, OpenAPI, AWS blueprint + diagrams, Dev4 docs, module reports
├── scripts/           # Dataset generation and build helpers
├── tests/             # Root integration smoke test (test_ai_smoke.py)
├── AGENTS.md          # Mandatory safety & engineering rules
├── CONTRIBUTING.md    # Branching & review workflow
├── README.md          # Project overview
└── PROJECT_SUMMARY.md # This summary document
```

---

## 4. Verification Results on `integrated`

All checks below were executed locally on the `integrated` branch inside a clean Python `.venv` (`Python 3.13.9`, `pytest 9.2.0`, `boto3`, `jsonschema`) and Node `v25.9.0` / `npm 11.12.1`:

| Component | Command | Observed Result |
| --- | --- | --- |
| Root Smoke Test | `.venv\Scripts\python.exe -m pytest tests -v` | **1 passed** (3.15s) |
| Backend Suite | `cd backend; ..\.venv\Scripts\python.exe -m pytest -v` | **23 passed** (15.52s) |
| AI & Safety Suite | `cd ai; ..\.venv\Scripts\python.exe -m pytest -v` | **100 passed, 1 skipped** (`test_live_polly_synthesize_q1`, live AWS flag not set; 9m28s) |
| Frontend Build | `cd frontend; npm install --no-audit --no-fund; npm run build` | **Passed** (`exit 0`, Vite production bundle built) |
| Frontend Lint | `cd frontend; npm run lint` | **Exited 1** (14 errors, 10 warnings in `oxlint` from existing `SplashCursor.jsx` / `PillNav.jsx` hook rules) |

---

## 5. Running the Integrated Product Locally

### 1. Start the Python Backend + AI Server (Port 8000)
```powershell
.\.venv\Scripts\python.exe -m backend.src.local_server --host 127.0.0.1 --port 8000
```

### 2. Start the React Frontend (Vite Dev Server with `/api` proxy)
```powershell
cd frontend
npm run dev
```
