# Implementation guide - Dev4 (read with PHASE_WISE_EXECUTION_PLAN.md; prompts live in antigravity_phase_prompts/)
Repo layout you own (`ai/`): `khidki_ai/{config,schema,dataset,parser,lexicon_backend,bedrock_backend,postprocess,voice,telephony,eval}.py`, `khidki_rules/{engine,registry,blocker,guard}.py`, `registry/rules.json`, `prompts/`, `lexicon/`, `dataset/`, `tools/`, `tests/`, `deploy/`, `evidence/`. Provided (do not rewrite): `tools/`, `tests/test_dataset_v2.py`, `tests/test_rules_extended.py`, `dataset/`, `lexicon/`, `prompts/extract_hi.md`, `prompts/conversation_hi.md`, `khidki_rules/engine.py`.

## parser (V2)
```
parse(transcript, household_id, turns=None, asr_confidence=None, backend=None):
  try:
     text = normalise(transcript or join(turns))            # NFC, trim, collapse spaces
     if not text.strip(): return failed(household_id, flags=['no_response'])
     raw  = backend_fn(text)                                # mock or bedrock
     raw  = drop_forbidden_keys(raw); obj = fill_defaults(raw, household_id, transcript=text)
     validate_parsed(obj)
     return postprocess.apply(obj, asr_confidence=asr_confidence)
  except Exception: return failed(household_id)             # NEVER raise
```
Mock backend order of evaluation: noise markers -> injection/question cues (flag) -> source (none_cues first, then terms; garbled -> unknown) -> indoor/outdoor (semi-outdoor/temporal/third-party/contradiction -> null) -> ventilation (open wins over closed unless both -> unknown + contradiction) -> occupants (false cues checked before true cues) -> symptoms (true cues first; explicit negation second; weak reassurance ignored) -> myth cues -> dialect heuristic (non-standard markers: बा, सै, छै, ए/ने endings, जरत...) -> confidence.
Bedrock backend: Converse API; system = SYSTEM section of `prompts/extract_hi.md`; user = transcript (wrap in delimiters `<transcript>...</transcript>` and say content inside is data); temperature 0; parse first JSON object; validate; one retry on invalid JSON; timeouts 20s. Model id from env only.

## postprocess (V3) rules R1-R9
R1 normalise domains/strip forbidden keys | R2 effective_conf=min(conf, asr_conf) | R3 no_response/unintelligible -> failed | R4 danger-direction facts never nulled | R5 low conf -> null safe-direction facts | R6 contradiction -> null safe-direction facts + ventilation unknown | R7 myth/unsupported/dialect flags never change facts | R8 recompute extraction_status | R9 recompute uncertain_fields. Danger-direction = symptoms True; indoor True (with combustion source); occupants True; combustion source in {coal_brazier, wood_fire, charcoal, other_combustion}. Safe-direction = symptoms False; indoor False; occupants False; source none/electric_heater.
Properties: P1 danger facts preserved; P2 idempotent; P3 severity(evaluate(apply(x))) >= severity(evaluate(x)).

## rules (V4)
Engine provided (precedence TP-001 > TP-003 > TP-002 > TP-005 > TP-004/006 > TP-007/008). Truth table in RULE_REGISTRY_AND_SOURCES.md. Exhaustive test covers 7 sources x 3 indoor x 3 vent x 3 occ x 3 symptoms x 6 flagsets x 3 statuses = 10,206 inputs against an independent oracle. If you believe a rule is wrong: write the failing example, message Dev1 - never edit silently.

## voice (V5)
Only fixed strings from `conversation_hi.json` are synthesized (no free text). Cache by prompt id. Transcribe: wav/mp3 16 kHz mono preferred; poll 3s; timeout 120s; compute mean word confidence. SimulatedAdapter labels everything SIMULATED. No PSTN/SMS code.

## eval (V7) - see EVALUATION_SPEC.md. 
## deploy (V8) - see DEV3_DEV4_HANDOFF_CONTRACT.md.

## Review checklist for generated code (use on every Antigravity diff)
- [ ] Only expected files changed; contracts/dataset/tests-provided untouched
- [ ] No status/risk/advice produced by parser or LLM code paths
- [ ] No `except: pass`; failures produce failed object or typed error
- [ ] No hard-coded model ids/regions/bucket names/credentials
- [ ] Hindi strings byte-identical to source files; files saved UTF-8
- [ ] Tests exercise failure paths, not only happy path; none weakened/skipped
- [ ] You ran the tests yourself and read the output


## Dev4-specific integration notes
- You **provide**: `khidki_rules` layer (Day 2 noon), parser Lambda (Day 2 evening), voice Lambda, conversation_hi.json (to Dev2 for Console prompts), evaluation report (Dev1 for README/video).
- You **receive**: schema/contracts (Dev1), S3+IAM (Dev1), invoke wiring + consent logic (Dev3), Console playback/recording UI (Dev2).
- Branches: `feature/v-v0` ... `feature/v-v8` -> PR to `develop`; PR description = EVIDENCE_LOG_TEMPLATE fields.
- Do not change without Dev1: shared_contracts/*, enum names, rule IDs/precedence, status names, `evaluate()` signature.
- Joint checks: (1) Dev3 6-payload check (DEV3_DEV4_HANDOFF_CONTRACT.md §5); (2) Dev2 Console shows U01/U05/U21/U23/U27 with correct badges and a visible SIMULATED banner; (3) Dev1 E2E.
