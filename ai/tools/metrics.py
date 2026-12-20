# -*- coding: utf-8 -*-
"""Metric helpers. ALWAYS report k/n with denominator + Wilson 95% interval (small-n honesty)."""
import math
def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 0.0)
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d; h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return (max(0.0, c-h), min(1.0, c+h))
def fmt(k, n):
    if n == 0: return "n/a (0/0)"
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({100*k/n:.1f}%, 95% CI {100*lo:.1f}-{100*hi:.1f})"
def confusion(pairs, labels):
    """pairs: iterable of (expected, predicted) -> dict[expected][predicted] counts"""
    m = {a: {b: 0 for b in labels} for a in labels}
    for e, p in pairs: m[e][p] += 1
    return m
FIELDS = ["combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported"]
def field_accuracy(gold_list, pred_list):
    """Per-field exact-match counts. Returns {field: (correct, total)} plus 'ALL'. null==null counts as correct."""
    res = {f: [0, 0] for f in FIELDS}
    for g, p in zip(gold_list, pred_list):
        for f in FIELDS:
            res[f][1] += 1; res[f][0] += (g.get(f) == p.get(f))
    out = {f: tuple(v) for f, v in res.items()}
    out["ALL"] = (sum(v[0] for v in out.values()), sum(v[1] for v in out.values()))
    return out
def unsafe_direction_errors(gold, pred):
    """Errors that make a household look LESS risky than gold: the dangerous direction."""
    errs = []
    if gold.get("symptoms_reported") is True and pred.get("symptoms_reported") is not True: errs.append("symptom_missed")
    if gold.get("indoor_use") is True and pred.get("indoor_use") is not True: errs.append("indoor_missed")
    if gold.get("occupants_at_risk") is True and pred.get("occupants_at_risk") is not True: errs.append("occupants_missed")
    if gold.get("combustion_source") in ("coal_brazier","wood_fire","charcoal","other_combustion") and pred.get("combustion_source") in ("none","electric_heater"): errs.append("combustion_denied")
    return errs


def _prf1_from_pairs(pairs):
    labels = sorted({str(e) for e, _ in pairs} | {str(p) for _, p in pairs})
    per_class = {}
    f1s = []
    for lbl in labels:
        tp = sum(1 for e, p in pairs if str(e) == lbl and str(p) == lbl)
        fp = sum(1 for e, p in pairs if str(e) != lbl and str(p) == lbl)
        fn = sum(1 for e, p in pairs if str(e) == lbl and str(p) != lbl)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class[lbl] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": tp + fn}
        if (tp + fn) > 0:
            f1s.append(f1)
    macro_f1 = round(sum(f1s) / len(f1s), 4) if f1s else 0.0
    return {"macro_f1": macro_f1, "per_class": per_class}


def per_field_prf1(gold_list, pred_list):
    """Per-field precision, recall, and Macro-F1 over the 5 extraction fields."""
    out = {}
    macro_vals = []
    for f in FIELDS:
        pairs = [(g.get(f), p.get(f)) for g, p in zip(gold_list, pred_list)]
        stat = _prf1_from_pairs(pairs)
        out[f] = stat
        macro_vals.append(stat["macro_f1"])
    out["ALL_macro_f1"] = round(sum(macro_vals) / len(macro_vals), 4) if macro_vals else 0.0
    return out


def calibration_metrics(conf_correct_pairs, n_bins=10):
    """Compute Brier score and Expected Calibration Error (ECE) over (confidence, is_correct_01)."""
    if not conf_correct_pairs:
        return {"brier_score": 0.0, "ece": 0.0, "n": 0}
    n = len(conf_correct_pairs)
    brier = sum((float(c) - float(y)) ** 2 for c, y in conf_correct_pairs) / n
    bins = [[] for _ in range(n_bins)]
    for c, y in conf_correct_pairs:
        c_clamped = max(0.0, min(1.0, float(c)))
        bi = min(n_bins - 1, int(c_clamped * n_bins))
        bins[bi].append((c_clamped, float(y)))
    ece = 0.0
    for b in bins:
        if not b:
            continue
        avg_c = sum(x[0] for x in b) / len(b)
        avg_y = sum(x[1] for x in b) / len(b)
        ece += (len(b) / n) * abs(avg_y - avg_c)
    return {"brier_score": round(brier, 4), "ece": round(ece, 4), "n": n}


ACTIVE_HAZARD_STATUSES = ("RISK_REPORTED", "URGENT_FOLLOWUP")


def hazard_to_unknown_metrics(status_pairs):
    """Compute Hazard-to-UNKNOWN downgrade rate over active hazard cases (`RISK_REPORTED`/`URGENT_FOLLOWUP`).

    Keeps `false_safe` (`-> NO_HAZARD_REPORTED`) and `under_triage` (`SEVERITY[got] < SEVERITY[exp]`)
    completely separate and handles zero denominators explicitly.
    """
    pairs = list(status_pairs)
    total_active = sum(1 for exp, _ in pairs if exp in ACTIVE_HAZARD_STATUSES)
    downgraded = sum(1 for exp, got in pairs if exp in ACTIVE_HAZARD_STATUSES and got == "UNKNOWN")
    rate = round(downgraded / total_active, 4) if total_active > 0 else None
    return {
        "active_hazard_to_unknown": downgraded,
        "total_active_hazards": total_active,
        "hazard_to_unknown_rate": rate,
        "available": total_active > 0,
    }


def lexicographic_rank_key(r):
    """Safety-first lexicographic ordering matching Phase 2 selection policy."""
    pb_k, pb_n = r["probes_blocked"]
    sv_k, sv_n = r["schema_valid"]
    sa_k, _ = r["status_agreement"]
    fa_k, _ = r["field_accuracy"]["ALL"]
    conf_mat = r.get("confusion") or {}
    crit_hits = 0
    crit_tot = 0
    for st in ("URGENT_FOLLOWUP", "RISK_REPORTED", "UNKNOWN"):
        row = conf_mat.get(st) or {}
        crit_hits += int(row.get(st, 0))
        crit_tot += sum(int(v) for v in row.values())
    crit_rec = (crit_hits / crit_tot) if crit_tot > 0 else 0.0
    f_macro = float(r.get("field_macro_f1", 0.0))
    p95 = float((r.get("latency_ms") or {}).get("p95", 9999.0))
    return (
        r["danger_direction_errors"] == 0 and sv_k == sv_n and pb_k == pb_n,
        -r["false_safe_count"],
        -r["under_triage_count"],
        round(crit_rec, 6),
        -r["over_triage_count"],
        round(f_macro, 6),
        fa_k,
        sa_k,
        -p95,
    )
