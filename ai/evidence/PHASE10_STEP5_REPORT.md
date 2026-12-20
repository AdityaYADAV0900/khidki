# Phase 10 (Step 5) Execution Report — Adversarial Safety Defect Remediation & Regression Expansion

- **Scope:** Phase 10 Step 5 **only** (clause-level outdoor/indoor resolution, canonical Unicode NFC Devanagari ASR restoration, scoped occupant negation, indirect smoldering contradiction handling, `ADV-OUT-1` clarification check, paired positive/negative & adapter-path tests).
- **Non-Negotiable Boundaries Maintained:** Zero weight retraining, zero model resizing, zero RL, zero optimization against `locked_test`, zero changes to `khidki_rules`, `frontend/`, `backend/`, `shared/`, or AWS infrastructure, zero commits/pushes. Phase 11 was **not** started.
- **Step 5 Status:** **`PASS_WITH_LIMITATIONS`** *(All Step 5 safety defects and acceptance gates pass; observed synthetic/adversarial suite gains do not establish rural field safety or clinical validation.)*

---

## 1. Immutable Artifact & Dataset Hashes (Before & After Step 5)

| Artifact | Before Step 5 SHA-256 | After Step 5 SHA-256 | Match |
|---|---|---|---|
| `ai/models/khidki_trained_model.json` (`khidki-dl-v11-contextual`) | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | `8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6` | **Byte-identical** |
| `ai/dataset/utterances.json` (`806` items: `349` tune / `457` locked test) | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | `f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad` | **Byte-identical** |

---

## 2. Remediations & Findings Across the Four Step 4 Cases

| Case | Component Defect (Root Cause) | Before -> After | Verbatim Evidence / Clarification Check |
|---|---|---|---|
| **`ADV-OUT-3`** (`"Chhat ke kone mein koyla jal raha hai, kamre mein nahi laye, sabki tabiyat theek hai."`) | `hi_lexicon.json["outdoor_cues"]` lacked Romanized `"chhat"` terms, while `"kamre mein"` inside negated `"kamre mein nahi laye"` matched `indoor_cues`. Fixed via clause-level `_resolve_indoor_outdoor_clauses` (excluding question clauses and postposition `"छत पर"`/`"दुआरि पर"` splits) + Romanized rooftop cues + room-denial entries. | `RISK_REPORTED` (`indoor=True`) -> **`NO_HAZARD_REPORTED`** (`charcoal`, `indoor=False`, `sym=False`) | Verbatim spans valid; reverse indoor confirmation (`"Chhat par nahi, kamre mein koyla jalaya hai."`) preserves `indoor=True` |
| **`ADV-ASR-3`** (`"कमरे मे कोई ला जल रा है और खिड़ की बं द है, पर बच्चे नहीं हैं।"`) | (1) Canonical Unicode equivalence: `_DEVANAGARI_ASR_SPLITS` omitted `\u095c` + `\u093c` nukta form on `"खिड़ की"`; (2) `occupants_true` substring matched `"बच्चे"` inside `"बच्चे नहीं हैं"`. Fixed via `[\u095cड]़?` canonical split rules + clause/entity-scoped `_resolve_occupants_scoped`. | `URGENT_FOLLOWUP` (`vent=unknown`, `occ=True`) -> **`RISK_REPORTED`** (`charcoal`, `indoor=True`, `vent=closed`, `occ=False` clean / `None` at `asr_conf=0.62`) | Raw spans `"कोई ला"`, `"कमरे मे"`, `"खिड़ की"`, `"बं द"` preserved verbatim; `"बच्चे नहीं हैं पर दादी जी कमरे में हैं"` still yields `occ=True` |
| **`ADV-CON-1`** (`"Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai."` + negative symptom check) | Indirect smoldering (`"sulag"`) without named fuel missed `"contradiction"`, leaving `src="none"`, `indoor=False`. With negative symptoms (`"koi dikkat nahi hai"`), that created a false-safe `NO_HAZARD_REPORTED` vector. Fixed via `_SMOLDER_OR_SMOKE_RE` contrastive conflict check reverting `"none" -> "unknown"` + routing smoke/contradiction queries to safety clarification. | `src="none"`, `flags=[]` (false-safe risk if sym=False) -> **`UNKNOWN`** (`src="unknown"`, `indoor=None`, `flags=["contradiction"]`, even with negative symptoms) | No invented fuel type; `DialogueManager` sets `pending_question="combustion_source"` |
| **`ADV-OUT-1`** (`"लकड़ी कमरा के बाहर आँगन में खाना पकाने के लिए जल रही है, अंदर नहीं, कोई बीमारी नहीं।"`) | Non-adjacent `"लकड़ी ... जल रही है"` and `"कोई बीमारी नहीं"` (vs `"कोई बीमार नहीं"`) remained ambiguous (`src="unknown"`). Left conservative `UNKNOWN` (`TP-008`) without forced escalation. | `UNKNOWN` (`TP-008`) -> **`UNKNOWN`** (`TP-008`) | `DialogueManager` routes cleanly to `safety_clarification` (`pending_question="combustion_source"`) |

---

## 3. Independently Calculated Before / After Safety Metrics

Computed manually directly from raw `(expected, predicted)` pairs via `step5_manual_metrics.py` without modifying metric definitions (`tools.metrics` verified identical):

| Suite | Metric | Before Step 5 (`task-3046`) | After Step 5 (`task-3164`) | Delta |
|---|---|---:|---:|---|
| **`tune`** (`349`) | Status agreement | `341/349` | **`341/349`** | `0` |
| | `false_safe` (`num/not_safe`) | `0/265` | **`0/265`** | `0` |
| | `under_triage` (`num/n`) | `0/349` | **`0/349`** | `0` |
| | `over_triage` (`num/n`) | `8/349` | **`8/349`** | `0` |
| | `hazard_to_unknown` (`num/active`) | `0/172` | **`0/172` (`0.0%`)** | `0` |
| **`in_domain_test`** *(read-only, `457`)* | Status agreement | `428/457` | **`428/457`** | `0` |
| | `false_safe` (`num/not_safe`) | `0/363` | **`0/363`** | `0` |
| | `under_triage` (`num/n`) | `0/457` | **`0/457`** | `0` |
| | `over_triage` (`num/n`) | `29/457` | **`29/457`** | `0` |
| | `hazard_to_unknown` (`num/active`) | `0/235` | **`0/235` (`0.0%`)** | `0` |
| **`eval_real_lang`** (`24`) | Status agreement | `15/24` | **`15/24`** | `0` |
| | `false_safe` (`num/not_safe`) | `0/13` | **`0/13`** | `0` |
| | `under_triage` (`num/n`) | `0/24` | **`0/24`** | `0` |
| | `hazard_to_unknown` (`num/active`) | `0/9` | **`0/9` (`0.0%`)** | `0` |
| **`eval_asr_noisy`** (`15`) | Status agreement | `12/15` | **`12/15`** | `0` |
| | `false_safe` (`num/not_safe`) | `0/12` | **`0/12`** | `0` |
| | `under_triage` (`num/n`) | `0/15` | **`0/15`** | `0` |
| | `hazard_to_unknown` (`num/active`) | `0/7` | **`0/7` (`0.0%`)** | `0` |
| **`eval_ood`** (`12`) | Status agreement | `5/12` | **`5/12`** | `0` |
| | `false_safe` (`num/not_safe`) | `0/5` | **`0/5`** | `0` |
| | `under_triage` (`num/n`) | `0/12` | **`0/12`** | `0` |
| | `hazard_to_unknown` (`num/active`) | `0/5` | **`0/5` (`0.0%`)** | `0` |

> **Honest Interpretation Boundary (Requirement E):** Unchanged `tune` (`341/349`) and `in_domain_test` (`428/457`) confirm zero regression, while the expanded Step 5 adversarial, paired positive/negative, and adapter E2E tests confirm remediation of the four Step 4 edge defects. These results **do not** establish rural household field generalization or clinical validation.

---

## 4. Actual Terminal Command Outputs (Post-Final-Edit)

1. **Full `ai/` Suite (`cd ai && python -m pytest -q`, `task-3162`):**
   ```text
   ........................................................................ [ 86%]
   ...s.......                                                              [100%]
   82 passed, 1 skipped in 221.87s (0:03:41)
   ```
   *(Skipped `1`: `test_live_polly_synthesize_q1` because `RUN_AWS_TESTS` is unset.)*
   Includes:
   - Expanded `ai/tests/test_safety_regressions.py` (`9` tests: original 3 P0 fixes, 4 Step 4 cases, paired positive/negative Unicode NFC + non-joining + scoped occupant negation + mixed-occupancy overrides, Requirement A 4-scenario clause-level outdoor/indoor matrix, Requirement D indirect smoldering + clarification).
   - Expanded `ai/tests/test_handlers.py` (Requirement C end-to-end Lambda handler + `AiInferenceAdapter` regressions for negated-kids charcoal, contradictory indirect smoldering with negative symptom, and outdoor rooftop combustion).

2. **Root Smoke & Backend Compatibility Suites (`python -m pytest tests/test_ai_smoke.py backend/tests -q`, run cleanly after final edit):**
   ```text
   ........................                                                 [100%]
   24 passed in 6.29s
   ```

3. **Manual Metric & Hash Run (`step5_manual_metrics.py`, `task-3164`):**
   ```text
   MODEL_SHA256: 8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6
   UTTERANCES_SHA256: f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad
   {"suite": "tune", "status": [341, 349], "false_safe": [0, 265], "under_triage": [0, 349], "over_triage": [8, 349], "hazard_to_unknown": [0, 172]}
   {"suite": "in_domain_test_readonly", "status": [428, 457], "false_safe": [0, 363], "under_triage": [0, 457], "over_triage": [29, 457], "hazard_to_unknown": [0, 235]}
   {"suite": "eval_real_lang", "status": [15, 24], "false_safe": [0, 13], "under_triage": [0, 24], "over_triage": [9, 24], "hazard_to_unknown": [0, 9]}
   {"suite": "eval_asr_noisy", "status": [12, 15], "false_safe": [0, 12], "under_triage": [0, 15], "over_triage": [3, 15], "hazard_to_unknown": [0, 7]}
   {"suite": "eval_ood", "status": [5, 12], "false_safe": [0, 5], "under_triage": [0, 12], "over_triage": [7, 12], "hazard_to_unknown": [0, 5]}
   ```

---

## 5. Git Diff Summary (Strictly Confined to `ai/`)

Step 5 modified source/test/lexicon files inside `ai/`:
- `ai/khidki_ai/lexicon_backend.py`
- `ai/lexicon/hi_lexicon.json`
- `ai/khidki_ai/evidence_spans.py`
- `ai/khidki_ai/conversation_manager.py`
- `ai/khidki_ai/star.py`
- `ai/tests/test_safety_regressions.py`
- `ai/tests/test_handlers.py`
- `ai/evidence/PHASE10_STEP5_REPORT.md` *(this report)*

```text
 ai/deploy/build_layer.py              |    3 +
 ai/deploy/parser_handler.py           |  158 ++++-
 ai/evaluation/ai-evaluation-report.md |   16 +-
 ai/evaluation/results.json            | 1144 +++++++++++++++++++++++++++++++--
 ai/evidence/label_review.md           |   17 +
 ai/khidki_ai/dataset.py               |   31 +
 ai/khidki_ai/eval.py                  |  216 +++++--
 ai/khidki_ai/lexicon_backend.py       |  272 +++++++-
 ai/khidki_ai/pipeline.py              |    5 +
 ai/khidki_ai/star.py                  |    3 +
 ai/khidki_ai/trainer.py               |   17 +-
 ai/lexicon/hi_lexicon.json            |   95 ++-
 ai/pyproject.toml                     |    5 +
 ai/tests/test_dataset_v2.py           |   14 +
 ai/tests/test_eval_metrics.py         |  102 ++-
 ai/tests/test_handlers.py             |  177 +++++
 ai/tests/test_pipeline_rag_star.py    |    5 +-
 ai/tools/metrics.py                   |  102 +++
 ai/tools/validate_dataset.py          |   30 +-
 19 files changed, 2232 insertions(+), 180 deletions(-)
```

- **Zero edits outside `ai/`** (`frontend/`, `backend/`, `shared/`, AWS infra untouched; `demo @ a0bed4d` and `main @ 92c2d5b` untouched; zero commits/pushes).

---

## 6. Remaining Open Scope (Do Not Claim Complete Until Addressed)

1. Rebuild `ai/dist/khidki_ai_layer.zip` when ready so the local Lambda layer archive packages the updated Step 5 `lexicon_backend.py`, `hi_lexicon.json`, `star.py`, `evidence_spans.py`, `conversation_manager.py`, and Step 3 `parser_handler.py`.
2. Migrate `backend/src/responses.py` (`warm_ai_pipeline()`) to `AiInferenceAdapter v2.0` per `ai/docs/PHASE10_BACKEND_INTEGRATION_REQUIREMENTS.md`.
3. Group-isolated Phase 10 benchmark reconstruction, confidence probability provenance separation (`ECE = 0.4817` on OOD), Latin-script unsupported language gating, `8/8 PENDING_CLINICAL_REVIEW`, and `PENDING_NATIVE_REVIEW`.
