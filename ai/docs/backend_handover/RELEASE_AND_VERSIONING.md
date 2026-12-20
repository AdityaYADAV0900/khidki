# Release & Versioning (`RELEASE_AND_VERSIONING.md`)

---

## 1. Artifact & Package Inventory

| Release Tag / File | Path | SHA-256 | Size | Status |
|---|---|---|---:|---|
| **`v2.1.0-rc1` (Current RC)** | `ai/dist/khidki_ai_layer_v2_1_rc.zip` | `2a6811b60540fb5f15444e427047a4307e6c7cceb629b25adec6bf283b8c84c9` | `19,457,294` B (`18.56 MB`) | **Active Backend Handover RC** (`excludes_locked_eval_splits=true`, `includes_experimental_v12=false`) |
| **`v2.1.0-rc1` Manifest** | `ai/dist/khidki_ai_layer_v2_1_rc.manifest.json` | Recorded in manifest (`entry_count=59`, uncompressed `67,736,221` B) | — | Canonical file SHA-256 table |
| **Rules Layer (`v1.0.0`)** | `ai/dist/khidki_rules_layer.zip` | `3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a` | `5,520` B | **Frozen Rules Layer** |
| **Phase 10 Step 6 RC** | `ai/dist/khidki_ai_layer_phase10_step6.zip` | `d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5` | `19,432,610` B | **Frozen Historical Reference** |
| **Phase 9 AI Layer** | `ai/dist/khidki_ai_layer.zip` | `7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545` | `19,425,127` B | **Frozen Historical Reference** |

---

## 2. Rebuilding `v2.1.0-rc1` Non-Destructively

Run inside `ai/`:
```powershell
..\..\ai\.venv\Scripts\python.exe deploy/build_layer.py --rc
```
This rebuilds ONLY `ai/dist/khidki_ai_layer_v2_1_rc.zip` and `ai/dist/khidki_ai_layer_v2_1_rc.manifest.json`, filters `python/dataset/utterances.json` inside the ZIP to `split="tune"` (`349` rows), omits locked evaluation suites/experimental weights/caches/secrets, and leaves all frozen Phase 9 and Phase 10 archives untouched.

---

## 3. Contract & Model Versioning Compatibility Policy

- `contract_version`: `"2.0"` — backward-compatible extensions add optional top-level keys (such as `confidence_provenance`) without changing `structured_extraction` (`ParsedResponse v1.0`).
- `model_version`: Preserved per envelope (`"khidki-dl-v11-contextual"` default; `"khidki-dl-v12-experimental"` opt-in; `"fallback-rules-only"` on model load failure) so backend audit logs track exact model provenance per assessment.
- **SAM Template Sync Note:** `ai/deploy/snippet.yaml:42` currently references `../ai/dist/khidki_ai_layer.zip` — update to `khidki_ai_layer_v2_1_rc.zip` during coordinated infra promotion.
