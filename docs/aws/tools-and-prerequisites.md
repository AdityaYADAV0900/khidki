# Khidki — Required Tools & Prerequisites Checklist

> **Workflow Policy:** Docker, WSL, and GitHub CLI (`gh`) are **not** required. Use local Python unit tests, ZIP-based AWS SAM deployments, AWS cloud integration testing, standard Git CLI, and the GitHub website. Do not install software without owner approval.

| Tool | Purpose in Khidki | Official Doc / Install Reference | Minimum / Target Version | Verification Command | Deployment Stage |
|---|---|---|---|---|---|
| **AWS Management Console** | Root MFA setup, IAM user/SSO, $100 credits & budget alerts, SNS email confirmation, Amplify UI | [AWS Console](https://console.aws.amazon.com/) | Web browser | Browser sign-in | Stages 1, 5, 6, 8 |
| **AWS CLI v2** | Browser-based temporary login (`aws login`), read-only service checks, S3/DDB/SNS verification | [AWS CLI v2 Install](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) | `>= 2.32.0` (`2.44.1` verified locally) | `aws --version` & `aws sts get-caller-identity` | Stages 1, 2, 5, 7, 8 |
| **AWS SAM CLI** | Validate `template.yaml`, build pure-Python Lambda ZIPs, deploy/delete CloudFormation stacks | [SAM CLI Install](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html) | `>= 1.120` (`1.175.0` verified locally) | `sam --version` | Stages 2, 3, 4, 8 |
| **Python** | Primary backend, AI/rules, and validation runtime | [Python Downloads](https://www.python.org/downloads/) | `3.14` preferred (`3.14.10` verified); `3.13` fallback | `python --version` | Stages 2–7 |
| **Python `venv`** | Isolate project test/dev tools cleanly from global Windows site-packages | Built into Python stdlib | Stdlib `venv` | `python -m venv --help` | Stages 2, 7 |
| **`pip`** | Install local test/dev dependencies (`boto3`, `pytest`, `moto`, `ruff`) inside `.venv` | Bundled with Python | `>= 24.0` (`26.2.2` verified) | `python -m pip --version` | Stage 2 |
| **`boto3`** | AWS SDK for Python (built into Lambda runtime; needed in local `.venv` for unit/integration scripts) | [Boto3 Docs](https://boto3.amazonaws.com/v1/documentation/api/latest/guide/quickstart.html) | `>= 1.34` (install in `.venv` when coding starts) | `python -c "import boto3; print(boto3.__version__)"` | Stages 2, 5, 7 |
| **Node.js** | Run Vite/React frontend build & local dev server | [Node.js](https://nodejs.org/) | Active LTS (`v26.14.0` verified) | `node --version` | Stages 2, 6, 7 |
| **`npm`** | Install frontend packages and build `frontend/dist` | Bundled with Node.js | `>= 10` (`12.0.1` verified) | `npm --version` | Stages 2, 6 |
| **Git** | Standard CLI version control (`hamzah`, `demo`, `main`, HTTPS pushes) | [Git SCM](https://git-scm.com/downloads) | `>= 2.40` (`2.56.1` verified) | `git --version` | All stages |
| **GitHub Website** | Pull requests (`hamzah -> demo -> main`), branch protection, Amplify repo connection | [GitHub](https://github.com/syedhamzah-dev/khidki) | Web browser | Browser access | Stages 2, 6 |
| **VS Code (or IDE)** | Editing Markdown, YAML, Python, React, reviewing diffs | [VS Code](https://code.visualstudio.com/) | Current | N/A | All stages |
| **`curl` or Postman** | Manual HTTP endpoint & CORS verification against deployed HTTP API v2 | Built into Windows / [Postman](https://www.postman.com/) | Current | `curl.exe --version` | Stages 4, 7 |
| **`pytest`** | Run deterministic `risk_engine`, `ai`, schema, and mocked `backend` unit tests | [pytest Docs](https://docs.pytest.org/) | `>= 8.0` (`9.1.1` verified) | `python -m pytest --version` | Stages 2, 4, 7 |
| **Mermaid** | Architecture diagram syntax (GitHub renders natively; optional CLI `mmdc` not required) | [Mermaid Docs](https://mermaid.js.org/) | Markdown fenced blocks | Visual inspect / GitHub preview | Documentation |
| **Coding Agents** | Antigravity (primary implementer) & Codex (independent reviewer) under `AGENTS.md` | Project governance | N/A | Per module workflow | All stages |
