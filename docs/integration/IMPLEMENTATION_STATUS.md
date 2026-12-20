# KHIDKI — Controlled Integration Implementation Status

**Branch:** `integrated` (backup: `backup/pre-master-integration` at `f3cff40`)  
**Policy:** No commits, pushes, merges, history rewrites, or AWS deployments executed.

---

## Stage Summary

| Stage | Scope | Status |
| --- | --- | --- |
| **Stage 1** | Canonical `AIExtractionService` & `SafetyAssessmentService` | COMPLETE (Verified) |
| **Stage 2** | 7 Canonical OpenAPI MVP `/api/v1` compatibility adapters | COMPLETE (Verified) |
| **Stage 3** | Server-side revocable `Bearer` auth, scoped household tokens, `HouseholdCheckInView` allowlist | COMPLETE (Verified) |
| **Stage 4** | Frontend live Nami console + removed client-side `"SAFE"` certification authority | COMPLETE (Verified) |
| **Stage 5** | E2E safety, auth, idempotency & regression tests (Scenarios A–H) | COMPLETE (Verified) |
| **Stage 6** | Final verification & documentation | COMPLETE |

---

## Files Created
- `backend/src/services/__init__.py`
- `backend/src/services/ai_extraction.py` (`AIExtractionService`)
- `backend/src/services/safety_assessment.py` (`SafetyAssessmentService`, `classify_canonical`)
- `backend/src/canonical_api.py` (7 OpenAPI MVP endpoints + `Bearer` session auth + `HouseholdCheckInView`)
- `backend/tests/test_canonical_services.py` (8 unit & safety tests)
- `backend/tests/test_canonical_api.py` (8 E2E Scenarios A–H + auth/revocation tests)
- `frontend/src/pages/NamiLiveConsole.jsx` (integrated live voice/text UI + `:8000` console tab)
- `docs/integration/INITIAL_AUDIT.md`
- `docs/integration/IMPLEMENTATION_STATUS.md`

## Files Modified
- `backend/src/router.py` (registered the 7 canonical OpenAPI MVP `/api/v1` routes alongside existing routes)
- `backend/src/neural_voice.py` (apply `HINDI_DOMAIN_PROMPT` only when `language == "hi"`)
- `frontend/src/services/api.js` (live `/api/v1` client via Vite proxy)
- `frontend/src/App.jsx` (added `/nami-console` route)
- `frontend/src/components/layout/Sidebar.jsx` (added **Nami Live AI** nav link)
- `frontend/src/pages/VoiceCheckins.jsx` (linked **Open Nami Live AI**)
- `frontend/src/utils/riskEngine.js` (removed client-side `"SAFE / No reported risk factors"` certification)
- `frontend/src/utils/familySafetyEngine.js` (renamed `LOW` label to explicitly note unverified/backend-required)

## Files Removed
- None.

---

## Exact Observed Verification Results
| Check | Command | Result |
| --- | --- | --- |
| Root integration smoke test | `.\.venv\Scripts\python.exe -m pytest tests -v` | **1 passed** (`2.35s`, `exit 0`) |
| Backend full suite | `cd backend; ..\.venv\Scripts\python.exe -m pytest -v` | **39 passed** (`exit 0` — 23 existing + 8 Stage 1 + 8 Stage 5) |
| AI & safety suite *(unchanged since prior run)* | `cd ai; ..\.venv\Scripts\python.exe -m pytest -v` | **100 passed, 1 skipped** (`test_live_polly_synthesize_q1`, live AWS flag unset) |
| Frontend production build | `cd frontend; npm run build` | **Passed** (`exit 0`) |
| Frontend lint | `cd frontend; npm run lint` | **Exited 1** (14 pre-existing errors, 10 warnings in `SplashCursor.jsx` and `PillNav.jsx`) |

---

## Remaining Limitations & Notes
- **AWS Deployment:** Not executed (no `aws`/`sam` CLI installed locally; requires Hamzah's explicit approval per `AGENTS.md`).
- **Pre-existing Frontend Lint:** `oxlint` reports 14 errors and 10 warnings in Shyam's `SplashCursor.jsx` and `PillNav.jsx` animations; left untouched to avoid unnecessary visual changes.
- **Git LFS Hygiene:** `ai/models/whisper/.../model.bin` (461.15 MiB) is currently a raw Git blob on `integrated` (`f3cff40`); migrate to Git LFS before pushing `integrated` to any GitHub remote.
