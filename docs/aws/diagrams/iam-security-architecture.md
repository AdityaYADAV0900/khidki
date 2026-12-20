# Diagram 6 — IAM & Security Architecture

> **Status:** Planned Architecture (Not Yet Deployed). Shows Option B auth isolation, least-privilege IAM execution roles, S3 prefix boundaries, and secrets separation.

```mermaid
flowchart TB
    subgraph Browser["Untrusted Browser (Amplify Origin Only)"]
        HHClient["Household Session (In-Memory Scoped Bearer Token)"]
        OpClient["Operator Session (In-Memory Bearer Token, Never in React Build)"]
    end

    subgraph AuthEdge["API Gateway HTTP API v2 (CORS + Throttling)"]
        RoutePub["POST /operator/login (Public, Throttled)"]
        RouteOp["Operator Routes (/logout, /triggers/cold-wave, /dashboard/wards)"]
        RouteHH["Household/Operator Routes (/upload-url, /respond, /checkins/{id})"]
        AuthZ["Server-Side Authorizer & Ownership Validator (TTL=0 or Resource-Scoped)"]
    end

    subgraph SecretsBoundary["Secrets Boundary"]
        SSM["SSM Parameter Store / Secrets Manager (Operator Hash & HMAC Signing Key)"]
    end

    subgraph IAMRoles["Least-Privilege IAM Execution Roles"]
        RoleAPI["KhidkiApiLambdaRole: DDB CRUD/Query, s3:PutObject + s3:GetObject (raw-audio/*), bedrock:InvokeModel, lambda:InvokeFunction (VoiceProcessor), sns:Publish, Logs"]
        RoleVoice["KhidkiVoiceProcessorRole: s3:GetObject (raw-audio/*), s3:PutObject/GetObject (transcripts/*), Transcribe Jobs, bedrock:InvokeModel, DDB Get/Update checkins, sns:Publish, lambda:InvokeFunction (FailureHandler), Logs"]
        RoleFail["KhidkiVoiceFailureHandlerRole: DDB GetItem/UpdateItem (khidki_checkins ONLY) + Logs"]
        RoleDeploy["KhidkiDeployIdentity (Human/CI Deployer): CloudFormation, SAM Bucket, Scoped IAM PassRole"]
    end

    subgraph StorageIsolation["Private S3 & Projection Boundary"]
        S3Priv[("Private S3 Bucket (BlockPublicAccess=True, SSE-S3, If-None-Match: *)")]
        Proj["HouseholdCheckInView Allowlist (Hides S3 keys, SNS locks, Transcribe IDs)"]
    end

    OpClient -->|"HTTPS Bearer"| RouteOp
    HHClient -->|"HTTPS Bearer"| RouteHH
    OpClient -->|"HTTPS Login"| RoutePub
    RoutePub --> AuthZ
    RouteOp --> AuthZ
    RouteHH --> AuthZ
    AuthZ -->|"Verify HMAC / Session Revocation"| SSM
    AuthZ -->|"Role & Owner Check OK"| RoleAPI
    AuthZ -->|"Household Projection"| Proj
    RoleAPI -->|"Signed Conditional PUT"| S3Priv
    RoleVoice -->|"Read Audio / Write Transcript"| S3Priv

    style Browser fill:#f8fafc,stroke:#64748b,stroke-width:2px
    style AuthEdge fill:#fefce8,stroke:#ca8a04,stroke-width:2px
    style SecretsBoundary fill:#fdf2f8,stroke:#db2777,stroke-width:2px
    style IAMRoles fill:#ecfdf5,stroke:#059669,stroke-width:2px
    style StorageIsolation fill:#eff6ff,stroke:#2563eb,stroke-width:2px
```
