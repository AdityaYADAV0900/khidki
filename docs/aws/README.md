# Khidki (Angithi Alert) — AWS Infrastructure & Deployment Blueprint

> **Current Phase Status (20 December 2026):**
> - **AWS Infrastructure Planning & Documentation (Hamzah + coding-agent assistance):** **COMPLETE (Module 4 — Subject to Review)**
> - **AWS Infrastructure Implementation (`infrastructure/template.yaml`, Lambda handlers, repos):** **PENDING**
> - **AWS Deployment & Account Service Verification:** **NOT EXECUTED** *(AWS CLI authentication is not yet configured on this workstation.)*

This directory contains the implementation-ready AWS infrastructure specification, service inventory, least-privilege IAM matrix, cost model, step-by-step deployment guide, troubleshooting runbook, and handover checklist for **Khidki (Angithi Alert)** in provisional region **`ap-south-1`** (Asia Pacific Mumbai).

> **Safety Boundary:** Khidki is **not** a carbon monoxide detector and must never claim to verify household safety. All hackathon development and demo workloads use **synthetic household data only**.

---

## Documentation Index

| Document | Purpose |
|---|---|
| [aws-service-inventory.md](aws-service-inventory.md) | Inventory of all 15 proposed AWS services (essential, optional, deferred), permissions, costs, failure modes, and account checks |
| [infrastructure-blueprint.md](infrastructure-blueprint.md) | Implementation-ready configurations for Lambda, API Gateway HTTP API v2, DynamoDB, S3, Bedrock, Transcribe, SNS, CloudWatch, and Amplify |
| [tools-and-prerequisites.md](tools-and-prerequisites.md) | Complete tools checklist (no Docker, WSL, or `gh` required) with version targets and verification commands |
| [deployment-guide.md](deployment-guide.md) | Beginner-friendly 8-stage deployment guide from AWS account prep to Amplify, end-to-end QA, and cleanup |
| [iam-and-security.md](iam-and-security.md) | Least-privilege IAM permission matrix, Option B authentication, S3 isolation, CORS, throttling, and log redaction |
| [cost-and-scalability.md](cost-and-scalability.md) | Transparent usage/cost formulas for 25, 100, 1,000, and 10,000 households, $100 credit safeguards, and service quotas |
| [implementation-checklist.md](implementation-checklist.md) | Actionable task-by-task handover checklist separating Core MVP from optional enhancements |
| [troubleshooting.md](troubleshooting.md) | Runbook for AWS CLI auth, Windows ZIP packaging, S3 `409`/`412`, CORS, Bedrock, Transcribe, SNS, and CloudFormation errors |

---

## Architecture Diagrams

| Diagram | Focus |
|---|---|
| [Diagram 1 — Complete AWS System Architecture](diagrams/system-architecture.md) | End-to-end components, trust boundaries, sync vs. async flows |
| [Diagram 2 — Hindi Text Check-In Sequence](diagrams/text-checkin-sequence.md) | Synchronous `POST /respond` (`text`) flow |
| [Diagram 3 — Browser Voice-Processing Sequence](diagrams/voice-processing-sequence.md) | Browser `MediaRecorder` -> conditional S3 PUT -> `202` -> Transcribe -> polling |
| [Diagram 4 — Safety Decision Flowchart](diagrams/safety-decision-flow.md) | 4-tier deterministic precedence, verifier blocking, static emergency help |
| [Diagram 5 — DynamoDB Data Model](diagrams/dynamodb-data-model.md) | `khidki_households` & `khidki_checkins`, keys, GSIs, conditional locks |
| [Diagram 6 — IAM & Security Architecture](diagrams/iam-security-architecture.md) | Household/operator auth, execution roles, S3 isolation, secrets boundary |
| [Diagram 7 — Deployment & GitHub Workflow](diagrams/deployment-workflow.md) | Personal branches -> PR -> `demo` -> `main`, SAM ZIP build, CloudFormation, Amplify |
| [Diagram 8 — Failure Handling & Recovery](diagrams/failure-recovery.md) | Recovery paths for Bedrock, Transcribe, duplicates, expired workers, DLQ/OnFailure, SNS locks |

---

## Related Governance & Contract Documents
- [Module 2A System Architecture](../architecture/system-architecture.md)
- [ADR-001 Architecture Decisions](../decisions/ADR-001-architecture.md)
- [OpenAPI 3.1 Specification](../api/openapi.yaml) & [API Contracts](../api/api-contracts.md)
- [State Machines](../api/state-machines.md) & [Contract Test Matrix](../api/contract-test-matrix.md)
- [Repository Governance (`AGENTS.md`)](../../AGENTS.md)
