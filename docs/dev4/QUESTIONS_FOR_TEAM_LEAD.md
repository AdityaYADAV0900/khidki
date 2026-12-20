# Questions to settle with Dev1 (send on Day 1 morning; do not block on answers longer than 1h - use the stated default)
| # | Question | Default if no answer | Needed by |
|---|---|---|---|
| 1 | Which AWS region is primary and is Bedrock enabled there? Which model id may we call? | mock backend, record honestly | V2 |
| 2 | Name of S3 audio bucket + IAM role/profile for Polly/Transcribe? | create nothing; mock voice tests only | V5 |
| 3 | Is the contract freeze (v1.0) done? Any change to schema enums? | assume v1.0 | V1 |
| 4 | Who reviews Hindi script + dialect labels (native speaker)? | note as unreviewed in report | V5/V7 |
| 5 | Who can act as clinician/local-official reviewer for TP rules and ADV/EMG approval? | rules stay PENDING; no advice text | V4 |
| 6 | Demo plan: which scenarios are live vs pre-recorded? | live simulated call with Polly + pre-recorded transcript fallback | V8 |
| 7 | CONF_THRESHOLD default 0.7 ok? | 0.7 | V3 |
| 8 | Do we show parser confidence in the dashboard (Dev2)? | not shown | V8 |
