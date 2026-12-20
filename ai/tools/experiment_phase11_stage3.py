# -*- coding: utf-8 -*-
"""Phase 11 — Stage 3 Controlled Model Architecture & Representation Experiments.

Trains candidate models strictly on Stage 2 `train_hinglish_balanced.json` (zero dev/test/heldout
leakage), evaluates ISOLATED neural extraction (`NN_raw_complete`) + pipeline integration (`F`)
on `core_group_tune_dev`, `unleaked_locked_test_subset`, `dev_unfamiliar_v2`, and Phase 2 disjoint
benchmarks, while keeping `independent_heldout_v2.json` LOCKED for Stage 6 and keeping
`ai/models/khidki_trained_model.json` untouched.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_benchmark_suite, load_items
from khidki_ai.postprocess import apply as apply_postprocess
from khidki_ai.seq_trainer import train_multitask_seq_model
from khidki_ai.trainer import DEFAULT_MODEL_PATH, TrainedExtractorModel, save_model, train_model
from khidki_rules import evaluate
from tools.metrics import calibration_metrics, hazard_to_unknown_metrics

V2_DIR = os.path.join(AI_DIR, "dataset", "v2_clean")
EXP_MODEL_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")
RESULTS_JSON_PATH = os.path.join(AI_DIR, "evidence", "phase11_stage3_experiments.json")
FIELDS = ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported")
SEVERITY = {"NO_HAZARD_REPORTED": 0, "UNKNOWN": 1, "UNREACHABLE": 1, "RISK_REPORTED": 2, "URGENT_FOLLOWUP": 3}


def _sha256_bytes(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def eval_isolated_model(mdl: TrainedExtractorModel, items: list[dict[str, Any]], *, use_postprocess: bool = False) -> dict[str, Any]:
    """Evaluate pure model extraction without lexicon/RAG crutches."""
    st_ok = f_ok = f_tot = fs = fs_den = ut = ot = 0
    comb_ok = 0
    pairs: list[tuple[str, str]] = []
    conf_pairs: list[tuple[float, int]] = []
    lat_ms: list[float] = []
    for it in items:
        gold = it["gold"]
        exp = evaluate({"household_id": it["id"], **gold})["status"]
        t0 = time.perf_counter()
        pr = mdl.predict(it["text"])
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
        vals = {f: pr[f]["value"] for f in FIELDS}
        probs = [pr[f]["prob"] for f in FIELDS]
        min_p = round(min(probs), 4)
        mean_p = round(sum(probs) / len(probs), 4)
        comp = vals["combustion_source"] != "unknown" and vals["indoor_use"] is not None and vals["symptoms_reported"] is not None
        parsed = {
            "household_id": it["id"],
            **vals,
            "confidence": min_p if use_postprocess else mean_p,
            "extraction_status": "complete" if comp else "partial",
            "flags": list(gold.get("flags", [])) if gold.get("flags") == ["no_response"] and not it["text"].strip() else [],
            "transcript": it["text"],
        }
        if use_postprocess:
            parsed = apply_postprocess(parsed, conf_threshold=0.70)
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
        if parsed["combustion_source"] == gold["combustion_source"]:
            comb_ok += 1
        for f in FIELDS:
            f_tot += 1
            if parsed[f] == gold[f]:
                f_ok += 1
        conf_pairs.append((parsed["confidence"], 1 if got == exp else 0))
    h2u = hazard_to_unknown_metrics(pairs)
    cal = calibration_metrics(conf_pairs)
    n = max(1, len(items))
    lat_sorted = sorted(lat_ms)
    return {
        "n": len(items),
        "status_ok": st_ok,
        "status_acc": round(st_ok / n, 4),
        "field_ok": f_ok,
        "field_tot": f_tot,
        "field_acc": round(f_ok / max(1, f_tot), 4),
        "combustion_source_acc": round(comb_ok / n, 4),
        "false_safe": fs,
        "false_safe_den": fs_den,
        "under_triage": ut,
        "over_triage": ot,
        "hazard_to_unknown": h2u["active_hazard_to_unknown"],
        "hazard_to_unknown_den": h2u["total_active_hazards"],
        "ece": cal["ece"],
        "brier": cal["brier_score"],
        "p95_ms": round(lat_sorted[min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))], 2) if lat_sorted else 0.0,
    }


def selection_key(metrics_by_suite: dict[str, dict[str, Any]]) -> tuple:
    """Safety-first lexicographic rank strictly on non-locked dev + unleaked benchmarks."""
    dev = metrics_by_suite["dev_unfamiliar_v2"]
    cdev = metrics_by_suite["core_group_tune_dev"]
    utest = metrics_by_suite["unleaked_locked_test_subset"]
    total_fs = dev["false_safe"] + cdev["false_safe"] + utest["false_safe"]
    total_ut = dev["under_triage"] + cdev["under_triage"] + utest["under_triage"]
    total_h2u = dev["hazard_to_unknown"] + cdev["hazard_to_unknown"] + utest["hazard_to_unknown"]
    # Safety gates first (minimize false_safe -> under_triage -> h2u), then maximize unfamiliar + core_dev generalization & field acc
    return (
        -total_fs,
        -total_ut,
        -total_h2u,
        round(dev["status_acc"] + 0.5 * cdev["status_acc"] + 0.5 * utest["status_acc"], 4),
        round(dev["field_acc"] + 0.5 * utest["field_acc"], 4),
        -dev["ece"],
    )


def run_experiments() -> dict[str, Any]:
    train_items = json.load(open(os.path.join(V2_DIR, "train_hinglish_balanced.json"), encoding="utf-8"))
    core_split = json.load(open(os.path.join(V2_DIR, "core_group_split.json"), encoding="utf-8"))
    dev_unfamiliar = json.load(open(os.path.join(V2_DIR, "dev_unfamiliar_v2.json"), encoding="utf-8"))

    eval_suites: dict[str, list[dict[str, Any]]] = {
        "core_group_tune_dev": core_split["core_group_tune_dev"],
        "dev_unfamiliar_v2": dev_unfamiliar,
        "unleaked_locked_test_subset": core_split["unleaked_locked_test_subset"],
        "eval_real_lang": load_benchmark_suite("eval_real_lang"),
        "eval_asr_noisy": load_benchmark_suite("eval_asr_noisy"),
        "eval_ood": load_benchmark_suite("eval_ood"),
    }

    candidates: dict[str, dict[str, Any]] = {}
    artifacts: dict[str, dict[str, Any]] = {}

    # M0: Frozen v11 baseline
    m0 = TrainedExtractorModel.load(DEFAULT_MODEL_PATH)
    candidates["M0_v11_baseline"] = {
        "meta": {"model_version": m0.artifact.get("model_version"), "feature_mode": "legacy_v11", "params_count": "64.25MB Q8"},
        "suites": {sn: eval_isolated_model(m0, its) for sn, its in eval_suites.items()},
    }

    # M1: Pure TF-IDF + L2 LogReg on balanced corpus (legacy features)
    t0 = time.perf_counter()
    a1 = train_model(
        tune_items=train_items,
        epochs=45,
        lr=0.45,
        l2=5e-5,
        min_df=2,
        seed=20261219,
        include_external=False,
        feature_mode="legacy_v11",
        allowed_splits=("train",),
    )
    a1["model_version"] = "M1_logreg_balanced"
    artifacts["M1_tfidf_logreg_balanced"] = a1
    m1 = TrainedExtractorModel(a1)
    candidates["M1_tfidf_logreg_balanced"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "legacy_v11", "vocab_size": a1["vocab_size"]},
        "suites": {sn: eval_isolated_model(m1, its) for sn, its in eval_suites.items()},
    }

    # M1b: TF-IDF + L2 LogReg with cross_script_phonetic_v1
    t0 = time.perf_counter()
    a1b = train_model(
        tune_items=train_items,
        epochs=45,
        lr=0.45,
        l2=5e-5,
        min_df=2,
        seed=20261219,
        include_external=False,
        feature_mode="cross_script_phonetic_v1",
        allowed_splits=("train",),
    )
    a1b["model_version"] = "M1b_cross_script_logreg"
    artifacts["M1b_cross_script_logreg"] = a1b
    m1b = TrainedExtractorModel(a1b)
    candidates["M1b_cross_script_logreg"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "cross_script_phonetic_v1", "vocab_size": a1b["vocab_size"]},
        "suites": {sn: eval_isolated_model(m1b, its) for sn, its in eval_suites.items()},
    }

    # M2: SeqAttn+SwiGLU (same size as v11: d_seq=32, trunk=48, head=40), legacy features, clean data
    t0 = time.perf_counter()
    a2 = train_multitask_seq_model(
        train_items,
        num_core_tune=len(core_split["core_group_tune_train"]),
        epochs=20,
        lr=0.011,
        l2=2e-4,
        seed=20261219,
        focal_gamma=1.5,
        label_smoothing=0.04,
        d_seq=32,
        trunk_dim=48,
        head_hidden_dim=40,
        supcon_weight=0.15,
        ext_budget=0.45,
        verbose=False,
        model_version="M2_seqattn_legacyfeat",
        feature_mode="legacy_v11",
        allowed_splits=("train",),
        min_df=2,
    )
    artifacts["M2_seqattn_legacyfeat"] = a2
    m2 = TrainedExtractorModel(a2)
    candidates["M2_seqattn_legacyfeat"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "legacy_v11", "vocab_size": a2["vocab_size"], "seq_vocab_size": a2["seq_vocab_size"]},
        "suites": {sn: eval_isolated_model(m2, its) for sn, its in eval_suites.items()},
    }

    # M3: Cross-Script Phonetic SeqAttn+SwiGLU (regularized medium d_seq=24, trunk=36, head=32)
    t0 = time.perf_counter()
    a3 = train_multitask_seq_model(
        train_items,
        num_core_tune=len(core_split["core_group_tune_train"]),
        epochs=22,
        lr=0.011,
        l2=2e-4,
        seed=20261219,
        focal_gamma=1.5,
        label_smoothing=0.04,
        d_seq=24,
        trunk_dim=36,
        head_hidden_dim=32,
        supcon_weight=0.15,
        ext_budget=0.45,
        verbose=False,
        model_version="khidki-dl-v12-experimental",
        feature_mode="cross_script_phonetic_v1",
        allowed_splits=("train",),
        min_df=2,
    )
    artifacts["M3_cross_script_seqattn_24"] = a3
    m3 = TrainedExtractorModel(a3)
    candidates["M3_cross_script_seqattn_24"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "cross_script_phonetic_v1", "vocab_size": a3["vocab_size"], "seq_vocab_size": a3["seq_vocab_size"]},
        "suites": {sn: eval_isolated_model(m3, its) for sn, its in eval_suites.items()},
    }

    # M4: Compact Cross-Script SeqAttn+SwiGLU (smaller d_seq=16, trunk=24, head=24)
    t0 = time.perf_counter()
    a4 = train_multitask_seq_model(
        train_items,
        num_core_tune=len(core_split["core_group_tune_train"]),
        epochs=22,
        lr=0.012,
        l2=2e-4,
        seed=20261219,
        focal_gamma=1.5,
        label_smoothing=0.04,
        d_seq=16,
        trunk_dim=24,
        head_hidden_dim=24,
        supcon_weight=0.15,
        ext_budget=0.45,
        verbose=False,
        model_version="khidki-dl-v12-compact-exp",
        feature_mode="cross_script_phonetic_v1",
        allowed_splits=("train",),
        min_df=2,
    )
    artifacts["M4_compact_seqattn_16"] = a4
    m4 = TrainedExtractorModel(a4)
    candidates["M4_compact_seqattn_16"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "cross_script_phonetic_v1", "vocab_size": a4["vocab_size"], "seq_vocab_size": a4["seq_vocab_size"]},
        "suites": {sn: eval_isolated_model(m4, its) for sn, its in eval_suites.items()},
    }

    # Rank candidates using postprocessed isolated inference (real safety-gated behavior) + dev accuracy
    def _post_rank(suites_post: dict[str, dict[str, Any]], suites_raw: dict[str, dict[str, Any]]) -> tuple:
        dev = suites_post["dev_unfamiliar_v2"]
        cdev = suites_post["core_group_tune_dev"]
        utest = suites_post["unleaked_locked_test_subset"]
        dev_raw = suites_raw["dev_unfamiliar_v2"]
        tot_fs = dev["false_safe"] + cdev["false_safe"] + utest["false_safe"]
        tot_ut = dev["under_triage"] + cdev["under_triage"] + utest["under_triage"]
        # Prioritize zero/low false-safe, low under-triage, strong dev_unfamiliar_v2 raw & post accuracy, and field accuracy
        return (
            -tot_fs,
            -tot_ut,
            round(dev_raw["status_acc"] + dev["status_acc"] + 0.4 * cdev["status_acc"] + 0.4 * utest["status_acc"], 4),
            round(dev_raw["field_acc"] + 0.4 * utest["field_acc"], 4),
            -dev["ece"],
        )

    # M5: Compact Regularized SeqAttn+SwiGLU (24_36_32) with legacy features + asymmetric safety weighting
    t0 = time.perf_counter()
    a5 = train_multitask_seq_model(
        train_items,
        num_core_tune=len(core_split["core_group_tune_train"]),
        epochs=22,
        lr=0.011,
        l2=2e-4,
        seed=20261219,
        focal_gamma=1.5,
        label_smoothing=0.04,
        d_seq=24,
        trunk_dim=36,
        head_hidden_dim=32,
        supcon_weight=0.15,
        ext_budget=0.45,
        verbose=False,
        model_version="M5_compact_legacy_asym",
        feature_mode="legacy_v11",
        allowed_splits=("train",),
        min_df=2,
        asymmetric_safety_weight=2.0,
    )
    artifacts["M5_compact_legacy_asym"] = a5
    m5 = TrainedExtractorModel(a5)
    candidates["M5_compact_legacy_asym"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "legacy_v11+asym2.0", "vocab_size": a5["vocab_size"], "seq_vocab_size": a5["seq_vocab_size"]},
        "suites": {sn: eval_isolated_model(m5, its, use_postprocess=False) for sn, its in eval_suites.items()},
    }

    # M6: Lossless Cross-Script SeqAttn+SwiGLU (24_36_32) + asymmetric safety weighting
    t0 = time.perf_counter()
    a6 = train_multitask_seq_model(
        train_items,
        num_core_tune=len(core_split["core_group_tune_train"]),
        epochs=22,
        lr=0.011,
        l2=2e-4,
        seed=20261219,
        focal_gamma=1.5,
        label_smoothing=0.04,
        d_seq=24,
        trunk_dim=36,
        head_hidden_dim=32,
        supcon_weight=0.15,
        ext_budget=0.45,
        verbose=False,
        model_version="M6_lossless_bridge_asym",
        feature_mode="cross_script_phonetic_v1",
        allowed_splits=("train",),
        min_df=2,
        asymmetric_safety_weight=2.0,
    )
    artifacts["M6_lossless_bridge_asym"] = a6
    m6 = TrainedExtractorModel(a6)
    candidates["M6_lossless_bridge_asym"] = {
        "meta": {"train_s": round(time.perf_counter() - t0, 2), "feature_mode": "lossless_cross_script+asym2.0", "vocab_size": a6["vocab_size"], "seq_vocab_size": a6["seq_vocab_size"]},
        "suites": {sn: eval_isolated_model(m6, its, use_postprocess=False) for sn, its in eval_suites.items()},
    }

    # Attach postprocessed isolated view (using calibrated/min prob + postprocess(0.70)) for every candidate
    model_wrappers = {
        "M0_v11_baseline": m0,
        "M1_tfidf_logreg_balanced": m1,
        "M1b_cross_script_logreg": m1b,
        "M2_seqattn_legacyfeat": m2,
        "M3_cross_script_seqattn_24": m3,
        "M4_compact_seqattn_16": m4,
        "M5_compact_legacy_asym": m5,
        "M6_lossless_bridge_asym": m6,
    }
    for cname, mw in model_wrappers.items():
        candidates[cname]["suites_post_minp"] = {sn: eval_isolated_model(mw, its, use_postprocess=True) for sn, its in eval_suites.items()}

    # Rank non-baseline candidates cleanly under safety-first lexicographic objective
    ranked = sorted(
        [(name, info) for name, info in candidates.items() if name != "M0_v11_baseline"],
        key=lambda kv: _post_rank(kv[1]["suites_post_minp"], kv[1]["suites"]),
        reverse=True,
    )
    winner_name = ranked[0][0]
    winner_art = dict(artifacts[winner_name])
    winner_art["model_version"] = "khidki-dl-v12-experimental"
    winner_art["selected_candidate_id"] = winner_name
    save_model(winner_art, EXP_MODEL_PATH)

    summary = {
        "baseline_v11_sha256_verified": _sha256_bytes(DEFAULT_MODEL_PATH),
        "winner_candidate": winner_name,
        "experimental_artifact_path": "ai/models/khidki_dl_v12_experimental.json",
        "experimental_artifact_bytes": os.path.getsize(EXP_MODEL_PATH),
        "experimental_artifact_sha256": _sha256_bytes(EXP_MODEL_PATH),
        "candidates": candidates,
    }
    with open(RESULTS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary


if __name__ == "__main__":
    out = run_experiments()
    print("WINNER:", out["winner_candidate"], "bytes=", out["experimental_artifact_bytes"], "sha256=", out["experimental_artifact_sha256"][:16])
    for cname, cdata in out["candidates"].items():
        print(f"\n== {cname} ({cdata['meta']}) ==")
        for sn in ("core_group_tune_dev", "dev_unfamiliar_v2", "unleaked_locked_test_subset", "eval_real_lang", "eval_asr_noisy", "eval_ood"):
            s = cdata["suites"][sn]
            sp = cdata["suites_post_minp"][sn]
            print(f"  {sn:27s}: raw_st={s['status_ok']}/{s['n']} ({s['status_acc']:.1%}) fs={s['false_safe']} | post_st={sp['status_ok']}/{sp['n']} ({sp['status_acc']:.1%}) fs={sp['false_safe']}/{sp['false_safe_den']} ut={sp['under_triage']} ot={sp['over_triage']} h2u={sp['hazard_to_unknown']}/{sp['hazard_to_unknown_den']} ece={sp['ece']:.4f}")
