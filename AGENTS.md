# AGENTS.md — Engineering Governance & Safety Rules

This document defines mandatory operational rules for AI coding agents (**Antigravity**, **Codex**) and contributors working on **Khidki (Angithi Alert)**.

## 1. Agent & Human Roles

- **Antigravity (Primary Implementation Engineer):** Implements scoped modules, runs verification checks, documents actual observed outputs, and resolves confirmed review findings on the `hamzah` branch.
- **Codex (Independent Reviewer):** Reviews code, architecture, safety rules, tests, and module reports before commits or merges are approved.
- **Hamzah (Project Owner & Lead Architect):** Approves all architectural decisions, API contracts, new dependencies, AWS resources, commits, merges into `demo`, and deployments.

## 2. Mandatory Safety & Domain Rules

1. **System Boundary:** Khidki is **not** a carbon monoxide detector and must **never** claim to verify household safety.
2. **LLM Responsibility Limit:** The LLM extracts structured information only; it must **not** independently generate safety advice.
3. **Deterministic Safety Decisions:** All safety assessments must use deterministic, officially sourced rules.
4. **Open-Window Rule:** An open window must **not** automatically classify indoor coal burning as safe.
5. **Fail-Safe Missing Data Rule:** Missing, incomplete, or ambiguous responses must **not** be classified as safe.
6. **Emergency Pathway:** Suspected carbon monoxide exposure requires an explicit emergency response pathway.
7. **Synthetic Data Only:** Use synthetic household information and test notification recipients only—never real PII or unverified citizen phone numbers.
8. **Notification Honesty:** Never claim that Amazon SNS publication guarantees end-user notification delivery.

## 3. Security, Credential & Engineering Discipline

9. **No Credential Exposure:** Never store, print, commit, or request AWS secret keys, tokens, or real secrets in code, docs, logs, or `.env.example`.
10. **No Fabricated Test Results:** Report only commands actually executed and outputs directly observed. Never invent or extrapolate passing tests.
11. **Justified Scope Only:** Do not introduce new dependencies or AWS resources without explicit justification and Hamzah's approval.
12. **No Mandatory Docker Dependency:** Do not introduce Docker-dependent development workflows as mandatory requirements. Use local Python unit tests, AWS cloud integration testing, and ZIP-based Lambda deployment via AWS SAM with Lambda-compatible dependencies.
13. **Windows-to-Linux Packaging Discipline:** AWS Lambda runs on Amazon Linux (`x86_64` / `arm64`), whereas local development runs on Windows. Never package native Windows (`win_amd64`) wheels into Lambda ZIPs; use pure-Python dependencies, `manylinux` wheels, or Linux CI (`ubuntu-latest`) builds for packages with compiled extensions (such as `pydantic-core`).
14. **Teammate Coordination:** Do not modify another teammate's implementation without explicit coordination.

## 4. Architectural Approval Requirements

Hamzah's explicit approval is required before:
- Modifying API contracts (`docs/api/` or `shared/` schemas)
- Adding Python/Node dependencies or changing Lambda runtime targets
- Defining, creating, modifying, or deploying AWS resources (`infrastructure/`)
- Creating Git commits, pushing branches, or merging/integrating changes into `demo` or `main`
- Creating teammate branches or modifying GitHub branch protection / collaborator settings

## 5. Testing Standards

- Unit tests live under `tests/` and run locally with `pytest` inside an isolated project virtual environment (`.venv`) using synthetic data and mocked/isolated AWS boundaries where appropriate.
- Safety-critical deterministic rules (`risk_engine/`) require explicit boundary and failure-mode test coverage (including open-window and missing-response cases).
- Every verification claim must cite the exact command run and observed pass/fail counts after the final edit.

## 6. Git & GitHub Workflow

- **Version-Control & Administration Tooling:**
  - Use **standard Git CLI** (`git` over HTTPS with Git Credential Manager / browser-based authentication) as the standard version-control interface.
  - Use the **GitHub website** for pull requests and repository administration.
  - Do **not** treat GitHub CLI (`gh`) or Docker as mandatory workflow dependencies.
- **Branch Strategy:**
  - `main`: stable release branch.
  - `demo`: integration and testing branch.
  - `hamzah`: Hamzah's active development branch.
  - Future teammate branches (created only when needed/approved): `aditya-main` (AI/ML), `aditya-singh` (backend), `shyam` (frontend).
- **Mandatory Module Workflow:**
  1. Antigravity implements on `hamzah`.
  2. Antigravity executes relevant checks.
  3. Codex independently reviews the implementation.
  4. Antigravity resolves confirmed issues.
  5. Hamzah approves changes.
  6. Reviewed changes are committed and pushed to `hamzah`.
  7. Completed modules are integrated into `demo` using Pull Requests.
  8. Final tested releases are merged from `demo` into `main`.
- **Pull Request Exceptions & Safety:**
  - Individual commits and pushes on a developer branch do not require Pull Requests.
  - Initial repository bootstrapping does not require Pull Requests.
  - **Never** force push, rewrite shared history, or automatically merge into `demo` or `main`.
