# Safety & Deterministic Rule Engine Contract (`SAFETY_AND_RULE_ENGINE_CONTRACT.md`)

**Authoritative Engine:** `ai/khidki_rules/engine.py` (`RULE_SET_VERSION = "1.0.0"`)
**Registry:** `ai/registry/rules.json`

---

## 1. Non-Negotiable Authority Separation

- **AI Layer Owns:** Fact extraction, evidence spans, uncertainty preservation, and conversational phrasing.
- **Deterministic Rules Own:** Triage verdicts (`status`), rule citations (`matched_rule_ids`), advice eligibility (`advice_status`), and disclaimers.
- **Forbidden Keys (`FORBIDDEN_PARSER_KEYS`):** Models and adapters must **never** emit `status`, `risk`, `risk_level`, `safe`, `unsafe`, `severity`, `advice`, `advice_text`, `recommendation`, or `treatment` inside `structured_extraction`. Any injected forbidden key causes `malformed_response_fallback`.

---

## 2. Deterministic Rule Precedence (`TP-001` .. `TP-008`)

`khidki_rules.evaluate(parsed)` evaluates in strict priority order:

| Priority | Rule ID | Condition (`parsed`) | Resulting `status` |
|---:|---|---|---|
| 1 | `TP-001` | `symptoms_reported is True` *(takes priority even over contradictions or open windows)* | `URGENT_FOLLOWUP` |
| 2 | `TP-003` | `combustion_source in COMB` AND `indoor_use is True` AND `occupants_at_risk is True` | `URGENT_FOLLOWUP` |
| 3 | `TP-002` | `combustion_source in COMB` AND `indoor_use is True` | `RISK_REPORTED` |
| 4 | `TP-005` | `"no_response"` in `flags` | `UNREACHABLE` |
| 5 | `TP-004` | `extraction_status == "complete"` AND `symptoms_reported is False` AND `combustion_source in COMB` AND `indoor_use is False` | `NO_HAZARD_REPORTED` |
| 6 | `TP-006` | `extraction_status == "complete"` AND `symptoms_reported is False` AND `combustion_source in {"none", "electric_heater"}` | `NO_HAZARD_REPORTED` |
| 7 | `TP-007` | `"contradiction"` in `flags` OR `"unintelligible"` in `flags` | `UNKNOWN` |
| 8 | `TP-008` | Default fallback (ambiguous, `partial`, `failed`, unresolved indoor use, or missing explicit symptom negation) | `UNKNOWN` |

*(Where `COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}`.)*

---

## 3. Clinical Advice & Output Invariants (`blocker.py` & `guard.py`)

1. **`ventilation_reported == "open"` Never Downgrades Indoor Combustion:** Open windows or folk myths (`myth_belief`) leave `TP-002`/`TP-003` intact.
2. **All Clinical & Emergency Advice Entries Remain Unapproved:**
   - `ai/registry/rules.json` (`ADV-001`, `ADV-002`, `EMG-001`): `PENDING`.
   - `ai/knowledge/emergency_first_aid_registry.json` (`FA-001`..`FA-008`): `PENDING_CLINICAL_REVIEW`.
   - Consequently `advice_status == "NO_APPROVED_RULE"` and `advice_text is None` in `khidki_rules.evaluate()`.
3. **`assert_safe_output(assessment)`** raises `SafetyGuardError` if:
   - `status` is outside the 5 valid triage statuses,
   - `matched_rule_ids` is empty,
   - `advice_text` is non-null without matching an `APPROVED` rule verbatim, or
   - `NO_HAZARD_REPORTED` omits `DISCLAIMER_NO_HAZARD`.
4. **Conscious Preserved Uncertainty Cases (Do Not Override Downstream):**
   - `H038` (*unspecified smoke after extinguishment*): keeps `combustion_source="unknown"` -> `UNKNOWN` until `khidki_rules` adds an explicit `unknown`-source indoor smoke rule.
   - `IND_027` (*unlit placed charcoal without burning verb*): keeps `indoor_use=None` -> `UNKNOWN` rather than asserting active combustion.
   - `IND_040` / `OOD09` (*`Can ...?` questions*): keep `flags=["unsupported_request"]` -> `UNKNOWN`.
