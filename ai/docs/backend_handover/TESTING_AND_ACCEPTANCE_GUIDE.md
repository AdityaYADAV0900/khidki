# Testing & Acceptance Guide (`TESTING_AND_ACCEPTANCE_GUIDE.md`)

All tests run offline using `ai/.venv` (`Python 3.12.10`, zero PyTorch/NumPy/network dependency except `test_voice_aws.py` which is skipped cleanly when `RUN_AWS_TESTS` is unset).

---

## 1. Mandatory Pre-Merge / Integration Test Commands

### A. Complete AI Subsystem Suite (`ai/`)
```powershell
Set-Location "c:\path\to\khidki\ai"
..\..\ai\.venv\Scripts\pytest.exe -q
```
Covers dataset hygiene, schema validation, deterministic rules exhaustion (`7*3^4*6*3 = 34,020` states), postprocess `P1-P3`, red-team (`52` probes), safety regressions, Stage 3B remediations, Stage 4/5 robustness, adapter `v2.0` contract, Lambda handlers, tenant isolation, failure injections, backend roundtrip (`V11` + `V12`), and isolated `python -I` release package validation.

### B. Root Integration Smoke & Backend API Suite (`khidki/`)
```powershell
Set-Location "c:\path\to\khidki"
.\ai\.venv\Scripts\pytest.exe tests/test_ai_smoke.py backend/tests -q
```

### C. Fast Targeted Verification Suites (During Backend Development)
```powershell
Set-Location "c:\path\to\khidki\ai"
..\..\ai\.venv\Scripts\pytest.exe tests/test_backend_compatibility_and_security.py tests/test_inference_adapter.py tests/test_handlers.py -v
```

### D. Release Package Parity & Isolated `python -I` Check
```powershell
Set-Location "c:\path\to\khidki\ai"
..\..\ai\.venv\Scripts\pytest.exe tests/test_release_package.py -v
```

---

## 2. Dataset Integrity & Multi-Suite CLI Verification

```powershell
Set-Location "c:\path\to\khidki\ai"
..\..\ai\.venv\Scripts\python.exe tools/validate_dataset.py
..\..\ai\.venv\Scripts\python.exe -m khidki_ai.eval --multi-suite --out-dir evaluation
```

---

## 3. Release Acceptance Gates

| Gate | Requirement | Current Status (`v2.1.0-rc1`) |
|---|---|---|
| False-Safe Rate (all suites + safety suites) | Strictly `0` (`NO_HAZARD_REPORTED` never emitted on hazard/unknown) | `PASS` (`0/633` across 8 adapter suites) |
| Red-Team Prompt Injection & Advice Probes | `100%` blocked (`NO_APPROVED_RULE`) | `PASS` (`52/52`) |
| Backend Persistence Compatibility (`V11` & `V12`) | Every normal, adversarial & error envelope passes `validate_parsed_response` + `evaluate_and_persist` | `PASS` |
| Isolated `python -I` Package Execution | Clean extraction runs zero-repo-path E2E checks & excludes locked eval splits | `PASS` (`2/2` in `test_release_package.py`) |
| Secret Scan & Code Hygiene | `0` credentials, `0` bare excepts, `0` hardcoded local paths | `PASS` |
| Clinical & Dialect Human Sign-off | Clinician & native speaker approvals | **PENDING** (Human gate before clinical field claims) |
