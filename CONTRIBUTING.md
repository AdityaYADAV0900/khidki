# CONTRIBUTING.md — Workflow, Branches & Review Process

Welcome to **Khidki (Angithi Alert)**. Please follow these repository conventions throughout the AWS Winter Hackathon (17–20 December 2026).

## 1. Branch Management & Tooling

Use **standard Git CLI** (`git` over HTTPS with Git Credential Manager / browser-based authentication) as the standard version-control interface, and use the **GitHub website** for pull requests and repository administration. Neither GitHub CLI (`gh`) nor Docker is a mandatory dependency.

The repository follows a structured GitHub branching strategy:

- **`main`**: Stable release branch (protected; merges come from tested `demo`).
- **`demo`**: Integration and testing branch (completed modules are integrated via Pull Request).
- **`hamzah`**: Hamzah's active development branch.
- **Future teammate branches:** `aditya-main` (AI/ML), `aditya-singh` (backend), and `shyam` (frontend). *(Only `main`, `demo`, and `hamzah` are created during initial setup.)*

Rules:
- Never force push or delete shared branch history (`main`, `demo`).
- Individual commits and pushes to a development branch do not require Pull Requests.
- Initial repository bootstrapping does not require Pull Requests.
- Teammate branches, branch protection rules, and collaborator permissions are configured only with Hamzah's approval.

## 2. Module Implementation & Review Lifecycle

Every module follows this workflow:

1. **Implement:** Antigravity implements the module on `hamzah`.
2. **Verify:** Antigravity runs relevant local/cloud checks and records exact outputs.
3. **Independent Review:** Codex independently reviews the diff, governance/safety rules, and module report.
4. **Remediate:** Antigravity resolves any confirmed findings and re-verifies.
5. **Approval & Push:** Hamzah approves the changes; reviewed changes are committed and pushed to `hamzah`.
6. **Integrate to `demo`:** Completed modules are integrated into `demo` using Pull Requests.
7. **Release to `main`:** Final tested releases are merged from `demo` into `main`.

## 3. Commit Conventions

Use clear [Conventional Commits](https://www.conventionalcommits.org/) style messages:

- `feat:` New feature or module capability
- `fix:` Bug fix or rule correction
- `docs:` Documentation, governance, ADR, or report updates
- `test:` Unit or integration tests
- `infra:` AWS SAM template or deployment configuration changes
- `refactor:` Code restructuring without behavior change
- `chore:` Repository maintenance or tooling setup

Example: `docs: initialize repository governance and monorepo layout`

## 4. Safety, Secrets & Docker-Free Packaging Guidelines

- Never commit `.env`, AWS credentials, private keys, or real household data.
- Place only synthetic datasets under `data/synthetic/`.
- Use a Docker-free AWS workflow: local Python unit tests (`pytest` in `.venv`), AWS cloud integration tests, and ZIP-based Lambda deployments via AWS SAM.
- **Windows-to-Linux native dependency caution:** Because AWS Lambda runs on Amazon Linux (`x86_64` / `arm64`), avoid bundling native Windows (`win_amd64`) wheels into Lambda ZIPs. Prefer pure-Python packages + Lambda's built-in `boto3`/`botocore`, or package compiled dependencies (e.g., `pydantic-core`) using `manylinux` wheels or Linux CI (`ubuntu-latest`).
- Coordinate before modifying files owned by another teammate.
