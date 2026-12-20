# START HERE - Developer 4: AI/ML, Hindi Voice & Safety Engineer
You own the part of Khidki that must never be wrong in the dangerous direction: **turning a Hindi answer into facts, and facts into a status via deterministic rules**. The LLM only extracts; rules decide; unknown is never safe.

## What is in this ZIP (read in this order)
1. `PROJECT_OVERVIEW.md` (10 min) -> `ROLE_AND_RESPONSIBILITIES.md` -> `TECHNICAL_ARCHITECTURE.md` (your pipeline + trust boundaries)
2. `LABELING_GUIDELINES.md` (**30 min, mandatory** - defines what each field means)
3. `PHASE_WISE_EXECUTION_PLAN.md` + `DEV4_DAILY_PLAN.md` (9 phases V0-V8 over 4 days)
4. `ENVIRONMENT_SETUP.md` -> `DAY1_VERIFICATION_COMMANDS.md` (do this first on Day 1; tells us Bedrock/Polly/Transcribe reality)
5. `ANTIGRAVITY_EXECUTION_MANUAL.md` (human steps before/after every prompt) + `antigravity_phase_prompts/`
6. `IMPLEMENTATION_GUIDE.md`, `EVALUATION_SPEC.md`, `RULE_REGISTRY_AND_SOURCES.md`, `DEV3_DEV4_HANDOFF_CONTRACT.md`, `TESTING_AND_VALIDATION.md`
7. `QUESTIONS_FOR_TEAM_LEAD.md` (send on Day 1), `TROUBLESHOOTING.md`, `COMPLETION_CHECKLIST.md`, `DELIVERABLES.md`

## Ready-made assets inside `ai/` (copy this folder into the repo as `ai/`)
| Path | What | Status |
|---|---|---|
| `ai/dataset/utterances.json` (+`.csv`) | **806 labelled Hindi utterances**, tune/test split | provided, read-only |
| `ai/dataset/block_probes.json` | 52 unsupported-advice / red-team probes | provided (V6 appends) |
| `ai/tools/validate_dataset.py`, `metrics.py` | validator with independent oracle; Wilson CI & metrics helpers | provided |
| `ai/tests/test_dataset_v2.py`, `test_rules_extended.py` | exhaustive rule-engine + dataset tests (10,206 combos) | provided, must stay green |
| `ai/khidki_rules/` | reference deterministic engine | provided (V4 extends) |
| `ai/prompts/extract_hi.md` | parser system prompt draft + few-shot | provided (tune on tune split) |
| `ai/prompts/conversation_hi.md` | Hindi call script (fixed strings) | provided; needs native review |
| `ai/lexicon/hi_lexicon.json` | keyword lexicon for mock parser | provided |

## First 60 minutes
1. Create the venv, copy `ai/`, run `cd ai && python -m pytest -q` -> expect **9 passed**. 2. Run `python tools/validate_dataset.py` -> PASS. 3. Do `DAY1_VERIFICATION_COMMANDS.md`. 4. Send `QUESTIONS_FOR_TEAM_LEAD.md` to Dev1. 5. Start phase V1.

## Golden rules
- Never let the LLM (or your code around it) decide safe/unsafe or give advice. Never convert unknown into safe. An open window never lowers status.
- Never tune on `split="test"`. Never edit gold labels, contracts, or provided tests to make something pass.
- Never trust generated code: read the diff, run the tests, capture evidence, then commit.
- This is a SIMULATED call demo: say so everywhere. Khidki does not detect CO, diagnose, or guarantee safety.
- Out of time? Priority: V2 mock parser > V4 rules/blocker > V3 postprocess > V5 mock voice > V7 eval > Bedrock/real voice.
