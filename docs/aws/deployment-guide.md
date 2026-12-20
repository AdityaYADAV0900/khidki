# Khidki — Step-by-Step AWS Deployment Guide (Beginner-Friendly)

> **Future Execution Instructions Only:** Nothing in this guide has been executed yet. Run these commands only when authorized during Modules 4B–9 after code and `infrastructure/template.yaml` exist.

---

## Stage 1 — Account Preparation (Manual in Console + PowerShell)
1. **Enable Root MFA & Create an IAM User / SSO User:**
   - Sign into the [AWS Management Console](https://console.aws.amazon.com/), enable **MFA on Root**, and **never create Root access keys**.
   - Create an IAM User (e.g., `khidki-deployer`) with scoped administrator/deployment permissions (or use IAM Identity Center SSO).
2. **Sign in via AWS CLI v2 (Temporary Credentials):**
   ```powershell
   # Future execution command (do not create static keys)
   aws login
   aws configure set region ap-south-1
   ```
   *Expected result:* Browser opens -> sign in -> `aws sts get-caller-identity` prints your IAM User/Role ARN and Account ID.
3. **Verify $100 Credits & Set Notification-Only Budget Alerts:**
   - AWS Console -> **Billing and Cost Management** -> **Credits** (verify balance & expiry) -> **Budgets** -> create a `$20` monthly budget alerting at `25% ($5)`, `50% ($10)`, and `100% ($20)`. *(Alerts notify only—they do not enforce a hard cap.)*
4. **Read-Only Service & Runtime Verification in `ap-south-1`:**
   ```powershell
   aws lambda list-functions --region ap-south-1
   aws dynamodb list-tables --region ap-south-1
   aws bedrock list-foundation-models --region ap-south-1 --query "modelSummaries[?contains(modelId,'nova') || contains(modelId,'haiku')].modelId"
   ```

---

## Stage 2 — Local Environment Preparation
```powershell
# Future execution commands in repo root (C:\Users\mohdh\Desktop\Projects\Khidki)
git status
python --version   # Expect Python 3.14.x
sam --version      # Expect SAM CLI >= 1.175.0
node --version     # Expect Node LTS
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install boto3 pytest moto ruff
python -m pytest
```
*Common error:* Running `python3` triggers the Windows Store stub—always use `python` or `.venv\Scripts\python.exe`.

---

## Stage 3 — Infrastructure Preparation (Modules 4B / 5)
1. Author `infrastructure/template.yaml` matching [infrastructure-blueprint.md](infrastructure-blueprint.md) (no Docker required; `PackageType: Zip`).
2. Store operator password hash & HMAC signing key securely in **SSM Parameter Store** (`SecureString`) or **Secrets Manager**—never commit secrets or embed them in `template.yaml` defaults:
   ```powershell
   # Future execution example (placeholder values)
   aws ssm put-parameter --name "/khidki/dev/hmac-secret" --type "SecureString" --value "<GENERATE_RANDOM_32_BYTE_HEX>" --region ap-south-1
   ```
3. Verify `AllowedOrigins` parameter matches `http://localhost:5173` (initially) and later your Amplify `https://...amplifyapp.com` URL.

---

## Stage 4 — Initial SAM Build & Guided Deployment
```powershell
# Future execution commands
sam validate --template-file infrastructure/template.yaml --lint
sam build --template-file infrastructure/template.yaml
sam deploy --guided --stack-name khidki-dev --region ap-south-1 --resolve-s3 --capabilities CAPABILITY_IAM
```
*Expected result:*
- `sam build` packages pure-Python Lambda ZIPs without Docker.
- CloudFormation creates `khidki-dev` and prints `Outputs`: `ApiBaseUrl`, `AudioBucketName`, `EscalationTopicArn`.
- Verify stack status:
  ```powershell
  aws cloudformation describe-stacks --stack-name khidki-dev --region ap-south-1 --query "Stacks[0].StackStatus"
  ```
  Expect `"CREATE_COMPLETE"`.

---

## Stage 5 — Application Integration & Synthetic Seeding
1. **Confirm SNS Email Subscription:**
   ```powershell
   aws sns subscribe --topic-arn "<EscalationTopicArn>" --protocol email --notification-endpoint "<TEST_OPERATOR_EMAIL>" --region ap-south-1
   ```
   Open that inbox and click **Confirm subscription** (mandatory before alerts arrive).
2. **Seed Synthetic Households (`khidki_households`):** Run your Python synthetic seed script (`data/synthetic/`) using `is_synthetic=true` and `hh-synth-*` IDs only.
3. **Verify AI & Rules Integration:** Run `pytest` on `ai/` + `risk_engine/` confirming `ADV-001`/`ADV-002`/`EMG-001` approval status and precedence rules.

---

## Stage 6 — Frontend Deployment (AWS Amplify Hosting)
1. Ensure Shyam's React app is cleanly integrated under `frontend/` on `demo`.
2. In AWS Console -> **AWS Amplify** (`ap-south-1`) -> **Create new app** -> connect GitHub `syedhamzah-dev/khidki`, branch `demo`, app root `frontend/`.
3. Set Amplify environment variable `VITE_API_BASE_URL` = `<ApiBaseUrl from Stage 4>`.
4. Deploy Amplify, copy the live `https://main.<app-id>.amplifyapp.com` origin, and update `AllowedOrigin` on your SAM stack (`sam deploy`) so API Gateway and S3 CORS permit the Amplify domain.

---

## Stage 7 — End-to-End Verification (Cloud QA)
Run these checks in order against the deployed `ApiBaseUrl`:
1. **Operator Login:** `POST /api/v1/operator/login` -> `200 OK` (`access_token`).
2. **Household Isolation:** Call `POST /api/v1/triggers/cold-wave` using a household token -> `403 Forbidden`.
3. **Cold-Wave Trigger:** Operator calls `POST /api/v1/triggers/cold-wave` (`ward-07`) -> `201 Created` + scoped `household_token`.
4. **Sync Hindi Text + Emergency:** `POST /api/v1/checkins/{id}/respond` (`input_mode: "text"`) with headache/dizziness -> `200 OK`, `EMERGENCY_PATHWAY`, `emergency_flag: true`, `notification_state: "DISPATCH_ATTEMPTED"`. Check test email inbox!
5. **Open-Window Rule:** Submit indoor `angithi` + open window (no symptoms) -> `HIGH_RISK` (never safe).
6. **Browser Voice Flow:** Amplify UI -> record `<= 15s` audio -> `POST /upload-url` -> S3 `PUT` with `If-None-Match: *` -> `POST /respond` (`202`) -> bounded `GET /checkins/{id}` poll -> `ASSESSED`.
7. **S3 Reuse Guard:** Replay the same pre-signed URL -> S3 rejects with `412 Precondition Failed`.
8. **Dashboard:** `GET /api/v1/dashboard/wards?ward_id=ward-07` -> shows aggregates and non-detector disclaimer.

---

## Stage 8 — Cleanup & Rollback
- **Rollback a failed update:** CloudFormation automatically rolls back `UPDATE_FAILED` stacks to `UPDATE_ROLLBACK_COMPLETE`.
- **Full Teardown After Hackathon (Prevents Ongoing Charges):**
  1. Empty S3 audio bucket & SAM artifact bucket first (CloudFormation cannot delete non-empty S3 buckets):
     ```powershell
     aws s3 rm s3://<AudioBucketName> --recursive
     ```
  2. Delete SAM/CloudFormation stack:
     ```powershell
     sam delete --stack-name khidki-dev --region ap-south-1
     ```
  3. Delete Amplify app in Amplify Console and check **Billing -> Bills** 24 hours later to confirm zero active spend.
