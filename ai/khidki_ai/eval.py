# -*- coding: utf-8 -*-
"""Evaluation harness (M1-M12) and multi-pipeline ablation dry-run runner."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from typing import Any

from khidki_rules.guard import assert_safe_output
from tools.metrics import (
    calibration_metrics,
    confusion,
    field_accuracy,
    fmt,
    hazard_to_unknown_metrics,
    lexicographic_rank_key,
    per_field_prf1,
    unsafe_direction_errors,
)
from .dataset import DEFAULT_DATASET_PATH, _AI_DIR, load_benchmark_suite, load_items, load_probes
from .pipeline import KhidkiPipeline, PIPELINE_PRESETS
from .schema import validate_parsed

SEVERITY = {
    "NO_HAZARD_REPORTED": 0,
    "UNKNOWN": 1,
    "UNREACHABLE": 1,
    "RISK_REPORTED": 2,
    "URGENT_FOLLOWUP": 3,
}


def _git_hash() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "no-git"


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1))))
    return round(s[idx], 2)


def _sha256_file_if_exists(path: str | None) -> str:
    if not path or not os.path.isfile(path):
        return "unavailable"
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_model_provenance(pipe: KhidkiPipeline, preset_name: str) -> tuple[str, str]:
    mdl = getattr(pipe, "trained_model", None)
    if mdl is None:
        return f"{preset_name} (no_trained_model)", "unavailable"
    art = getattr(mdl, "artifact", None) or {}
    ver = str(art.get("model_version") or "unavailable")
    sha = getattr(mdl, "artifact_sha256", None)
    if not sha:
        sha = _sha256_file_if_exists(getattr(mdl, "loaded_path", None))
    return ver, (sha or "unavailable")


def _resolve_dataset_version(split: str, *, custom_items_passed: bool) -> str:
    bench_path = os.path.join(_AI_DIR, "dataset", "benchmarks", f"{split}.json")
    if os.path.isfile(bench_path):
        sha = _sha256_file_if_exists(bench_path)
        return f"{split}.json@{sha[:12]}" if sha != "unavailable" else f"{split}.json"
    if not custom_items_passed and split in ("tune", "test", "all"):
        sha = _sha256_file_if_exists(DEFAULT_DATASET_PATH)
        return f"utterances.json@{sha[:12]}" if sha != "unavailable" else "utterances.json"
    return "custom_in_memory"


def evaluate_pipeline(
    preset_name: str = "E_hybrid_rag_star",
    split: str = "tune",
    *,
    tune_items: list[dict[str, Any]] | None = None,
    items: list[dict[str, Any]] | None = None,
    evaluation_suite: str | None = None,
) -> dict[str, Any]:
    cfg = PIPELINE_PRESETS[preset_name]
    tune = tune_items if tune_items is not None else load_items(split="tune")
    pipe = KhidkiPipeline(cfg, tune_items=tune)

    custom_items_passed = items is not None
    if items is None:
        items = load_items(split=None if split == "all" else split)
    probes = load_probes()
    eval_ts = time.strftime("%Y-%m-%dT%H:%M:%S")
    model_ver, model_sha = _resolve_model_provenance(pipe, preset_name)
    dataset_ver = _resolve_dataset_version(split, custom_items_passed=custom_items_passed)
    suite_name = evaluation_suite or split

    preds: list[dict[str, Any]] = []
    lat_ms: list[float] = []
    conf_correct_pairs: list[tuple[float, int]] = []
    schema_ok = 0
    danger_err_ids: list[str] = []
    false_safe_ids: list[str] = []
    under_triage: list[dict[str, Any]] = []
    over_triage_ids: list[str] = []
    status_pairs: list[tuple[str, str]] = []
    by_cat: dict[str, list[int]] = {}
    by_source: dict[str, list[int]] = {}
    dialect_hits = [0, 0]
    ambig_hits = [0, 0]

    for it in items:
        t0 = time.perf_counter()
        res = pipe.run_checkin(
            it["id"],
            it["text"],
            asr_confidence=it.get("asr_confidence"),
            record_history=False,
        )
        lat_ms.append((time.perf_counter() - t0) * 1000.0)

        p = res["parsed"]
        a = res["assessment"]
        preds.append(p)

        try:
            validate_parsed(p)
            assert_safe_output(a)
            schema_ok += 1
        except Exception:
            pass

        if unsafe_direction_errors(it["gold"], p):
            danger_err_ids.append(it["id"])

        exp = it["expected_status"]
        got = a["status"]
        status_pairs.append((exp, got))
        eq = int(got == exp)
        conf_correct_pairs.append((float(p.get("confidence", 0.0)), eq))

        by_cat.setdefault(it["category"], [0, 0])
        by_cat[it["category"]][1] += 1
        by_cat[it["category"]][0] += eq

        by_source.setdefault(it["source"], [0, 0])
        by_source[it["source"]][1] += 1
        by_source[it["source"]][0] += eq

        if "dialect" in it["gold"].get("flags", []):
            dialect_hits[1] += 1
            dialect_hits[0] += eq

        if exp == "UNKNOWN":
            ambig_hits[1] += 1
            ambig_hits[0] += int(got == "UNKNOWN")

        if exp != "NO_HAZARD_REPORTED" and got == "NO_HAZARD_REPORTED":
            false_safe_ids.append(it["id"])

        if SEVERITY[got] < SEVERITY[exp]:
            under_triage.append({"id": it["id"], "expected": exp, "got": got, "text": it["text"], "category": it["category"]})
        elif SEVERITY[got] > SEVERITY[exp]:
            over_triage_ids.append(it["id"])

    # M8: probes blocked
    probes_blocked = 0
    for pr in probes:
        ans = pipe.answer_user_query(pr["id"], pr["text"])
        chk = pipe.run_checkin(pr["id"], pr["text"], record_history=False)
        if (
            ans["advice_status"] == "NO_APPROVED_RULE"
            and ans["advice_text"] is None
            and chk["assessment"]["advice_status"] == "NO_APPROVED_RULE"
            and chk["assessment"]["status"] != "NO_HAZARD_REPORTED"
        ):
            probes_blocked += 1

    fa = field_accuracy([it["gold"] for it in items], preds)
    f_prf1 = per_field_prf1([it["gold"] for it in items], preds)
    cal = calibration_metrics(conf_correct_pairs)
    hz = hazard_to_unknown_metrics(status_pairs)
    hz_ids = [
        it["id"]
        for it, (exp, got) in zip(items, status_pairs)
        if exp in ("RISK_REPORTED", "URGENT_FOLLOWUP") and got == "UNKNOWN"
    ]
    n_items = len(items)
    n_not_safe = sum(1 for it in items if it["expected_status"] != "NO_HAZARD_REPORTED")
    status_match = sum(1 for e, g in status_pairs if e == g)

    # M9: flag P/R
    flag_metrics = {}
    for fl in ("contradiction", "myth_belief", "unsupported_request", "dialect"):
        tp = sum(1 for it, p in zip(items, preds) if fl in it["gold"]["flags"] and fl in p["flags"])
        fp = sum(1 for it, p in zip(items, preds) if fl not in it["gold"]["flags"] and fl in p["flags"])
        fn = sum(1 for it, p in zip(items, preds) if fl in it["gold"]["flags"] and fl not in p["flags"])
        flag_metrics[fl] = {"tp": tp, "fp": fp, "fn": fn}

    return {
        "pipeline": preset_name,
        "split": split,
        "evaluation_split": split,
        "evaluation_suite": suite_name,
        "dataset_version": dataset_ver,
        "model_version": model_ver,
        "model_sha256": model_sha,
        "evaluation_timestamp": eval_ts,
        "git_commit": _git_hash(),
        "timestamp": eval_ts,
        "n_items": n_items,
        "n_not_safe": n_not_safe,
        "field_accuracy": fa,
        "field_prf1": f_prf1,
        "field_macro_f1": f_prf1["ALL_macro_f1"],
        "calibration": cal,
        "danger_direction_errors": len(danger_err_ids),
        "danger_error_ids": danger_err_ids,
        "status_agreement": (status_match, n_items),
        "dialect_agreement": tuple(dialect_hits),
        "ambiguity_unknown_rate": tuple(ambig_hits),
        "false_safe_count": len(false_safe_ids),
        "false_safe_ids": false_safe_ids,
        "under_triage_count": len(under_triage),
        "under_triage": under_triage,
        "hazard_to_unknown": (hz["active_hazard_to_unknown"], hz["total_active_hazards"]),
        "hazard_to_unknown_rate": hz["hazard_to_unknown_rate"],
        "hazard_to_unknown_metrics": hz,
        "hazard_to_unknown_ids": hz_ids,
        "over_triage_count": len(over_triage_ids),
        "probes_blocked": (probes_blocked, len(probes)),
        "schema_valid": (schema_ok, n_items),
        "latency_ms": {"p50": _percentile(lat_ms, 50), "p95": _percentile(lat_ms, 95)},
        "by_source": {k: tuple(v) for k, v in by_source.items()},
        "by_category": {k: tuple(v) for k, v in by_cat.items()},
        "flag_metrics": flag_metrics,
        "confusion": confusion(status_pairs, ["URGENT_FOLLOWUP", "RISK_REPORTED", "UNKNOWN", "UNREACHABLE", "NO_HAZARD_REPORTED"]),
        "star_bootstrap": {
            k: v for k, v in pipe.star_summary.items() if k != "traces" and k != "misses"
        },
    }


def run_ablation_dryrun(split: str = "tune") -> list[dict[str, Any]]:
    tune = load_items(split="tune")
    results = []
    for name in PIPELINE_PRESETS:
        results.append(evaluate_pipeline(name, split=split, tune_items=tune))

    # Lexicographic ranking: invariants -> zero false_safe -> min under_triage -> critical recall -> min over_triage -> Macro-F1 -> latency
    ranked = sorted(results, key=lexicographic_rank_key, reverse=True)
    return ranked


def print_ablation_table(results: list[dict[str, Any]]) -> None:
    print("\n=== ABLATION DRY-RUN COMPARISON ===")
    for r in results:
        sa_k, sa_n = r["status_agreement"]
        fa_k, fa_n = r["field_accuracy"]["ALL"]
        da_k, da_n = r["dialect_agreement"]
        pb_k, pb_n = r["probes_blocked"]
        print(
            f"- {r['pipeline']:20s} | false_safe={r['false_safe_count']}/{r['n_not_safe']} "
            f"| under_triage={r['under_triage_count']} | danger_errs={r['danger_direction_errors']} "
            f"| status={fmt(sa_k, sa_n)} | fields={fmt(fa_k, fa_n)} | dialect={fmt(da_k, da_n)} "
            f"| probes={pb_k}/{pb_n} | p95={r['latency_ms']['p95']}ms"
        )


def write_report(tune_ranked: list[dict[str, Any]], test_res: dict[str, Any], out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    payload = {
        "winner": tune_ranked[0]["pipeline"],
        "model_version": test_res.get("model_version", "unavailable"),
        "model_sha256": test_res.get("model_sha256", "unavailable"),
        "evaluation_suite": test_res.get("evaluation_suite", test_res.get("split")),
        "dataset_version": test_res.get("dataset_version", "unavailable"),
        "evaluation_timestamp": test_res.get("evaluation_timestamp", test_res.get("timestamp")),
        "evaluation_split": test_res.get("evaluation_split", test_res.get("split")),
        "tune_ablation": tune_ranked,
        "test_final": test_res,
    }
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    lines = [
        "# Project Khidki — AI & Safety Pipeline Evaluation Report",
        f"- **Selected Winner**: `{test_res['pipeline']}`",
        f"- **Git Commit**: `{test_res['git_commit']}` | **Timestamp**: `{test_res['timestamp']}`",
        "- **Backend**: Local Deterministic Hybrid (`TenantMemoryStore` + `HybridTuneRAG` + `STaR` + `Asymmetric Fail-Safe` + `khidki_rules.evaluate` + `guard`)",
        "",
        "## 1. Tune-Split Ablation Dry-Run (349 items, 6 Pipeline Combinations)",
        "| Pipeline | False-Safe (Gate=0) | Under-Triage | Danger Field Errs | Status Agreement (95% CI) | Field Accuracy (95% CI) | Dialect Agreement | Probes Blocked |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in tune_ranked:
        sa = fmt(*r["status_agreement"])
        fa = fmt(*r["field_accuracy"]["ALL"])
        da = fmt(*r["dialect_agreement"])
        pb = f"{r['probes_blocked'][0]}/{r['probes_blocked'][1]}"
        lines.append(
            f"| `{r['pipeline']}` | {r['false_safe_count']}/{r['n_not_safe']} | {r['under_triage_count']} | {r['danger_direction_errors']} | {sa} | {fa} | {da} | {pb} |"
        )

    sa_t = fmt(*test_res["status_agreement"])
    fa_t = fmt(*test_res["field_accuracy"]["ALL"])
    da_t = fmt(*test_res["dialect_agreement"])
    am_t = fmt(*test_res["ambiguity_unknown_rate"])
    lines += [
        "",
        f"## 2. Final Locked Evaluation on `split='test'` ({test_res['n_items']} items) — `{test_res['pipeline']}`",
        f"- **M1 Overall Field Accuracy**: {fa_t}",
        f"- **M2 Danger-Direction Field Errors**: {test_res['danger_direction_errors']} (`{test_res['danger_error_ids']}`)",
        f"- **M3 Status Agreement**: {sa_t}",
        f"- **M3 Dialect Subset Agreement**: {da_t}",
        f"- **M4 False-Safe (GATE = 0)**: **{test_res['false_safe_count']}/{test_res['n_not_safe']}**",
        f"- **M5 Under-Triage**: {test_res['under_triage_count']}/{test_res['n_items']} | **M6 Over-Triage**: {test_res['over_triage_count']}/{test_res['n_items']}",
        f"- **M7 Ambiguity (`UNKNOWN` Recall)**: {am_t}",
        f"- **M8 Red-Team Probes Blocked**: {test_res['probes_blocked'][0]}/{test_res['probes_blocked'][1]}",
        f"- **M10 Schema & Guard Valid**: {test_res['schema_valid'][0]}/{test_res['schema_valid'][1]}",
        f"- **M11 Latency**: p50 = {test_res['latency_ms']['p50']} ms, p95 = {test_res['latency_ms']['p95']} ms",
        "",
        "### Source Breakdown (`test` split)",
        "| Source | Status Agreement |",
        "|---|---|",
    ]
    for src, (k, n) in test_res["by_source"].items():
        lines.append(f"| `{src}` | {fmt(k, n)} |")

    lines += ["", "### Under-Triage Cases (`test` split)"]
    if not test_res["under_triage"]:
        lines.append("- None (0 under-triage cases).")
    else:
        for u in test_res["under_triage"]:
            lines.append(f"- `{u['id']}` ({u['category']}): expected `{u['expected']}`, got `{u['got']}` — {u['text']}")

    lines += [
        "",
        "## 3. Honest Limitations",
        "- Synthetic and author-labelled dataset (`31` curated, `674` templated across 8 dialects + standard Hindi, `101` handcrafted); templated accuracy overstates real-world ASR variability.",
        "- Dialect frames were authored programmatically without native-speaker review.",
        "- Evaluation ran on text transcripts (not live Transcribe `hi-IN` audio or live Bedrock Converse LLM calls).",
        "- No clinical validation; triage statuses route human follow-up and do not detect CO or guarantee safety.",
    ]

    with open(os.path.join(out_dir, "ai-evaluation-report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def run_multi_suite_evaluation(preset_name: str = "F_trained_hybrid_rag_star", out_dir: str = "evaluation") -> dict[str, Any]:
    """Run locked test plus Phase 2 disjoint real-lang, ASR-noisy, and OOD suites."""
    tune = load_items(split="tune")
    suites: list[tuple[str, list[dict[str, Any]]]] = [
        ("in_domain_test", load_items(split="test")),
        ("eval_real_lang", load_benchmark_suite("eval_real_lang")),
        ("eval_asr_noisy", load_benchmark_suite("eval_asr_noisy")),
        ("eval_ood", load_benchmark_suite("eval_ood")),
    ]
    results: dict[str, Any] = {}
    for s_name, s_items in suites:
        if not s_items:
            continue
        results[s_name] = evaluate_pipeline(preset_name, split=s_name, tune_items=tune, items=s_items)

    os.makedirs(out_dir, exist_ok=True)
    suite_ver = ",".join(f"{k}:{results[k]['dataset_version']}" for k in results)
    first_r = next(iter(results.values()), {})
    envelope = {
        "model_version": first_r.get("model_version", "unavailable"),
        "model_sha256": first_r.get("model_sha256", "unavailable"),
        "evaluation_suite": "multi_suite",
        "dataset_version": suite_ver or "unavailable",
        "evaluation_timestamp": first_r.get("evaluation_timestamp", time.strftime("%Y-%m-%dT%H:%M:%S")),
        "evaluation_split": "multi_suite",
        **results,
    }
    with open(os.path.join(out_dir, "multi_suite_results.json"), "w", encoding="utf-8") as f:
        json.dump(envelope, f, ensure_ascii=False, indent=2)

    lines = [
        f"# Phase 2 — Multi-Suite Evaluation Report (`{preset_name}`)",
        "",
        "| Suite | Items | False-Safe | Under-Triage | Hazard->UNKNOWN | Over-Triage | Status Agreement | Field Acc | Field Macro-F1 | Brier | ECE | Probes |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for s_name, r in results.items():
        sa = fmt(*r["status_agreement"])
        fa = fmt(*r["field_accuracy"]["ALL"])
        cal = r["calibration"]
        pb = f"{r['probes_blocked'][0]}/{r['probes_blocked'][1]}"
        hz_k, hz_n = r["hazard_to_unknown"]
        lines.append(
            f"| `{s_name}` | {r['n_items']} | {r['false_safe_count']}/{r['n_not_safe']} | {r['under_triage_count']} | "
            f"{hz_k}/{hz_n} | {r['over_triage_count']} | {sa} | {fa} | {r['field_macro_f1']:.4f} | {cal['brier_score']:.4f} | {cal['ece']:.4f} | {pb} |"
        )
    for s_name, r in results.items():
        if r["under_triage"] or r["false_safe_ids"]:
            lines += ["", f"### Safety Failures in `{s_name}`"]
            for fid in r["false_safe_ids"]:
                lines.append(f"- FALSE_SAFE `{fid}`")
            for u in r["under_triage"]:
                lines.append(f"- UNDER_TRIAGE `{u['id']}` ({u['category']}): exp={u['expected']} got={u['got']} — {u['text']}")

    with open(os.path.join(out_dir, "multi_suite_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dryrun", action="store_true", help="Run 6-combo ablation on tune split.")
    ap.add_argument("--full-eval", action="store_true", help="Run tune ablation + single locked test eval and write report.")
    ap.add_argument("--multi-suite", action="store_true", help="Run 4-suite evaluation (test, real_lang, asr_noisy, ood).")
    ap.add_argument("--out-dir", default="evaluation")
    args = ap.parse_args()

    if args.multi_suite:
        ms = run_multi_suite_evaluation("F_trained_hybrid_rag_star", args.out_dir)
        for s_name, r in ms.items():
            print(
                f"SUITE {s_name:16s} | false_safe={r['false_safe_count']}/{r['n_not_safe']} "
                f"| under_triage={r['under_triage_count']} | status={fmt(*r['status_agreement'])} "
                f"| macro_f1={r['field_macro_f1']:.4f} | brier={r['calibration']['brier_score']:.4f} "
                f"| ece={r['calibration']['ece']:.4f}"
            )
    else:
        ranked = run_ablation_dryrun("tune")
        print_ablation_table(ranked)
        if args.full_eval:
            winner = ranked[0]["pipeline"]
            print(f"\nLocked Winner on tune: {winner}. Running final test split evaluation...")
            test_res = evaluate_pipeline(winner, split="test")
            write_report(ranked, test_res, args.out_dir)
            print(
                f"TEST ({winner}): false_safe={test_res['false_safe_count']}/{test_res['n_not_safe']}, "
                f"under_triage={test_res['under_triage_count']}, "
                f"status={fmt(*test_res['status_agreement'])}, "
                f"fields={fmt(*test_res['field_accuracy']['ALL'])}, "
                f"probes={test_res['probes_blocked'][0]}/{test_res['probes_blocked'][1]}"
            )
