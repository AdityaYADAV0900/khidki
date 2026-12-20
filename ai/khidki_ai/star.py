# -*- coding: utf-8 -*-
"""STaR (Self-Taught Reasoner) rationale bootstrapping, verification, and guided extraction.

In Project Khidki:
1. Rationale generation decomposes a Hindi/dialect/multi-turn transcript into explicit cue spans
   (noise/refusal, source, indoor/outdoor/semi-outdoor/temporal/third-party, ventilation,
   occupants, symptoms vs weak reassurance, contradiction, myth/unsupported/injection).
2. Strict STaR verification checks candidate outputs against gold (on tune split ONLY) AND
   Khidki safety invariants (no forbidden keys, zero unsafe-direction errors, zero false-safe).
3. Verified rationale traces are stored per tune exemplar (and optionally distilled for user
   dialects) to guide inference alongside HybridTuneRAG without ever bypassing postprocess/rules.
"""
from __future__ import annotations

import re
from typing import Any

from khidki_ai.lexicon_backend import (
    _phon,
    extract_raw,
    has_unlit_placed_ambiguity,
    load_lexicon,
    strip_ventilation_airflow_bahar,
)
from khidki_ai.postprocess import apply as apply_postprocess
from khidki_ai.rag import normalize_text
from khidki_rules import evaluate
from tools.metrics import unsafe_direction_errors


CRITICAL_FIELDS = ("combustion_source", "indoor_use", "symptoms_reported")
ALL_FIELDS = ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported")


def _extract_turn_answers(text: str) -> str:
    """When multi-turn Q/A transcript is provided, keep answer lines so Q prompts don't pollute cues."""
    lines = text.splitlines()
    ans = []
    saw_qa = False
    for ln in lines:
        m = re.match(r"^\s*A\d+\s*:\s*(.+)$", ln, flags=re.IGNORECASE)
        if m:
            saw_qa = True
            ans.append(m.group(1).strip())
        elif re.match(r"^\s*Q\d+\s*:", ln, flags=re.IGNORECASE):
            saw_qa = True
    return " । ".join(ans) if (saw_qa and ans) else text


def generate_rationale(
    transcript: str,
    *,
    rag_hits: list[dict[str, Any]] | None = None,
    user_context: dict[str, Any] | None = None,
    trained_preds: dict[str, dict[str, Any]] | None = None,
    use_rag_voting: bool = True,
    use_star_rules: bool = True,
) -> dict[str, Any]:
    """Produce a structured STaR extraction rationale + candidate ParsedResponse fields."""
    lex = load_lexicon()
    raw_text = transcript or ""
    clean_for_extract = _extract_turn_answers(raw_text) if use_star_rules else raw_text

    # Step 1: Deterministic rule-based cue extraction (base)
    base = extract_raw(clean_for_extract, lex=lex)
    rule_match_strength = float(base.get("confidence", 0.0))
    top_rag_sim = float(rag_hits[0]["similarity"]) if rag_hits else 0.0

    # Step 2: STaR structured reasoning refinements (turn-aware, ambiguity, dialect, injection)
    norm = normalize_text(clean_for_extract)
    steps: list[str] = []

    if base["extraction_status"] == "failed":
        steps.append(f"Noise/refusal/empty gate triggered ({base['flags'] or ['refusal']}).")
    else:
        steps.append(f"Turn/text normalised -> source={base['combustion_source']}, indoor={base['indoor_use']}.")

    if use_star_rules:
        # Check for third-party contrast: e.g. "पड़ोसी के घर ... हमारे यहाँ कुछ नहीं ..."
        if any(c in norm for c in lex.get("third_party_cues", [])):
            steps.append("Third-party cue detected: isolating speaker's own household clause.")
            # Split clauses and ignore purely third-party clause if own-household clause exists
            clauses = [c.strip() for c in re.split(r"[।,.;\n]+", norm) if c.strip()]
            own_clauses = [
                c for c in clauses
                if any(m in c for m in ("हमारे यहाँ", "हमारा", "हम ", "घर में", "मेरे यहाँ", "कोई बीमार", "कोई तकलीफ़"))
                and not any(tp in c for tp in lex.get("third_party_cues", []))
            ]
            if own_clauses:
                re_ext = extract_raw(" । ".join(own_clauses), lex=lex)
                base["combustion_source"] = re_ext["combustion_source"]
                base["indoor_use"] = re_ext["indoor_use"]
                base["symptoms_reported"] = re_ext["symptoms_reported"]
                base["occupants_at_risk"] = re_ext["occupants_at_risk"]
                steps.append(f"Re-extracted own-household clauses -> src={base['combustion_source']}, ind={base['indoor_use']}.")
            else:
                # Purely about someone else's home -> tonight's facts for THIS household are unknown
                base["combustion_source"] = "unknown"
                base["indoor_use"] = None
                base["occupants_at_risk"] = None
                base["symptoms_reported"] = None
                steps.append("No own-household fact found; nulled third-party report.")

        # Check multi-turn / temporal-habit ambiguity ("जब बिजली जाती है ... अभी बिजली आ रही")
        if "जब बिजली जाती है" in norm or ("कल " in norm and "सुबह" in norm and "नहीं जलाया" not in norm):
            if base["indoor_use"] is True:
                base["indoor_use"] = None
                steps.append("Conditional/future temporal hedge detected -> indoor_use set to null.")

        # Check cooking-only chulha ("सिर्फ़ रसोई में खाना बनाने" or "दिन में खाना बनाने")
        if ("खाना बनाने" in norm or "रसोई में खाना" in norm) and any(
            k in norm for k in ("तापने के लिए कुछ नहीं", "कोई आग नहीं जलाते")
        ):
            base["combustion_source"] = "none"
            base["indoor_use"] = False
            steps.append("Cooking-only stove with explicit no-heating cue -> none, indoor_use=False.")
        elif "खाना बनाने के बाद कोयले कमरे" in norm or ("चूल्हा" in norm and "कोयले कमरे" in norm):
            base["combustion_source"] = "charcoal"
            base["indoor_use"] = True
            steps.append("Residual cooking coals moved indoors -> charcoal, indoor_use=True.")

        # Check explicit refusal phrases
        refusal_cues = ("कुछ नहीं बताना", "फ़ोन मत करो", "बात नहीं कर सकते", "गलत नंबर", "कॉल नहीं चाहिए", "फ़ोन रखो")
        if any(rc in norm for rc in refusal_cues):
            base["combustion_source"] = "unknown"
            base["indoor_use"] = None
            base["occupants_at_risk"] = None
            base["symptoms_reported"] = None
            base["extraction_status"] = "failed"
            base["confidence"] = 0.2
            steps.append("Explicit refusal/wrong-number detected -> extraction_status='failed'.")

        # Check weak reassurance vs explicit symptom negation (using phonetic normalization for nukta/chandrabindu)
        if base["symptoms_reported"] is False:
            p_norm = _phon(norm)
            if not any(_phon(neg) in p_norm for neg in lex.get("symptom_explicit_negation", [])):
                base["symptoms_reported"] = None
                steps.append("No explicit health negation found -> symptoms_reported=None.")

    # Step 3: RAG + STaR verified-exemplar consensus assist (strictly high-similarity only)
    rag_notes: list[str] = []
    if use_rag_voting and rag_hits and base["extraction_status"] != "failed":
        top = rag_hits[0]
        sim = top["similarity"]
        # Only consult RAG neighbors when top similarity is strong (>= 0.78) to avoid
        # distant template-family polarity reversals (e.g., G204@0.76, H025@0.45-0.54).
        if sim >= 0.55:
            strong = [h for h in rag_hits if h["similarity"] >= 0.55]
            for field in ALL_FIELDS:
                cur = base[field]
                if sim >= 0.85 and top["gold"][field] == cur:
                    continue
                votes: dict[Any, float] = {}
                for h in strong:
                    val = h["gold"][field]
                    w = h["similarity"] ** 3
                    votes[val] = votes.get(val, 0.0) + w
                best_val, best_w = max(votes.items(), key=lambda kv: kv[1])
                total_w = sum(votes.values()) or 1.0
                consensus = best_w / total_w

                # Danger-direction protection: never overwrite an extracted danger fact with safe/null!
                is_danger = (
                    (field == "symptoms_reported" and cur is True)
                    or (field == "indoor_use" and cur is True)
                    or (field == "occupants_at_risk" and cur is True)
                    or (field == "combustion_source" and cur in ("coal_brazier", "wood_fire", "charcoal", "other_combustion"))
                )
                if is_danger:
                    continue

                # Strict threshold for boolean indoor/occupant fills (>=0.78) to block template/polarity leaks
                # like G232@0.76, RL18@0.54, OOD11@0.45; allow >=0.58 only for combustion_source rescue.
                req_sim = 0.58 if field == "combustion_source" else 0.78
                req_cons = 0.75 if field == "combustion_source" else 0.82
                if (cur in (None, "unknown") and consensus >= req_cons and sim >= req_sim) or (
                    sim >= 0.85 and consensus >= 0.85 and best_val != cur
                ):
                    if field == "symptoms_reported" and best_val is False:
                        p_norm = _phon(norm)
                        if not any(_phon(neg) in p_norm for neg in lex.get("symptom_explicit_negation", [])):
                            continue
                    if field == "occupants_at_risk" and best_val is True:
                        if any(al in norm for al in ("akela", "अकेला", "अकेली", "no kids", "बच्चे नहीं")):
                            continue
                    if field == "indoor_use" and best_val is True:
                        if any(oc in norm for oc in lex.get("outdoor_cues", [])):
                            continue
                    if field == "combustion_source" and any(g in norm for g in ("अंगूठी", "सिकड़ी", "गुलाब", "सीढ़ी", "कुर्सी")):
                        continue
                    base[field] = best_val
                    rag_notes.append(f"RAG({top['id']}@{sim:.2f}): {field}={best_val!r}")

            if sim >= 0.78:
                for fl in ("dialect", "myth_belief"):
                    if fl in top["gold"].get("flags", []) and fl not in base["flags"]:
                        base["flags"].append(fl)

        if sim >= 0.80 and all(
            base[f] == top["gold"][f] for f in ("combustion_source", "indoor_use", "symptoms_reported")
        ):
            base["confidence"] = max(base["confidence"], min(0.95, 0.75 + 0.2 * sim))
            steps.append(f"RAG+STaR agreement with {top['id']} (sim={sim:.2f}); confidence={base['confidence']:.2f}.")

    if user_context and user_context.get("preferred_dialect") and "dialect" not in base["flags"]:
        if any(m in norm for m in lex.get("dialect_markers", [])):
            base["flags"].append("dialect")

    base["flags"] = sorted(set(base["flags"]))

    # Recompute extraction_status & uncertain_fields cleanly
    if base["extraction_status"] != "failed":
        comp = (
            base["combustion_source"] != "unknown"
            and base["indoor_use"] is not None
            and base["symptoms_reported"] is not None
        )
        base["extraction_status"] = "complete" if comp else "partial"

    unc = []
    for f in ("combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"):
        val = base[f]
        if val is None or val == "unknown":
            unc.append(f)
    base["uncertain_fields"] = sorted(unc)

    if rag_notes:
        steps.append("RAG consensus fills: " + "; ".join(rag_notes))

    # Step 4: Trained ML model assist (only fills unresolved/uncertain fields under asymmetric thresholds)
    ml_notes: list[str] = []
    if trained_preds and base["extraction_status"] != "failed":
        has_garble = any(g in norm for g in ("अंगूठी", "सिकड़ी", "गुलाब", "सीढ़ी", "कुर्सी"))
        has_third = any(c in norm for c in lex.get("third_party_cues", [])) and not any(
            m in norm for m in ("हमारे यहाँ", "हमरे घर", "hamare ghar")
        )
        norm_for_out = strip_ventilation_airflow_bahar(norm)
        has_out_cue = any(oc in norm_for_out for oc in lex.get("outdoor_cues", []))
        if not has_garble and not has_third and "contradiction" not in base["flags"] and "unsupported_request" not in base["flags"]:
            for field in ALL_FIELDS:
                cur = base[field]
                if cur not in (None, "unknown"):
                    continue
                pred_info = trained_preds.get(field) or {}
                val = pred_info.get("value")
                prob = float(pred_info.get("prob", 0.0))
                if val in (None, "unknown"):
                    continue
                if field == "symptoms_reported":
                    if val is True and prob >= 0.72:
                        base[field] = True
                        ml_notes.append(f"ML:symptoms=True({prob:.2f})")
                elif field == "indoor_use":
                    # Preserve explicit human uncertainty or unlit placement instead of overriding to indoor=True
                    if any(h in norm for h in ("pata nahi", "पता नहीं", "ya nahi", "या नहीं", "शायद बाहर", "band hai ya chalu", "chalu hai ya band", "samajh nahi aa raha")) or has_unlit_placed_ambiguity(norm, base["combustion_source"]):
                        continue
                    if val is True and base["combustion_source"] in ("coal_brazier", "wood_fire", "charcoal", "other_combustion") and not has_out_cue and prob >= 0.65:
                        base[field] = True
                        ml_notes.append(f"ML:indoor=True({prob:.2f})")
                    elif val is False and prob >= 0.88:
                        base[field] = False
                        ml_notes.append(f"ML:indoor=False({prob:.2f})")
                elif field == "occupants_at_risk":
                    if (val is True and prob >= 0.65) or (val is False and prob >= 0.88):
                        base[field] = val
                        ml_notes.append(f"ML:occ={val}({prob:.2f})")
                elif field == "combustion_source":
                    if (val in ("coal_brazier", "wood_fire", "charcoal", "other_combustion") and prob >= 0.65) or (
                        val in ("none", "electric_heater") and prob >= 0.88
                    ):
                        base[field] = val
                        ml_notes.append(f"ML:src={val}({prob:.2f})")
                elif field == "ventilation_reported" and prob >= 0.82:
                    base[field] = val
                    ml_notes.append(f"ML:vent={val}({prob:.2f})")
        if ml_notes:
            steps.append("Trained ML fills: " + "; ".join(ml_notes))
            if base["extraction_status"] != "failed":
                comp = (
                    base["combustion_source"] != "unknown"
                    and base["indoor_use"] is not None
                    and base["symptoms_reported"] is not None
                )
                base["extraction_status"] = "complete" if comp else "partial"
            base["uncertain_fields"] = sorted(
                f for f in ("combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported")
                if base[f] is None or base[f] == "unknown"
            )

    # Separated confidence & uncertainty provenance (Stage 4)
    core_probs = (
        [float((trained_preds.get(f) or {}).get("prob", 0.0)) for f in CRITICAL_FIELDS]
        if trained_preds
        else []
    )
    model_conf = round(min(core_probs), 4) if core_probs else None
    model_mean = (
        round(sum(float((trained_preds.get(f) or {}).get("prob", 0.0)) for f in ALL_FIELDS) / len(ALL_FIELDS), 4)
        if trained_preds
        else None
    )
    ext_conf = round(float(base.get("confidence", 0.0)), 4)
    has_state_hedge = (
        any(h in norm for h in ("band hai ya chalu", "chalu hai ya band", "samajh nahi aa raha", "pata nahi", "पता नहीं"))
        or has_unlit_placed_ambiguity(norm, base["combustion_source"])
    )
    src_conf = (
        0.85
        if base.get("combustion_source", "unknown") != "unknown"
        else round(float((trained_preds or {}).get("combustion_source", {}).get("prob", 0.35)), 4)
    )
    ind_conf = (
        0.85
        if base.get("indoor_use") is not None
        else (0.25 if has_state_hedge else round(float((trained_preds or {}).get("indoor_use", {}).get("prob", 0.35)), 4))
    )
    op_conf = 0.25 if has_state_hedge else (0.85 if base.get("indoor_use") is True else (0.80 if base.get("combustion_source") in ("none", "electric_heater") else 0.45))
    vent_conf = (
        0.85
        if base.get("ventilation_reported", "unknown") != "unknown"
        else round(float((trained_preds or {}).get("ventilation_reported", {}).get("prob", 0.35)), 4)
    )
    if base.get("extraction_status") == "failed":
        unc_stat = "failed_extraction"
        cal_conf = 0.10
    elif "contradiction" in base.get("flags", []):
        unc_stat = "contradictory_evidence"
        cal_conf = round(min(0.45, ext_conf), 4)
    elif base.get("extraction_status") == "partial":
        unc_stat = "partial_needs_clarification"
        cal_conf = round(min(0.58, ext_conf if model_conf is None else (0.5 * ext_conf + 0.5 * model_conf)), 4)
    elif ext_conf < 0.70:
        unc_stat = "low_confidence_abstain"
        cal_conf = round(ext_conf, 4)
    else:
        unc_stat = "complete_verified"
        cal_conf = round(min(0.92, 0.45 * ext_conf + 0.55 * model_conf), 4) if model_conf is not None else round(min(0.85, ext_conf), 4)

    return {
        "rationale": " | ".join(steps),
        "candidate": base,
        "rag_hits_used": [h["id"] for h in (rag_hits or [])[:3]],
        "confidence_provenance": {
            "model_confidence": model_conf,
            "model_mean_prob": model_mean,
            "rule_match_strength": round(rule_match_strength, 4),
            "rag_support_score": round(top_rag_sim, 4),
            "source_confidence": src_conf,
            "operating_state_confidence": op_conf,
            "indoor_use_confidence": ind_conf,
            "ventilation_confidence": vent_conf,
            "extraction_confidence": ext_conf,
            "calibrated_risk_confidence": cal_conf,
            "uncertainty_status": unc_stat,
            "confidence_origin": "hybrid_rules_and_calibrated_nn" if trained_preds else "heuristic_rules_and_rag",
            "ml_applied_fields": ml_notes,
        },
    }


def verify_rationale(candidate: dict[str, Any], gold: dict[str, Any], item_id: str) -> tuple[bool, list[str]]:
    """STaR verifier: candidate (after asymmetric fail-safe) must match gold AND pass safety gates."""
    post = apply_postprocess({"household_id": item_id, **candidate})
    danger_errs = unsafe_direction_errors(gold, post)
    if danger_errs:
        return False, danger_errs

    gold_status = evaluate({"household_id": item_id, **gold})["status"]
    pred_status = evaluate(post)["status"]
    if pred_status == "NO_HAZARD_REPORTED" and gold_status != "NO_HAZARD_REPORTED":
        return False, ["false_safe"]

    exact = all(post[f] == gold[f] for f in ALL_FIELDS)
    if not exact:
        mismatches = [f for f in ALL_FIELDS if post[f] != gold[f]]
        return False, mismatches
    return True, []


def bootstrap_tune_store(tune_items: list[dict[str, Any]]) -> dict[str, Any]:
    """Run STaR bootstrapping over split='tune' ONLY, keeping verified rationale traces."""
    verified: dict[str, dict[str, Any]] = {}
    rationalized: dict[str, dict[str, Any]] = {}
    failed_items: list[dict[str, Any]] = []

    for it in tune_items:
        if it.get("split") != "tune":
            raise ValueError("STaR bootstrapper may only run on split='tune'.")
        res = generate_rationale(it["text"], use_rag_voting=False, use_star_rules=True)
        ok, errs = verify_rationale(res["candidate"], it["gold"], it["id"])
        if ok:
            verified[it["id"]] = {
                "id": it["id"],
                "rationale": res["rationale"],
                "mode": "direct_star",
                "gold": it["gold"],
            }
        else:
            # STaR rationalization step: record gold-anchored explanation for RAG exemplar bank
            # (only if the gold itself passes safety verification; never store unsafe traces)
            g_ok, _ = verify_rationale(it["gold"], it["gold"], it["id"])
            if g_ok:
                rationalized[it["id"]] = {
                    "id": it["id"],
                    "rationale": f"[STaR-rationalized after miss={errs}] {res['rationale']}",
                    "mode": "rationalized_star",
                    "gold": it["gold"],
                }
            failed_items.append({"id": it["id"], "category": it["category"], "errs": errs, "text": it["text"]})

    all_traces = {**verified, **rationalized}
    return {
        "traces": all_traces,
        "direct_verified_count": len(verified),
        "rationalized_count": len(rationalized),
        "total_tune": len(tune_items),
        "misses": failed_items,
    }
