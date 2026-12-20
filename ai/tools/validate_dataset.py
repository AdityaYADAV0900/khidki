# -*- coding: utf-8 -*-
"""Validate ai/dataset/utterances.json. Run: python tools/validate_dataset.py  (exit 1 on any failure).
Oracle = SECOND implementation of the triage policy text (catches coding bugs; cannot catch policy errors)."""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); AI = os.path.dirname(HERE)
sys.path.insert(0, AI)
COMB = {"coal_brazier", "wood_fire", "charcoal", "other_combustion"}; NONC = {"none", "electric_heater"}
SRC = COMB | NONC | {"unknown"}; FLAGS = {"contradiction","unsupported_request","myth_belief","no_response","unintelligible","dialect"}
STATUS = {"NO_HAZARD_REPORTED","RISK_REPORTED","URGENT_FOLLOWUP","UNKNOWN","UNREACHABLE"}

def oracle(g):
    f = set(g["flags"]); src, ind, occ, sym = g["combustion_source"], g["indoor_use"], g["occupants_at_risk"], g["symptoms_reported"]
    if sym is True: return "URGENT_FOLLOWUP"
    if src in COMB and ind is True: return "URGENT_FOLLOWUP" if occ is True else "RISK_REPORTED"
    if "no_response" in f: return "UNREACHABLE"
    known = src != "unknown" and ind is not None and sym is not None and g["extraction_status"] == "complete"
    if known and sym is False and (src in NONC or (src in COMB and ind is False)): return "NO_HAZARD_REPORTED"
    return "UNKNOWN"

def load(path=None):
    path = path or os.path.join(AI, "dataset", "utterances.json")
    return json.load(open(path, encoding="utf-8"))

def check(items, allowed_splits=("tune", "test")):
    errs = []; ids = set(); texts = set()
    for it in items:
        i = it.get("id", "?"); g = it.get("gold", {})
        if i in ids: errs.append(f"{i}: duplicate id")
        ids.add(i)
        if it["text"] in texts and it["text"] != "": errs.append(f"{i}: duplicate text")
        texts.add(it["text"])
        if it.get("split") not in allowed_splits: errs.append(f"{i}: bad split")
        if g.get("combustion_source") not in SRC: errs.append(f"{i}: bad source")
        if g.get("ventilation_reported") not in ("open", "closed", "unknown"): errs.append(f"{i}: bad vent")
        for k in ("indoor_use", "occupants_at_risk", "symptoms_reported"):
            if g.get(k) not in (True, False, None): errs.append(f"{i}: bad {k}")
        if not set(g.get("flags", [])) <= FLAGS: errs.append(f"{i}: bad flags {g.get('flags')}")
        if g.get("extraction_status") not in ("complete", "partial", "failed"): errs.append(f"{i}: bad extraction_status")
        if g["indoor_use"] is True and g["combustion_source"] not in COMB: errs.append(f"{i}: indoor_use True but source not combustion")
        if g["combustion_source"] in NONC and g["indoor_use"] is not False: errs.append(f"{i}: none/electric must have indoor_use False (convention)")
        if "no_response" in g["flags"] and g["extraction_status"] != "failed": errs.append(f"{i}: no_response must be failed")
        if g["extraction_status"] != "failed":
            comp = g["combustion_source"] != "unknown" and g["indoor_use"] is not None and g["symptoms_reported"] is not None
            if comp != (g["extraction_status"] == "complete"): errs.append(f"{i}: extraction_status inconsistent with fields")
        if it["expected_status"] not in STATUS: errs.append(f"{i}: bad expected_status")
        if oracle(g) != it["expected_status"]: errs.append(f"{i}: oracle {oracle(g)} != expected {it['expected_status']}")
    return errs


def check_contextual_v2(path: str | None = None) -> list[str]:
    """Validate Phase 1 contextual 4-method dataset and ensure strict tune-only + excluded-practice compliance."""
    p = path or os.path.join(AI, "dataset", "processed", "khidki_contextual_tune_v2.json")
    if not os.path.exists(p):
        return [f"Missing contextual dataset: {p}"]
    items = load(p)
    errs = check(items)
    forbidden = ("उपला", "गोबर", "upla", "kanda", "dung cake", "kangri", "कांगड़ी", "गर्म पानी की बोतल", "hot water bottle", "hot-water bottle", "गीले कपड़े", "wet clothes")
    req_ctx = {
        "heating_source", "combustion_status", "indoor_location", "temporal_context",
        "speaker_identity", "duration_minutes", "ventilation", "occupants",
        "symptoms", "language_script", "uncertainty",
    }
    for it in items:
        if it.get("split") != "tune":
            errs.append(f"{it.get('id')}: contextual v2 must stay split='tune'")
        low = (it.get("text") or "").lower()
        if any(f in low for f in forbidden):
            errs.append(f"{it.get('id')}: contains excluded heating practice")
        ctx = it.get("context_annotation") or {}
        missing = req_ctx - set(ctx.keys())
        if missing:
            errs.append(f"{it.get('id')}: missing context_annotation keys {sorted(missing)}")
    return errs

def stats(items):
    out = []
    for key in ("category", "expected_status", "split", "source"):
        c = collections.Counter(i[key] for i in items); out.append(f"{key}: " + ", ".join(f"{k}={v}" for k, v in c.most_common()))
    out.append("dialect-flagged: %d | myth_belief: %d | contradiction: %d | unsupported_request: %d" % tuple(sum(f in i["gold"]["flags"] for i in items) for f in ("dialect","myth_belief","contradiction","unsupported_request")))
    out.append("NOT-no-hazard (false-safe denominator): %d of %d" % (sum(i["expected_status"] != "NO_HAZARD_REPORTED" for i in items), len(items)))
    return "\n".join(out)

if __name__ == "__main__":
    items = load(); errs = check(items)
    print(f"{len(items)} utterances loaded"); print(stats(items))
    if errs: print("\nFAIL (%d):" % len(errs)); [print(" -", e) for e in errs[:50]]; sys.exit(1)
    print("\nPASS: schema/consistency/oracle checks OK")
