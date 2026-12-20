# Integration guide - Developer 3 - Backend, Database & Serverless (AWS) Engineer
## Checkpoints
| CP | When | What must work | Verified by |
|---|---|---|---|
| CP1 | Day1 evening | Everyone's skeleton runs; contracts frozen; mocks served | Dev1 |
| CP2 | Day2 evening | Backend imports khidki_rules; dashboard reads real API | Dev1 |
| CP3 | Day3 midday | SIMULATED check-in E2E on AWS; escalation visible | Dev1 + all |
| CP4 | Day4 noon | Feature freeze; 2 clean E2E runs | Dev1 |
## Git
Branches: `main` (protected) <- `develop` <- `feature/<dev>-<phase>`. Commit: `type(scope): msg` e.g. `feat(rules): add TP-003`. PR template: what/why/tests run/contract impact/screenshots. One review by Dev1 (or the receiving dev). Contract files change ONLY via Dev1.
## Mock-first rule
Dev2 uses shared/mocks until Dev3 deploys. Dev3 uses mock parser output until Dev4 delivers. Mock parser sample: see API_AND_DATA_CONTRACTS.md example.
## Must not change without approval
shared/contracts/*, enum names, endpoint paths, rule IDs/precedence, status names.