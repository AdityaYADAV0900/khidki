# Diagram 7 — Deployment & GitHub Workflow

> **Status:** Planned Workflow (GitHub branches `main`, `demo`, `hamzah` exist; AWS SAM build/deploy and Amplify deployment are NOT yet executed).

```mermaid
flowchart LR
    subgraph GitFlow["Standard Git CLI + GitHub Website Workflow"]
        DevBranches["Personal Branches (hamzah, aditya, shyam)"] -->|"Reviewed Pull Requests (GitHub UI)"| Demo["demo Branch (Integration & QA)"]
        Demo -->|"Final Tested Release PR"| Main["main Branch (Stable Release)"]
    end

    subgraph LocalOrCI["Docker-Free SAM ZIP Build (Windows / Linux)"]
        SAMVal["1. sam validate --lint"] --> SAMBuild["2. sam build (Pure-Python ZIPs, Python 3.14)"]
        SAMBuild --> SAMDeploy["3. sam deploy (Creates CloudFormation Stack)"]
    end

    subgraph AWSDeploy["AWS CloudFormation Stack (ap-south-1 Provisional)"]
        CFN["CloudFormation Stack (khidki-dev)"] --> BackendRes["API Gateway + 3 Lambdas + 2 DDB Tables + S3 + SNS + IAM + CloudWatch"]
        BackendRes --> AmplifyDeploy["Amplify Hosting Build (VITE_API_BASE_URL -> HTTPS SPA)"]
        AmplifyDeploy --> PostVerify["Post-Deploy QA (sts, curl/Postman, SNS Email, Sync Text, Async Voice)"]
    end

    Demo -.->|"Trigger Deployment (Manual CLI / Planned CI)"| SAMVal

    style GitFlow fill:#eff6ff,stroke:#2563eb,stroke-width:2px
    style LocalOrCI fill:#fefce8,stroke:#ca8a04,stroke-width:2px
    style AWSDeploy fill:#ecfdf5,stroke:#059669,stroke-width:2px
```
