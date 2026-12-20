# Module 4 Report — AWS Infrastructure and Deployment Blueprint

**Project:** Khidki (Angithi Alert)  
**Date:** 20 December 2026  
**Branch:** `hamzah`  
**Status:**
- **AWS INFRASTRUCTURE PLANNING AND DOCUMENTATION — COMPLETE** *(subject to successful review)*
- **AWS INFRASTRUCTURE IMPLEMENTATION — PENDING**
- **AWS DEPLOYMENT — NOT EXECUTED**

---

## 1. Documentation Summary

Created the complete implementation-ready AWS infrastructure and deployment blueprint under `docs/aws/` and `docs/aws/diagrams/` aligned with Module 2A (`1c3e8d0`) and Module 3 (`79b3161`), without creating SAM templates, application code, IAM users/roles, or AWS resources.

---

## 2. Exact Files Created (18 Files)

- **Navigation & Core Guides (`docs/aws/` — 9 files):**
  - `docs/aws/README.md`
  - `docs/aws/aws-service-inventory.md`
  - `docs/aws/infrastructure-blueprint.md`
  - `docs/aws/tools-and-prerequisites.md`
  - `docs/aws/deployment-guide.md`
  - `docs/aws/iam-and-security.md`
  - `docs/aws/cost-and-scalability.md`
  - `docs/aws/implementation-checklist.md`
  - `docs/aws/troubleshooting.md`
- **Architecture Diagrams (`docs/aws/diagrams/` — 8 files):**
  - `docs/aws/diagrams/system-architecture.md`
  - `docs/aws/diagrams/text-checkin-sequence.md`
  - `docs/aws/diagrams/voice-processing-sequence.md`
  - `docs/aws/diagrams/safety-decision-flow.md`
  - `docs/aws/diagrams/dynamodb-data-model.md`
  - `docs/aws/diagrams/iam-security-architecture.md`
  - `docs/aws/diagrams/deployment-workflow.md`
  - `docs/aws/diagrams/failure-recovery.md`
- **Module Report (`docs/reports/` — 1 file):**
  - `docs/reports/module-4-report.md`

*(Note: Previously created untracked `docs/reports/module-4a-report.md` from Module 4A was left untouched in the working tree and is not staged in Module 4.)*

---

## 3. AWS Service Inventory & Diagrams Summary

- **15 Services Documented:** Lambda, API Gateway HTTP API v2, DynamoDB (`PAY_PER_REQUEST`), S3, Bedrock, Transcribe (`hi-IN`), SNS (confirmed email), IAM, CloudWatch, CloudFormation, AWS SAM, AWS Amplify Hosting (all Essential MVP); AWS Budgets (Operational Governance); Amazon Polly & EventBridge Scheduler (Deferred per ADR-001).
- **8 Mermaid Diagrams Completed:** System architecture, sync Hindi text sequence, async browser voice sequence, 4-tier safety decision flow, DynamoDB ER/access patterns, IAM & security architecture, Git/SAM deployment workflow, and 8-case failure recovery.
- **Limitation:** Mermaid CLI (`mmdc`) is not installed locally (nothing installed), so SVG/PNG export was not performed; diagrams were checked structurally and for valid Mermaid syntax headers/balanced fences.

---

## 4. Cost Assumptions & Remaining Implementation Requirements

- **Unverified Cost Estimates (`ap-south-1`):** ~`$0–$3`/mo (and `< $2` for 4-day 25-household demo), `~$12.50`/mo (100 hh), `~$124.55`/mo (1,000 hh), `~$1,244.30`/mo (10,000 hh), assuming 30 check-ins/household/month, 70/30 text/voice split, 30s audio clips, lightweight Bedrock tokens, and 7-day S3/log TTL. Budget alerts notify only—they do not enforce a hard spending cap.
- **Remaining Implementation Requirements:**
  1. Complete `aws login` in `ap-south-1` and verify $100 credits + `$20` budget alert.
  2. Verify `python3.14` runtime, Bedrock model availability, and IAM `PassRole` permissions in `ap-south-1`.
  3. Author `infrastructure/template.yaml` and deploy `khidki-dev` (Module 4B/5).
  4. Implement `backend/` + integrate `ai/` (`ADV-001`/`ADV-002`/`EMG-001` reviewed citations) + relocate `frontend/` (Modules 6–8).
  5. Validate Mermaid SVG/PNG rendering when a renderer is available.
