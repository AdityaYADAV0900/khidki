# Troubleshooting - Developer 3 - Backend, Database & Serverless (AWS) Engineer
| Phase | Symptom / cause -> fix |
|---|---|
| B0 | Docker not running for sam local -> start Docker |
| B1 | DynamoDB reserved words -> ExpressionAttributeNames |
| B2 | Scheduler role missing invoke permission |
| B3 | Layer import path -> python/ folder structure |
| B4 | SNS sandbox/unverified email -> verify identity |
| B5 | Query returns partial -> pagination LastEvaluatedKey |
| B6 | Throttling -> reserved concurrency not needed at demo scale |
| any | Contract mismatch -> do not patch locally; open issue to Dev1 |
| any | AccessDenied -> check profile/region/role; ask Dev1 |
| any | Hindi text garbled -> UTF-8 everywhere |