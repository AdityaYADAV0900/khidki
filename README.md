# Khidki | Angithi Alert

**A winter safety check-in platform for households at risk of carbon monoxide exposure.**

AWS Winter Hackathon · 17–20 December 2026 · Team of four

> **Development edition — Hamzah's branch.** This README tracks my contribution as project lead. The final submission README will consolidate all four contributors' verified work.

## The problem

During cold winter nights, households may use coal-burning angithis indoors for warmth. Carbon monoxide is invisible and odorless, and dangerous exposure can go unnoticed. Khidki explores how proactive Hindi check-ins and structured escalation could help identify reported risky practices before they are overlooked.

## Our proposed solution

- Trigger household check-ins on scheduled or simulated cold-wave nights.
- Collect replies in Hindi through text or browser-based voice.
- Extract structured facts using AI, without allowing the model to invent safety advice.
- Evaluate responses using deterministic, officially sourced rules and a safety-message verifier.
- Publish controlled test escalation notifications and display reported risk on a ward dashboard.

**Safety boundary:** Khidki is not a carbon monoxide detector and cannot confirm household safety. An open window does not make indoor coal burning safe. Missing or ambiguous responses remain unverified. Suspected exposure requires an emergency response pathway, not merely a routine notification. All demo household data is synthetic.

## Proposed architecture

```mermaid
flowchart TD
    E[Scheduled or simulated trigger] --> L[Python Lambda]
    U[Household web interface] --> A[API Gateway]
    A --> L
    L --> V[Hindi voice / text processing]
    V --> X[AI structured extraction]
    X --> R[Deterministic rules and verifier]
    R --> L2[Assessment and escalation]
    L2 --> D[(DynamoDB)]
    L2 --> N[SNS test notification]
    D --> W[Ward dashboard via API]
```

This is a conceptual design, not a deployed architecture. Detailed decisions and API contracts are subject to team review.

## Team and ownership

| Contributor | Responsibility | Branch |
| --- | --- | --- |
| **Hamzah** | Project lead, architecture, AWS infrastructure, API contracts, integration, GitHub, CI/CD, QA and deployment | `hamzah` |
| Aditya Yadav | Hindi AI/ML, Transcribe and Polly, structured extraction, deterministic safety engine, source registry and 30-utterance evaluation | `aditya-main` (planned) |
| Aditya Pratap Singh | Backend APIs, database operations and service integration | `aditya-singh` (planned) |
| Shyam | Household interface, ward dashboard and backend assistance | `shyam` (planned) |

Responsibilities describe assigned scope, not claims of completed implementation.

## My contribution — Hamzah

### Human-led work completed

- Established the team responsibilities, development scope and approval workflow.
- Set up the AWS account and GitHub repository.
- Chose the three-branch foundation: stable `main`, integration `demo`, and personal `hamzah`.
- Directed the repository foundation, engineering governance and privacy-safe Git migration.
- Reviewed the independent audit findings and approved the corrected migration procedure.
- Chose a Docker-free development approach using local Python tests and AWS cloud integration testing.

### Currently learning and designing

- AWS IAM, Lambda, API Gateway, DynamoDB, Boto3 and SAM.
- Khidki's product workflow, system architecture and service boundaries.
- Shared API contracts and deployment decisions before approving implementation.

### My remaining responsibilities

- Approve architecture and API contracts with teammates.
- Establish and deploy the AWS infrastructure with least-privilege permissions.
- Integrate backend, frontend, voice processing and safety-engine components.
- Coordinate CI/CD, code reviews, cloud testing, cost monitoring and release QA.
- Consolidate all contributors' documentation into the final submission README.

## AI-assisted engineering disclosure

This project uses AI coding assistance under human direction. Generated work is not represented as manually authored work.

| Tool | Contribution to date |
| --- | --- |
| Antigravity | Implemented repository scaffolding, governance documentation and the approved Git migration. |
| Codex | Independently audited the environment, repository, security and migration; identified a Git ancestry issue before execution and verified the final branch state. |
| ChatGPT | Assisted with project planning, AWS learning guidance, module prompts, architecture discussion and this README update. |
| Hamzah | Sets requirements, coordinates the team, learns the architecture, reviews findings and retains final approval responsibility. |

Future AI-assisted implementation and review will be documented as work is completed.

## Technology stack (proposed)

| Layer | Technologies |
| --- | --- |
| Frontend | React, AWS Amplify |
| API and compute | API Gateway, Python, AWS Lambda |
| Data | DynamoDB, S3, Boto3 |
| AI and speech | Amazon Bedrock, Transcribe, Polly |
| Events and alerts | EventBridge Scheduler, SNS |
| Infrastructure and monitoring | AWS SAM, CloudFormation, IAM, CloudWatch |
| Engineering | Git, GitHub, pytest, planned GitHub Actions |

Service access, runtime selection and final architecture are still pending verification. Docker and WSL are not mandatory. Native dependencies must be packaged for the Lambda Linux runtime, not Windows.

## Development progress

- [x] M1A — Repository foundation
- [x] M1B — Independent environment and engineering audit
- [x] M1C — GitHub migration and governance
- [x] M1D — Independent migration verification
- [ ] M2 — Architecture design and approval (current phase)
- [ ] M3 — Shared API contracts
- [ ] M4 — AWS infrastructure
- [ ] M5 — Data and storage
- [ ] M6 — Backend integration
- [ ] M7 — Notifications and scheduling
- [ ] M8 — CI/CD
- [ ] M9 — Deployment and team integration
- [ ] M10 — Final QA and safety evaluation
- [ ] M11 — Documentation and submission

Module 1 passed independent Codex verification. AWS CLI authentication, service permissions, deployed application features and end-to-end tests are not yet verified. No live demo or performance results are claimed.

## Repository layout

| Directory | Purpose |
| --- | --- |
| `frontend/` | Household interface and ward dashboard |
| `backend/` | API handlers and backend services |
| `ai/` | Hindi speech and structured extraction |
| `risk_engine/` | Deterministic safety rules and verifier |
| `shared/` | Shared schemas and contracts |
| `infrastructure/` | AWS SAM templates and deployment configuration |
| `tests/` | Unit, integration and evaluation tests |
| `data/synthetic/` | Synthetic demo records |
| `docs/` | Architecture, API contracts, decisions and reports |
| `scripts/` | Development and validation helpers |

## Collaboration and release workflow

Individual branches → reviewed pull requests into `demo` → tested release into `main`.

Antigravity implements scoped tasks, Codex reviews independently, and Hamzah approves changes. Standard Git CLI and the GitHub website are sufficient. See [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for binding engineering and safety rules.

Each contributor should keep a separate contribution record (recommended: `docs/contributions/<branch>.md`) so individual documentation can be merged without overwriting the shared root README. At submission, Hamzah will consolidate verified features, architecture, setup instructions, test evidence, individual contributions, AI assistance and limitations into a single polished README.

---

*Built for the AWS Winter Hackathon 2026. Work in progress; not a production emergency-response service.*
