# Khidki — AWS & Deployment Troubleshooting Runbook

| Symptom / Error | Likely Cause | Verified Fix |
|---|---|---|
| `Unable to locate credentials. You can configure credentials by running "aws login".` | AWS CLI has no active session/profile | Run `aws login` in your normal PowerShell terminal, complete browser login (IAM user, not root access key), and run `aws configure set region ap-south-1`. |
| `python3` opens Microsoft Store or fails on Windows | Windows App Execution Alias intercepts `python3` | Always run `python` (or `.venv\Scripts\python.exe`), or disable Windows Store `python`/`python3` aliases in Windows Settings. |
| Lambda fails with `No module named 'pydantic_core._pydantic_core'` | Compiled Windows (`win_amd64`) wheel zipped into Amazon Linux Lambda | Remove compiled packages (`pydantic`, `jsonschema`/`rpds-py`, `numpy`) from Lambda ZIPs; use pure-Python stdlib `dataclasses` + Lambda-provided `boto3`. |
| S3 direct upload fails with `412 Precondition Failed` or `409 Conflict` | Browser reused an expired/already-uploaded pre-signed PUT URL (`If-None-Match: *`) | Expected overwrite protection: request a fresh `POST /api/v1/checkins/{id}/upload-url` (`upload_attempt_id`) and upload once. |
| Browser S3 PUT fails with CORS error | `AllowedHeaders` missing `If-None-Match` or `AllowedOrigins` missing Amplify domain | Ensure S3 CORS allows `PUT`, `AllowedHeaders: ["Content-Type", "If-None-Match", "x-amz-*"]`, and exact `https://<app>.amplifyapp.com` origin. |
| `ApiLambda` throws `AccessDeniedException` on `HeadObject` | Incorrect/missing `s3:GetObject` permission (note `s3:HeadObject` is invalid IAM) | Grant `s3:GetObject` on `arn:aws:s3:::<audio-bucket>/raw-audio/*` in `KhidkiApiLambdaRole`. |
| `ApiLambda` throws `AccessDeniedException` on Bedrock | Missing `bedrock:InvokeModel` on `KhidkiApiLambdaRole` or model not enabled in `ap-south-1` | Verify model in `aws bedrock list-foundation-models --region ap-south-1`; attach scoped `bedrock:InvokeModel` (and `GetInferenceProfile` if cross-region). |
| Check-in stays in `TRANSCRIBING` after worker crash | `OnFailure` destination missing or stale deadline reconciliation not triggered | Verify `MaximumRetryAttempts: 0`, `OnFailure -> VoiceFailureHandlerFunction`, and `GET /checkins/{id}` `>105s` `FAILED_TIMEOUT` check. |
| SNS escalation email not received | Email subscription still `PendingConfirmation`, or `notification_state` is `DISPATCH_FAILED`/`DISPATCH_UNKNOWN` | Check operator inbox and click **Confirm subscription**; verify `sns:Publish` ARN and inspect `khidki_checkins.notification_state`. |
| `sam delete` fails on S3 bucket | CloudFormation cannot delete non-empty S3 buckets | Empty bucket first (`aws s3 rm s3://<bucket> --recursive`), then re-run `sam delete`. |
