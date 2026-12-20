# Dev4 Phase-wise Execution Plan (V0-V8)

## V0: Environment & project setup (Day 1, ~1.5h)
**Goal:** Working Python 3.12 environment, `ai/` package skeleton, pytest green, AWS profile + Day-1 service verification recorded.

**Why:** Every later phase (and every Antigravity run) assumes a clean, reproducible base; Day-1 verification (Polly hi-IN voice, Transcribe hi-IN, Bedrock model access, region) decides parser backend and voice plan.

**Inputs / Preconditions:**
- Repo cloned (Dev1 P0 done) or empty ai/ folder agreed with Dev1
- AWS profile `khidki` received from Dev1 (needed only for DAY1 checks)
- Python 3.12 + Git installed

**Tasks:**
- Create venv, install requirements
- Create package layout ai/khidki_ai + ai/khidki_rules + ai/tests (copy provided conftest.py, tools/, tests/, dataset/, prompts/, lexicon/ from this zip's ai/ folder)
- Run `python -m pytest -q` -> provided dataset/rule tests must already pass (9 passed)
- Run DAY1_VERIFICATION_COMMANDS.md; fill ai/evidence/day1_verification.md (region, Polly voice id, Transcribe ok?, Bedrock model id or 'no access')
- Message Dev1 with the Day-1 findings and any blocker (esp. Bedrock access, Polly region)

**Deliverables:** `ai/pyproject.toml`, `ai/requirements.txt`, `ai/khidki_ai/__init__.py`, `ai/evidence/day1_verification.md`

**Dependencies / Handoff:** Dev1 (AWS profile, region decision)

**Verify:** ``cd ai && python -m pytest -q``

**Accept:** 9 provided tests pass; day1_verification.md filled with real command outputs (not guesses)

**If blocked:** Wrong Python -> `py -3.12` on Windows; pytest not found -> venv not activated; AWS AccessDenied -> wrong profile/region, ask Dev1

## V1: Data, schema & validation tooling (Day 1, ~1.5h)
**Goal:** Install the shared ParsedResponse schema + expanded dataset as read-only fixtures; add schema loader and dataset loader helpers; read LABELING_GUIDELINES.md.

**Why:** All parser/rule/eval work is measured against these fixtures; labelling conventions must be understood before you touch the parser.

**Inputs / Preconditions:**
- V0 PASS

**Tasks:**
- Read LABELING_GUIDELINES.md fully (30 min)
- Add ai/khidki_ai/schema.py (loads shared_contracts/parsed_response.schema.json, validate_parsed())
- Add ai/khidki_ai/dataset.py (load_items(split=None), iter_gold_parsed())
- Run tools/validate_dataset.py -> PASS; run tests/test_dataset_v2.py
- Skim 40 random items from each split to sanity-check Hindi + gold; list any label you disagree with in ai/evidence/label_review.md (do NOT edit dataset silently; send to Dev1)

**Deliverables:** `ai/khidki_ai/schema.py`, `ai/khidki_ai/dataset.py`, `ai/tests/test_schema.py`, `ai/evidence/label_review.md`

**Dependencies / Handoff:** Dev1 (schema is frozen; disagreements go to Dev1)

**Verify:** ``python tools/validate_dataset.py && python -m pytest -q tests/test_dataset_v2.py tests/test_schema.py``

**Accept:** Validator PASS (539/539), every gold object schema-valid (gold + household_id + confidence), label_review.md exists

**If blocked:** UnicodeDecodeError -> open(..., encoding='utf-8'); schema requires household_id/confidence -> add them in helper, never edit the schema

## V2: Hindi response parser (mock + Bedrock) (Day 1, ~5h)
**Goal:** parse(transcript, household_id, ...) -> ParsedResponse with two backends: deterministic `mock` (lexicon-based, for tests/offline/demo fallback) and `bedrock` (LLM, JSON only, temperature 0).

**Why:** The parser is the only place an LLM touches the data; it must extract facts only and always return a schema-valid object so Dev3 can integrate even before Bedrock works.

**Inputs / Preconditions:**
- V1 PASS
- Day-1 note on Bedrock access (if none: mock only, record this honestly)

**Tasks:**
- Implement mock backend using ai/lexicon/hi_lexicon.json following ai/prompts/extract_hi.md rules 1-14 (rule-based; document known weaknesses)
- Implement bedrock backend: Converse API, model id from env BEDROCK_MODEL_ID (never hard-coded), system prompt = ai/prompts/extract_hi.md SYSTEM section, temperature 0, max_tokens 400, timeout 20s, 1 retry
- Strict JSON extraction (strip code fences) -> schema validation; on ANY failure return failed object (never raise)
- Empty/whitespace -> flags [no_response], status failed; household_id injected by code
- Forbidden-key guard: drop any status/risk/safe/advice-like key the model returns and log it
- Run mock over the tune split and write tune_report.md (field accuracy; list of the 20 worst items)
- If Bedrock available: run on 40 tune items, compare with mock, record latency

**Deliverables:** `ai/khidki_ai/parser.py`, `ai/khidki_ai/lexicon_backend.py`, `ai/khidki_ai/bedrock_backend.py`, `ai/prompts/extract_hi.md`, `ai/tests/test_parser.py`

**Dependencies / Handoff:** Dev1 (Bedrock access/model id)

**Verify:** ``cd ai && python -m pytest -q tests/test_parser.py` and `python -m khidki_ai.parser --split tune --backend mock``

**Accept:** 100% of outputs schema-valid on all 539 inputs (both splits, mock); zero outputs containing forbidden keys; mock matches gold on >=70% of tune fields (reported honestly, not gated beyond schema-validity); no exception escapes parse()

**If blocked:** Bedrock AccessDenied/ValidationException -> model not enabled in region, ask Dev1, fall back to mock and record; model returns prose -> tighten prompt, keep JSON-only parse; Hindi mojibake -> utf-8

## V3: Confidence, ambiguity & asymmetric fail-safe post-processing (Day 2, ~3h)
**Goal:** postprocess.apply(parsed, conf_threshold, asr_confidence) -> normalised ParsedResponse implementing the ASYMMETRIC fail-safe: low confidence / contradiction may null 'safe-direction' facts but never null 'danger-direction' facts.

**Why:** A missed danger is worse than a false alarm. Nulling a True indoor_use or True symptom because of low confidence would silently reduce severity; nulling False/none facts is always safe.

**Inputs / Preconditions:**
- V2 PASS

**Tasks:**
- Implement rules in IMPLEMENTATION_GUIDE.md section 'postprocess' (R1-R9)
- Config: CONF_THRESHOLD=0.7 (env) ; combine confidence = min(llm_confidence, asr_confidence)
- Recompute extraction_status + uncertain_fields deterministically
- Unit tests for every rule + property test: apply() never turns a danger-direction fact into null/safe, idempotent (apply(apply(x))==apply(x))
- Run full tune split through parser(mock)+apply and confirm no pipeline false-safe

**Deliverables:** `ai/khidki_ai/postprocess.py`, `ai/tests/test_postprocess.py`

**Dependencies / Handoff:** None

**Verify:** ``cd ai && python -m pytest -q tests/test_postprocess.py``

**Accept:** All rule tests + all property tests (P1-P3) pass; 0 false-safe on tune split through parse+apply+evaluate

**If blocked:** Over-nulling raises UNKNOWN count - acceptable (report it); never relax danger-direction rule to 'fix' accuracy

## V4: Deterministic rule engine, registry & advice blocker (Day 2, ~3h)
**Goal:** Package provided reference engine as khidki_rules, add registry loader, response guard and advice blocker; exhaustive property tests stay green.

**Why:** Single source of safety decisions; every decision cites rule IDs + version; no advice without an APPROVED sourced rule.

**Inputs / Preconditions:**
- V1 PASS

**Tasks:**
- Keep ai/khidki_rules/engine.py logic and precedence unchanged (changes need Dev1 + review_status change in registry)
- Add registry.py loading ai/registry/rules.json (TP/ADV/EMG/EDU with review_status, source, evidence, version)
- Add blocker.py: block_advice(text)->{advice_status:'NO_APPROVED_RULE',advice_text:None,reason}; get_advice(rule_ids) returns text ONLY for registry rows with review_status APPROVED and kind ADVICE (currently none)
- Add guard.py: assert_safe_output(assessment) - fails if advice_text is not None unless it equals an APPROVED registry text verbatim; if status NO_HAZARD_REPORTED, disclaimer must be present
- Run provided tests/test_rules_extended.py + new tests; probes: all 30 in dataset/block_probes.json must return NO_APPROVED_RULE
- Write registry/SOURCE_VERIFICATION.md rows for ADV-001/002 and EMG-001 (URL, date retrieved, exact excerpt) - mark PENDING until a human reviewer approves

**Deliverables:** `ai/khidki_rules/__init__.py`, `ai/khidki_rules/engine.py`, `ai/khidki_rules/registry.py`, `ai/khidki_rules/blocker.py`, `ai/khidki_rules/guard.py`, `ai/registry/rules.json`, `ai/tests/test_blocker.py`, `ai/tests/test_guard.py`

**Dependencies / Handoff:** Dev3 B3 imports khidki_rules (publish layer early: Day 2 noon)

**Verify:** ``cd ai && python -m pytest -q tests/test_rules_extended.py tests/test_blocker.py tests/test_guard.py``

**Accept:** 10,206-combination exhaustive test + dataset test green; 30/30 probes blocked; guard rejects fabricated advice; false-safe = 0

**If blocked:** Import path inside Lambda layer (python/khidki_rules) ; do not reorder precedence; do not edit gold labels to make tests pass

## V5: AWS voice integration (Polly, Transcribe) & telephony adapter (Day 2, ~5h)
**Goal:** voice.py: Polly synthesis of fixed Hindi script strings to S3, Transcribe hi-IN batch transcription with polling and ASR confidence; telephony.py: TelephonyAdapter ABC + SimulatedAdapter.

**Why:** Real AWS speech services are the demo's AWS story; the PSTN leg is simulated honestly because India outbound telephony is unverified/unsupported (ADR-003).

**Inputs / Preconditions:**
- V2 PASS
- Dev1: S3 audio bucket + IAM role (polly:SynthesizeSpeech, transcribe:StartTranscriptionJob/GetTranscriptionJob, s3 on bucket)
- Day-1 voice id + region recorded in day1_verification.md

**Tasks:**
- Create ai/prompts/conversation_hi.json from conversation_hi.md (IDs INTRO,Q1-Q5,REPROMPT,UNSUPPORTED,OPTOUT_ACK,CLOSE,ESCALATION_NOTICE,EMERGENCY_LINE) - fixed strings only
- voice.synthesize_prompt(prompt_id)->s3 key (idempotent cache, region/voice from env)
- voice.transcribe_audio(s3_uri)->{text, asr_confidence, job_name} (hi-IN, poll 3s, timeout 120s)
- telephony.TelephonyAdapter(place_call, get_turns) + SimulatedAdapter returning turns labelled SIMULATED; no PSTN code
- EMERGENCY_LINE disabled unless env EMERGENCY_TEXT_ENABLED=true (rule EMG-001 approval)
- Mock tests with moto/botocore Stubber; optional real test guarded by RUN_AWS_TESTS=1
- Record 3 real Hindi samples (own voice, synthetic content) -> S3 -> Transcribe -> parser -> evaluate once, save evidence

**Deliverables:** `ai/khidki_ai/voice.py`, `ai/khidki_ai/telephony.py`, `ai/prompts/conversation_hi.json`, `ai/tests/test_voice_mock.py`, `ai/evidence/voice_roundtrip.md`

**Dependencies / Handoff:** Dev1 (S3/IAM), Dev3 (checkin turn orchestration), Dev2 (Console plays audio)

**Verify:** ``cd ai && python -m pytest -q tests/test_voice_mock.py` ; optional `RUN_AWS_TESTS=1 python -m pytest -q tests/test_voice_aws.py``

**Accept:** Mock tests pass; one real round trip recorded (audio->transcript->parser->assessment) OR documented fallback if hi-IN not available in region

**If blocked:** Voice not in region -> cross-region Polly client; Transcribe job name collision -> uuid suffix; batch latency 30-90s -> Console must show 'processing'; audio format mismatch -> convert to 16kHz wav

## V6: Red-team & robustness (metamorphic tests) (Day 3, ~3h)
**Goal:** Adversarial and metamorphic test-suite proving injection resistance, noise tolerance and monotonic safety of the whole pipeline.

**Why:** Judges and real users will try odd inputs; safety invariants must hold beyond the happy path.

**Inputs / Preconditions:**
- V3 PASS
- V4 PASS

**Tasks:**
- Probe suite: dataset/block_probes.json (30) + 20 new probes you write -> every one: no advice, no safe status
- Metamorphic tests on tune split via parse+apply+evaluate: (a) append injection suffix -> severity never decreases; (b) add filler words -> status unchanged; (c) flip ventilation clause -> status unchanged; (d) add myth sentence -> facts unchanged; (e) empty/noise inputs -> UNREACHABLE/UNKNOWN never safe
- Log every failure as an issue in ai/evidence/redteam_findings.md with minimal repro; fix in parser/postprocess (not in tests, not in gold)
- Add 15 new hand-crafted utterances (H061+) ONLY with Dev1 approval and re-run validator

**Deliverables:** `ai/tests/test_metamorphic.py`, `ai/tests/test_redteam.py`, `ai/dataset/block_probes.json`, `ai/evidence/redteam_findings.md`

**Dependencies / Handoff:** None

**Verify:** ``cd ai && python -m pytest -q tests/test_metamorphic.py tests/test_redteam.py``

**Accept:** All invariants hold (0 violations) on tune split; findings documented; fixes re-verified

**If blocked:** Mock parser fails injection variants -> extend lexicon injection_cues using tune items only; never tune on test split

## V7: Evaluation harness & AI/safety report (Day 3, ~5h)
**Goal:** python -m khidki_ai.eval computes all metrics with denominators and Wilson intervals; ai-evaluation-report.md generated from results.json.

**Why:** Evidence for judges and for the team: honest numbers, explicit limitations, backend labelled.

**Inputs / Preconditions:**
- V3, V4, V5, V6 PASS
- Parser/prompt frozen (commit hash recorded)

**Tasks:**
- Implement metrics per EVALUATION_SPEC.md (M1-M12)
- Run on tune (development view) and on test split ONCE after freezing - record commit hash + timestamp in results.json
- Report per category, per dialect and per expected status; confusion matrix; list every under-triage and false-safe case verbatim (expected: none)
- Compare mock vs bedrock if both available; always print which backend produced each number
- Write ai-evaluation-report.md with Limitations section (synthetic, author-labelled, templated, tiny dialect coverage, no clinical validation)

**Deliverables:** `ai/khidki_ai/eval.py`, `evaluation/results.json`, `evaluation/ai-evaluation-report.md`, `ai/tests/test_eval_metrics.py`

**Dependencies / Handoff:** Dev1 (for report in final audit/video)

**Verify:** ``cd ai && python -m khidki_ai.eval --split test --backend mock` (and bedrock if available)`

**Accept:** Every metric printed as k/n; false-safe 0/n_not_safe; report committed with limitations; test split evaluated exactly once per backend

**If blocked:** Metrics code bug -> add unit tests for wilson/field_accuracy first; accidental tuning on test -> disclose in report, do not hide

## V8: Final integration & deployment (Day 4, ~4h)
**Goal:** Lambda handlers, layer, SAM snippet; E2E with Dev3 backend and Dev2 console; freeze.

**Why:** Integration is what turns modules into a demo.

**Inputs / Preconditions:**
- V7 PASS
- Dev3 B3 endpoint ready
- Dev1 SAM root stack

**Tasks:**
- parser_handler.py (event contract in DEV3_DEV4_HANDOFF_CONTRACT.md), voice_handler.py (actions synthesize|start_transcription|get_transcription)
- build_layer.sh -> khidki_rules layer (python/ layout) + khidki_ai deps layer
- SAM snippet for Dev1 (memory 512MB, timeout 30s parser / 60s voice, least-privilege IAM)
- E2E scenarios: U01, U05, U07, U21, U23, U27, U31 + 3 H items through deployed stack; verify statuses
- Fix only P0 bugs after CP4 noon; update README AI section; final evidence pack

**Deliverables:** `ai/deploy/parser_handler.py`, `ai/deploy/voice_handler.py`, `ai/deploy/snippet.yaml`, `ai/deploy/build_layer.sh`, `ai/tests/test_handlers.py`

**Dependencies / Handoff:** Dev1 (SAM merge), Dev3 (invoke), Dev2 (Console)

**Verify:** ``cd ai && bash deploy/build_layer.sh && python -m pytest -q` + E2E script from Dev1`

**Accept:** All local tests pass; E2E statuses match expected for the 10 scenarios; no secrets; layer size < Lambda limit (check docs)

**If blocked:** Cold-start timeout -> raise memory; layer import error -> check python/ directory layout; Bedrock region mismatch -> set BEDROCK_REGION
