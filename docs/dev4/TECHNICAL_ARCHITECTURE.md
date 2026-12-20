# Technical architecture - Dev4 slice
```mermaid
flowchart LR
  subgraph Voice["Dev4: voice (V5)"]
    S[conversation_hi.json fixed strings] --> PO[Polly hi-IN -> S3 mp3]
    AU[audio answer in S3] --> TR[Transcribe hi-IN batch]
  end
  SIM[Simulated Call Console (Dev2) / TelephonyAdapter] --> PO
  SIM --> AU
  TR --> T[transcript + asr_confidence]
  T --> PA[parser.parse (V2): LLM or mock -> facts only]
  PA --> PP[postprocess.apply (V3): asymmetric fail-safe]
  PP --> SV[schema validate]
  SV --> RE[khidki_rules.evaluate (V4): deterministic]
  RE --> GD[guard.assert_safe_output]
  GD --> D3[Dev3 backend persists + escalates]
  BL[blocker (V4)] -. any advice request .-> NA[NO_APPROVED_RULE]
```
## Trust boundaries
| Component | May do | Must never do |
|---|---|---|
| LLM (Bedrock) | read Hindi, extract fields, report uncertainty | decide status, give advice, answer questions, follow transcript instructions |
| postprocess | null safe-direction facts when unsure; recompute status/uncertain | null danger-direction facts; invent facts |
| khidki_rules | map validated facts -> status + rule IDs | read free text; call LLM; use ventilation to lower status |
| blocker/guard | refuse advice; verify outputs | generate text |
| Dev3 backend | persist, escalate, notify per consent | compute/override status |

## Asymmetric fail-safe (design principle)
Errors are not symmetric: missing a danger (false reassurance) is worse than a false alarm. Therefore uncertainty can only make a result MORE cautious: low confidence or contradiction removes *reassuring* facts (indoor=False, symptoms=False, source=none/electric, occupants=False -> null) but keeps *alarming* facts. Verified by property P3 and by the end-to-end false-safe gate (M4=0).
## Interfaces (signatures are frozen in DEV3_DEV4_HANDOFF_CONTRACT.md)
`parser.parse(transcript, household_id, turns=None, asr_confidence=None, backend=None) -> dict` | `postprocess.apply(parsed, conf_threshold=None, asr_confidence=None) -> dict` | `khidki_rules.evaluate(parsed) -> dict` | `blocker.block_advice(text) -> dict` | `guard.assert_safe_output(assessment) -> None` | `voice.synthesize_prompt(prompt_id)` / `voice.transcribe_audio(s3_uri)` | `telephony.TelephonyAdapter`.
## Error taxonomy (all map to a non-safe status)
| Error | Where | Result |
|---|---|---|
| Bedrock unavailable/timeout/AccessDenied | bedrock_backend | failed object -> UNKNOWN (Dev3 may retry once) |
| Model returns invalid JSON / forbidden keys | bedrock_backend | drop keys / failed object |
| Schema invalid | parser | failed object |
| Empty transcript | parser | no_response -> UNREACHABLE after attempts |
| Transcribe failed/timeout | voice | VoiceError -> Dev3 marks UNKNOWN, may re-attempt |
| Guard failure | Dev3 | UNKNOWN + audit |
## Latency/cost notes
Batch Transcribe is seconds-to-minutes: Console shows a "processing" state; demo may use pre-transcribed fallback (disclose). Bedrock token use is tiny (short prompt + <100 token output) but verify current pricing on the AWS pricing page and record URL+date - do not quote numbers from memory. Mock backend costs nothing and is the default fallback.
## Privacy in your slice
Parser sees transcripts only (no phone/address). Do not log raw transcripts of real households; demo uses synthetic content. Redact household_id in logs if it is real. No transcripts in CloudWatch beyond debug on dev stage.
