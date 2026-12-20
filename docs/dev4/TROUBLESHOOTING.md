# Troubleshooting - Dev4
| Phase | Symptom / cause -> fix |
|---|---|
| V0 | Wrong Python -> `py -3.12` on Windows; pytest not found -> venv not activated; AWS AccessDenied -> wrong profile/region, ask Dev1 |
| V1 | UnicodeDecodeError -> open(..., encoding='utf-8'); schema requires household_id/confidence -> add them in helper, never edit the schema |
| V2 | Bedrock AccessDenied/ValidationException -> model not enabled in region, ask Dev1, fall back to mock and record; model returns prose -> tighten prompt, keep JSON-only parse; Hindi mojibake -> utf-8 |
| V3 | Over-nulling raises UNKNOWN count - acceptable (report it); never relax danger-direction rule to 'fix' accuracy |
| V4 | Import path inside Lambda layer (python/khidki_rules) ; do not reorder precedence; do not edit gold labels to make tests pass |
| V5 | Voice not in region -> cross-region Polly client; Transcribe job name collision -> uuid suffix; batch latency 30-90s -> Console must show 'processing'; audio format mismatch -> convert to 16kHz wav |
| V6 | Mock parser fails injection variants -> extend lexicon injection_cues using tune items only; never tune on test split |
| V7 | Metrics code bug -> add unit tests for wilson/field_accuracy first; accidental tuning on test -> disclose in report, do not hide |
| V8 | Cold-start timeout -> raise memory; layer import error -> check python/ directory layout; Bedrock region mismatch -> set BEDROCK_REGION |
| any | Hindi shows as ??? / mojibake -> save files UTF-8; `open(..., encoding='utf-8')`; Windows console: `chcp 65001` and `set PYTHONUTF8=1` |
| any | Antigravity edits files outside the list -> `git checkout -- <file>`; re-prompt "Revert changes outside expected files; report conflict" |
| any | Antigravity weakens/deletes a test -> reject the diff; tests are the contract |
| any | Antigravity "fixes" gold labels or dataset -> reject; label disagreement goes to Dev1 via evidence/label_review.md |
| any | Tests pass locally, fail in layer -> check import path `python/khidki_rules`; Python 3.12 runtime; no compiled deps |
| V2 | Model keeps adding explanation text -> keep JSON-only; parse first `{...}`; lower temperature 0; shorten few-shot |
| V2 | Mock accuracy low on dialect -> extend lexicon from TUNE misses only |
| V3 | NO_HAZARD count drops sharply -> expected (more UNKNOWN); report it, do not relax danger-direction rule |
| V4 | Exhaustive test fails after your edit -> you changed precedence/logic; revert, ask Dev1 |
| V5 | Transcribe returns empty text -> audio too quiet/format; convert to 16 kHz mono wav; retry |
| V5 | Polly rejects text -> check voice/engine/language compatibility from Day-1 describe-voices |
| V7 | Numbers differ between runs -> bedrock nondeterminism; record n runs; mock is deterministic |
| any | Contract mismatch -> do NOT patch locally; message Dev1 with the failing JSON |
| any | Out of time -> priority order: V2 mock > V4 > V3 > V5 voice mock > V7 mock eval > bedrock > V6 extras |
