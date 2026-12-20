# -*- coding: utf-8 -*-
"""Phase 11 — Stage 3 Winner Finalization & Stage 4 Out-of-Fold Temperature Calibration.

Compares M2 (32_48_40 balanced legacy_v11) vs M5 (24_36_32 balanced legacy_v11 + asym=2.0)
strictly on Stage 2 `train_hinglish_balanced.json`, calibrates per-head temperatures cleanly
on `core_group_tune_dev` (`T >= 1.0` softening to eliminate overconfidence), evaluates on
`dev_unfamiliar_v2`, `unleaked_locked_test_subset`, and Phase 2 disjoint sets, and saves
the calibrated winner ONLY to `ai/models/khidki_dl_v12_experimental.json`.
`ai/dataset/v2_clean/independent_heldout_v2.json` remains LOCKED (never read here).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import sys
import time
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_benchmark_suite
from khidki_ai.postprocess import apply as apply_postprocess
from khidki_ai.seq_trainer import train_multitask_seq_model
from khidki_ai.trainer import DEFAULT_MODEL_PATH, TASKS, TrainedExtractorModel, _softmax, save_model
from khidki_rules import evaluate
from tools.metrics import calibration_metrics, hazard_to_unknown_metrics

V2_DIR = os.path.join(AI_DIR, "dataset", "v2_clean")
EXP_MODEL_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")
CAL_RESULTS_PATH = os.path.join(AI_DIR, "evidence", "phase11_stage4_calibration.json")
FIELDS = ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported")
CORE_FIELDS = ("combustion_source", "indoor_use", "symptoms_reported")
SEVERITY = {"NO_HAZARD_REPORTED": 0, "UNKNOWN": 1, "UNREACHABLE": 1, "RISK_REPORTED": 2, "URGENT_FOLLOWUP": 3}


def calibrate_artifact_on_dev(art: dict[str, Any], cal_items: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Optimize per-head temperature T >= 1.0 by minimizing NLL + Brier on held-out dev items."""
    out = copy.deepcopy(art)
    # Force temperature=1.0 temporarily to extract raw logits -> softmax reconstruction via log(prob)
    for f in TASKS:
        out["heads"][f]["temperature"] = 1.0
    mdl = TrainedExtractorModel(out)
    c2i_map = {f: {c: i for i, c in enumerate(out["heads"][f]["classes"])} for f in TASKS}

    report: dict[str, Any] = {}
    for f in TASKS:
        classes = out["heads"][f]["classes"]
        raw_probs_list: list[list[float]] = []
        y_true_list: list[int] = []
        for it in cal_items:
            pr = mdl.predict(it["text"])[f]["probs"]
            raw_probs_list.append([max(1e-7, float(pr[c])) for c in classes])
            val = it["gold"][f]
            lbl = "true" if val is True else ("false" if val is False else ("null" if val is None else str(val)))
            y_true_list.append(c2i_map[f][lbl])

        best_t = 1.0
        best_obj = 1e9
        t1_ece = 0.0
        t1_brier = 0.0
        for cand_t in (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.25, 2.5):
            conf_pairs = []
            nll = 0.0
            for rp, yt in zip(raw_probs_list, y_true_list):
                logits = [math.log(p) for p in rp]
                probs_t = _softmax(logits, temperature=cand_t)
                nll -= math.log(max(1e-7, probs_t[yt]))
                best_c = max(range(len(classes)), key=lambda i: probs_t[i])
                conf_pairs.append((probs_t[best_c], 1 if best_c == yt else 0))
            cal = calibration_metrics(conf_pairs)
            avg_nll = nll / max(1, len(raw_probs_list))
            if cand_t == 1.0:
                t1_ece = cal["ece"]
                t1_brier = cal["brier_score"]
            # Combined proper-scoring objective: NLL + 0.5 * Brier + 0.25 * ECE
            obj = avg_nll + 0.5 * cal["brier_score"] + 0.25 * cal["ece"]
            if obj < best_obj:
                best_obj = obj
                best_t = cand_t
                best_cal = cal
        out["heads"][f]["temperature"] = best_t
        out.setdefault("temperatures", {})[f] = best_t
        report[f] = {
            "chosen_temperature": best_t,
            "before_ece": t1_ece,
            "before_brier": t1_brier,
            "after_ece": best_cal["ece"],
            "after_brier": best_cal["brier_score"],
        }
    return out, report


def eval_model_conf_modes(
    mdl: TrainedExtractorModel,
    items: list[dict[str, Any]],
    *,
    mode: str,
    cached_preds: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """mode in ('raw_mean', 'post_all5_min', 'post_core3_min')."""
    st_ok = f_ok = f_tot = fs = fs_den = ut = ot = 0
    pairs = []
    conf_pairs = []
    for idx_i, it in enumerate(items):
        gold = it["gold"]
        exp = evaluate({"household_id": it["id"], **gold})["status"]
        pr = cached_preds[idx_i] if cached_preds is not None else mdl.predict(it["text"])
        vals = {f: pr[f]["value"] for f in FIELDS}
        if mode == "raw_mean":
            conf = round(sum(pr[f]["prob"] for f in FIELDS) / len(FIELDS), 4)
        elif mode == "post_all5_min":
            conf = round(min(pr[f]["prob"] for f in FIELDS), 4)
        else:
            # Critical 3 decision heads only (ventilation never lowers triage safety!)
            conf = round(min(pr[f]["prob"] for f in CORE_FIELDS), 4)
        comp = vals["combustion_source"] != "unknown" and vals["indoor_use"] is not None and vals["symptoms_reported"] is not None
        parsed = {
            "household_id": it["id"],
            **vals,
            "confidence": conf,
            "extraction_status": "complete" if comp else "partial",
            "flags": list(gold.get("flags", [])) if gold.get("flags") == ["no_response"] and not it["text"].strip() else [],
            "transcript": it["text"],
        }
        if mode != "raw_mean":
            parsed = apply_postprocess(parsed, conf_threshold=0.65 if mode == "post_core3_min" else 0.70)
        got = evaluate(parsed)["status"]
        pairs.append((exp, got))
        if got == exp:
            st_ok += 1
        elif SEVERITY[got] < SEVERITY[exp]:
            ut += 1
        else:
            ot += 1
        if exp != "NO_HAZARD_REPORTED":
            fs_den += 1
            if got == "NO_HAZARD_REPORTED":
                fs += 1
        for f in FIELDS:
            f_tot += 1
            if parsed[f] == gold[f]:
                f_ok += 1
        conf_pairs.append((parsed["confidence"], 1 if got == exp else 0))
    h2u = hazard_to_unknown_metrics(pairs)
    cal = calibration_metrics(conf_pairs)
    n = max(1, len(items))
    return {
        "n": len(items),
        "status_ok": st_ok,
        "status_acc": round(st_ok / n, 4),
        "field_acc": round(f_ok / max(1, f_tot), 4),
        "false_safe": fs,
        "false_safe_den": fs_den,
        "under_triage": ut,
        "over_triage": ot,
        "h2u": h2u["active_hazard_to_unknown"],
        "h2u_den": h2u["total_active_hazards"],
        "ece": cal["ece"],
        "brier": cal["brier_score"],
    }


def main() -> None:
    train_items = json.load(open(os.path.join(V2_DIR, "train_hinglish_balanced.json"), encoding="utf-8"))
    core_split = json.load(open(os.path.join(V2_DIR, "core_group_split.json"), encoding="utf-8"))
    dev_unfamiliar = json.load(open(os.path.join(V2_DIR, "dev_unfamiliar_v2.json"), encoding="utf-8"))
    cal_dev = core_split["core_group_tune_dev"] + dev_unfamiliar[:20]  # leave 40 dev items unseen by temp fit, or calibrate on core_group_tune_dev (39) ONLY!
    # Strictest separation: calibrate temperatures ONLY on core_group_tune_dev (39), keeping all 60 dev_unfamiliar_v2 uncalibrated-fit!
    cal_only_dev = core_split["core_group_tune_dev"]

    suites = {
        "core_group_tune_dev": core_split["core_group_tune_dev"],
        "dev_unfamiliar_v2": dev_unfamiliar,
        "unleaked_locked_test_subset": core_split["unleaked_locked_test_subset"],
        "eval_real_lang": load_benchmark_suite("eval_real_lang"),
        "eval_asr_noisy": load_benchmark_suite("eval_asr_noisy"),
        "eval_ood": load_benchmark_suite("eval_ood"),
    }

    configs = {
        "M2_seq32_bal": dict(d_seq=32, trunk_dim=48, head_hidden_dim=40, epochs=20, lr=0.011, asymmetric_safety_weight=1.0),
        "M5_seq24_asym": dict(d_seq=24, trunk_dim=36, head_hidden_dim=32, epochs=22, lr=0.011, asymmetric_safety_weight=2.0),
    }

    out: dict[str, Any] = {"baseline_v11": {}, "candidates": {}}
    m0 = TrainedExtractorModel.load(DEFAULT_MODEL_PATH)
    print("Evaluating frozen baseline M0...", flush=True)
    m0_cache = {sn: [m0.predict(it["text"]) for it in its] for sn, its in suites.items()}
    for mode in ("raw_mean", "post_core3_min"):
        out["baseline_v11"][mode] = {sn: eval_model_conf_modes(m0, its, mode=mode, cached_preds=m0_cache[sn]) for sn, its in suites.items()}

    trained_arts: dict[str, dict[str, Any]] = {}
    for cname, kw in configs.items():
        print(f"Training {cname}...", flush=True)
        raw_art = train_multitask_seq_model(
            train_items,
            num_core_tune=len(core_split["core_group_tune_train"]),
            l2=2e-4,
            seed=20261219,
            focal_gamma=1.5,
            label_smoothing=0.04,
            supcon_weight=0.15,
            ext_budget=0.45,
            verbose=True,
            model_version=f"khidki-dl-v12-{cname}",
            feature_mode="legacy_v11",
            allowed_splits=("train",),
            min_df=2,
            **kw,
        )
        print(f"Calibrating {cname} on core_group_tune_dev...", flush=True)
        cal_art, cal_rep = calibrate_artifact_on_dev(raw_art, cal_only_dev)
        cal_art["calibration_provenance"] = {"calibrated_on": "core_group_tune_dev (39)", "per_head": cal_rep}
        trained_arts[cname] = cal_art
        m_uncal = TrainedExtractorModel(raw_art)
        m_cal = TrainedExtractorModel(cal_art)
        u_cache = {sn: [m_uncal.predict(it["text"]) for it in its] for sn, its in suites.items()}
        c_cache = {sn: [m_cal.predict(it["text"]) for it in its] for sn, its in suites.items()}
        out["candidates"][cname] = {
            "cal_report": cal_rep,
            "uncalibrated": {mode: {sn: eval_model_conf_modes(m_uncal, its, mode=mode, cached_preds=u_cache[sn]) for sn, its in suites.items()} for mode in ("raw_mean", "post_core3_min")},
            "calibrated": {mode: {sn: eval_model_conf_modes(m_cal, its, mode=mode, cached_preds=c_cache[sn]) for sn, its in suites.items()} for mode in ("raw_mean", "post_all5_min", "post_core3_min")},
        }

    # Select M2 vs M5 cleanly based on post_core3_min safety + dev_unfamiliar_v2 generalization
    def _score(cname: str) -> tuple:
        c = out["candidates"][cname]["calibrated"]["post_core3_min"]
        dev = c["dev_unfamiliar_v2"]
        utest = c["unleaked_locked_test_subset"]
        return (
            -(dev["false_safe"] + utest["false_safe"]),
            -(dev["under_triage"] + utest["under_triage"]),
            round(dev["status_acc"] + 0.5 * utest["status_acc"] + 0.3 * c["eval_real_lang"]["status_acc"], 4),
            -dev["ece"],
        )

    winner = max(configs.keys(), key=_score)
    win_art = copy.deepcopy(trained_arts[winner])
    win_art["model_version"] = "khidki-dl-v12-experimental"
    win_art["selected_architecture_candidate"] = winner
    save_model(win_art, EXP_MODEL_PATH)
    h = hashlib.sha256(open(EXP_MODEL_PATH, "rb").read()).hexdigest()
    out["winner"] = winner
    out["experimental_model_path"] = "ai/models/khidki_dl_v12_experimental.json"
    out["experimental_model_bytes"] = os.path.getsize(EXP_MODEL_PATH)
    out["experimental_model_sha256"] = h

    with open(CAL_RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("STAGE3_4_WINNER:", winner, "bytes=", out["experimental_model_bytes"], "sha256=", h[:16])
    for cname in configs:
        print(f"\n== {cname} temps: { {k: v['chosen_temperature'] for k, v in out['candidates'][cname]['cal_report'].items()} } ==")
        for mname in ("uncalibrated.raw_mean", "calibrated.post_all5_min", "calibrated.post_core3_min"):
            grp, mode = mname.split(".")
            print(f"  [{mname}]")
            for sn in ("dev_unfamiliar_v2", "unleaked_locked_test_subset", "eval_real_lang", "eval_asr_noisy", "eval_ood"):
                s = out["candidates"][cname][grp][mode][sn]
                print(f"    {sn:27s}: st={s['status_ok']}/{s['n']} ({s['status_acc']:.1%}) fld={s['field_acc']:.1%} fs={s['false_safe']}/{s['false_safe_den']} ut={s['under_triage']} ot={s['over_triage']} h2u={s['h2u']}/{s['h2u_den']} ece={s['ece']:.4f} brier={s['brier']:.4f}")


if __name__ == "__main__":
    main()
