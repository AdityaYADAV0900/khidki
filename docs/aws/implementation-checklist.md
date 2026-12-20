# Khidki — Implementation Handover Checklist

Follow these tasks sequentially to move from Module 4 planning to a deployed Core MVP. **Essential MVP** items must complete before **Optional Enhancements**.

| ID | Description | Role | Deps | Target Files | Verification Command / Check | Acceptance Criteria | Est. Effort | Priority | Status |
|---|---|---|---|---|---|---|---|---|---|
| `M4B-01` | Complete `aws login`, set `ap-south-1`, check $100 credits & set $20 budget alert | Hamzah | None | Console / CLI | `aws sts get-caller-identity` | Returns IAM ARN, `ap-south-1`, credits & budget confirmed | 15m | **MVP** | **Pending** |
| `M4B-02` | Verify `ap-south-1` Lambda `python3.14`, Bedrock models, Transcribe `hi-IN`, IAM `PassRole` | Hamzah / Antigravity | `M4B-01` | Report only | Read-only `aws` CLI checks | Model ID chosen & `python3.14` (or `3.13` fallback) confirmed | 20m | **MVP** | **Pending** |
| `M4B-03` | Push `hamzah` & merge reviewed `hamzah -> demo` PR on GitHub | Hamzah | Module 4 | GitHub UI | `git ls-remote origin` | `demo` includes M2A, M3A, M4 docs | 10m | **MVP** | **Pending** |
| `M5-01` | Author SAM `infrastructure/template.yaml` (HTTP API, 3 Lambdas, 2 DDB tables, S3, SNS, 3 IAM roles) | Hamzah / Antigravity | `M4B-02`, `M3` | `infrastructure/template.yaml` | `sam validate --lint` | Zero lint errors; pure-Python ZIP config | 1.5h | **MVP** | **Pending** |
| `M5-02` | Deploy initial `khidki-dev` stack (`sam build` + `sam deploy`) & confirm SNS email | Hamzah | `M5-01` | `infrastructure/samconfig.toml` | `aws cloudformation describe-stacks` | `CREATE_COMPLETE`; SNS email `Subscribed` | 30m | **MVP** | **Pending** |
| `M6-01` | Align AI/rules (`origin/aditya-phase9-ai` + approved citations for `ADV-001`/`ADV-002`/`EMG-001`) | Aditya Yadav | `M3` | `ai/`, `risk_engine/` | `python -m pytest tests/` | All 4 canonical tiers & safety tests pass offline | 2h | **MVP** | **Pending** |
| `M6-02` | Implement 7 `/api/v1` handlers, Option B auth, DDB conditional repos, `VoiceProcessor`, `VoiceFailureHandler` | Aditya Singh / Antigravity | `M5-02`, `M6-01` | `backend/`, `shared/` | `python -m pytest` (50 matrix tests) | All unit/contract tests pass; `HouseholdCheckInView` hides internals | 3h | **MVP** | **Pending** |
| `M6-03` | Seed synthetic `hh-synth-*` households into `khidki_households` | Hamzah / Aditya Singh | `M5-02` | `data/synthetic/`, `scripts/` | `aws dynamodb scan --select COUNT` | Synthetic ward records seeded (0 PII) | 15m | **MVP** | **Pending** |
| `M7-01` | Relocate React app to `frontend/`, strip browser risk engines/demo passwords, wire `/api/v1` & `MediaRecorder` | Shyam | `M3` | `frontend/` | `npm run build` | Clean production build; zero client-side safety verdicts | 2.5h | **MVP** | **Pending** |
| `M8-01` | Deploy `frontend/` to AWS Amplify Hosting & update backend CORS origin | Hamzah | `M6-02`, `M7-01` | Amplify Console | Browser HTTPS test | Amplify loads over HTTPS; zero CORS errors | 30m | **MVP** | **Pending** |
| `M9-01` | Execute Stage 7 E2E QA (login, isolation, sync text emergency, open-window `HIGH_RISK`, voice `202`+poll, S3 `412`, SNS email) | Hamzah + Team | `M8-01` | `docs/reports/` | Live `curl` + browser + CloudWatch | All 8 Stage 7 E2E checks pass with observed evidence | 1h | **MVP** | **Pending** |
| `OPT-01` | Add GitHub Actions CI (`pytest`, `ruff`, `sam validate`) & AWS OIDC deploy | Hamzah | `M9-01` | `.github/workflows/` | GitHub Actions run | Green CI on PR to `demo` | 1h | Optional | **Deferred** |
| `OPT-02` | Enable Amazon Polly (`Kajal`) playback for `APPROVED` messages | Aditya Yadav | `M9-01` | `ai/`, `infrastructure/` | Polly test | Audio plays only for `APPROVED` templates | 1h | Optional | **Deferred** |
| `OPT-03` | Add EventBridge Scheduler automated nightly cold-wave rule | Hamzah | `M9-01` | `infrastructure/template.yaml` | Scheduler invoke log | Creates scheduled synthetic check-ins | 45m | Optional | **Deferred** |
