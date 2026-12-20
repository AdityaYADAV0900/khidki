# Testing and validation - Developer 3 - Backend, Database & Serverless (AWS) Engineer
pytest+moto: household CRUD, masked phone, state machine 409s, invalid parser JSON -> UNKNOWN, consent=false -> no notification, idempotent outbox, 401/403, pagination.

## Per-phase tests
- **B0**: `sam local start-api` + curl health -> 200 -> PASS if: Health 200 locally and deployed
- **B1**: pytest + moto -> PASS if: Contract examples pass validation; masked phone
- **B2**: pytest state transitions -> PASS if: Illegal transitions rejected 409
- **B3**: pytest with mock parser: U01,U05,U23,U27 -> PASS if: 31 gold cases through API give expected statuses
- **B4**: pytest; SNS email to team-owned address only -> PASS if: No contact when consent false; no duplicate sends
- **B5**: API tests; frontend smoke -> PASS if: Matches contract examples byte-for-key
- **B6**: `pytest -q` all green; smoke script -> PASS if: All P0 API tests pass

## Evidence to keep
Terminal output/screenshot per phase committed to `evidence/<phase>.txt` or PR description.