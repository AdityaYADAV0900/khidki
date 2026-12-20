# Khidki — AWS Cost & Scalability Plan

> **Pricing Disclaimer:** All dollar amounts below are **unverified planning estimates** based on standard AWS on-demand pricing concepts and must be verified against the official [AWS Pricing Calculator](https://calculator.aws/) and your AWS Billing Console. **Budget alerts notify only—they do NOT enforce a hard spending cap.**

---

## 1. Transparent Modeling Assumptions (Per Check-In)
Assume 1 cold-wave check-in cycle per household per day across a 30-day winter month (`30` check-ins/household/month), with a `70% text / 30% voice` split and `20%` escalation rate:
- **API Requests:** ~`4` API Gateway + `ApiLambda` calls per text check-in (`0.5s` avg @ `512 MB`), ~`7` calls per voice check-in (including polling).
- **Audio & Transcribe:** `30%` voice check-ins x `0.5 min` (`30s` max clip, `~250 KB` WebM) -> `0.15` Transcribe min/check-in average.
- **Bedrock Tokens:** ~`800` input tokens + `250` output tokens per check-in (lightweight model tier, `maxTokens: 400`).
- **DynamoDB:** ~`6` writes (`1 KB` units) + `8` reads per check-in (`PAY_PER_REQUEST`).
- **SNS:** `0.2` confirmed email publishes per check-in.

---

## 2. Monthly Unverified Cost Scenarios (ap-south-1 Estimates)

| Scale | Check-Ins / Mo | Lambda & HTTP API | DynamoDB (`PAY_PER_REQUEST`) | S3 (7-Day TTL) | Transcribe (`hi-IN`, ~$0.024/min*) | Bedrock (Lightweight*, ~$0.0005/chk) | SNS Email & CloudWatch | Estimated Monthly Total* |
|---|---|---|---|---|---|---|---|---|
| **25 synthetic households** *(Hackathon Demo)* | `750` *(or ~150 over 4-day demo)* | `~$0.01` *(Free Tier $0)* | `~$0.01` *(Free Tier $0)* | `< $0.01` | `~$2.70` *(Free Tier covers 60 min/mo = $0 for <=200 clips)* | `~$0.38` | `< $0.05` | **~$0–$3** *(4-day demo < $2)* |
| **100 households** | `3,000` | `~$0.05` | `~$0.05` | `< $0.02` | `~$10.80` *(excl. Free Tier)* | `~$1.50` | `~$0.10` | **~$12.50** |
| **1,000 households** | `30,000` | `~$0.50` | `~$0.45` | `~$0.10` | `~$108.00` | `~$15.00` | `~$0.50` | **~$124.55** |
| **10,000 households** | `300,000` | `~$5.00` | `~$4.50` | `~$0.80` | `~$1,080.00` | `~$150.00` | `~$4.00` | **~$1,244.30** |

*\*Unverified planning estimates. Notice **Amazon Transcribe** dominates 85%+ of cost at scale—enforcing the `30s` max clip cap and preferring Hindi text check-ins keeps costs low.*

---

## 3. Free Tier, $100 Credits & Cost Safeguards
- **Reported $100 Promotional Credits:** Pending live Billing Console verification (Module 4A Step 1). Eligible pay-as-you-go services (Lambda, API Gateway, DynamoDB, S3, Transcribe, Bedrock, Amplify) draw from credits until exhausted or expired.
- **Suggested AWS Budget Alerts:** Monthly budget at **$20** with email triggers at **$5 (25%)**, **$10 (50%)**, and **$20 (100%)** (plus an extra alert at **$50**).
- **Critical Reminder:** Budget alerts **never stop AWS services**. Spend control relies on API Gateway throttling (`10` req/s, `20` burst), `5 MB` / `30s` audio caps, `maxTokens: 400`, 7-day S3/CloudWatch retention, and running `sam delete` after judging if idle.

---

## 4. Scalability & Service Quotas
- **Bottlenecks at 10,000+ households:**
  1. **Transcribe Concurrent Jobs & API Rate Limits:** Default regional concurrent batch jobs (verify exact quota in AWS Service Quotas for `ap-south-1`). At 10k scale, use an SQS buffer between `ApiLambda` and `VoiceProcessorLambda` to smooth bursts.
  2. **Bedrock Tokens/Requests Per Minute (RPM/TPM):** Check `ap-south-1` quotas; throttle retries and prefer lightweight models.
  3. **DynamoDB `ward_id-created_at-index` Hot Partition:** Single-ward bursts handle `~1,000 WCU` per partition easily; shard `ward_id` if a single mega-ward exceeds thousands of writes/second.
  4. **Lambda Account Concurrency:** Default unreserved regional concurrency (typically `1,000`—verify in new accounts, which sometimes start lower like `10`–`50`!).
