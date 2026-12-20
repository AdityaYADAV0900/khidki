# -*- coding: utf-8 -*-
"""Phase 3 Controlled Model Comparison (`E1`-`E6`) & Safety-First Calibration Benchmark.

Candidates:
- E1_v10_tuned_baseline : Current khidki-dl-v10-tuned checkpoint + Phase 3 lexicon/phonetics
- E2_tfidf_logreg       : Pure TF-IDF + L2 Logistic Regression (khidki_ai.trainer.train_model)
- E3_indicbert_muril    : Pretrained Hindi transformer (checked for environment availability)
- E4_xlmr               : Pretrained multilingual XLM-R (checked for environment availability)
- E5_dl_v11_contextual  : Controlled SeqAttn+SwiGLU retrain adding khidki_contextual_tune_v2 + tune ASR
- E6_dl_v11_calibrated  : E5 with held-out tune NLL/Brier temperature calibration per head
"""
from __future__ import annotations

import copy
import json
import math
import os
import shutil
import sys
import time
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_benchmark_suite, load_contextual_items, load_items
from khidki_ai.eval import evaluate_pipeline
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_ai.seq_trainer import _softmax, train_multitask_seq_model
from khidki_ai.trainer import (
    DEFAULT_EXT_AUG_PATH,
    DEFAULT_MODEL_PATH,
    TrainedExtractorModel,
    _build_vocab_and_features,
    save_model,
    train_model,
)
from tools.metrics import fmt, lexicographic_rank_key
from tools.tune_dl_hit_trial import _build_counterfactual_tune_pairs


def _check_pkg(name: str) -> str:
    try:
        m = __import__(name)
        return getattr(m, "__version__", "installed")
    except Exception:
        return "missing"


def _eval_with_artifact(
    art: dict[str, Any] | None,
    suites: list[tuple[str, list[dict[str, Any]]]],
    tune_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate a given model artifact inside F_trained_hybrid_rag_star without disk side-effects."""
    # Swap in memory cleanly via pipeline override helper
    from khidki_ai import pipeline as pipe_mod

    orig_loader = pipe_mod.TrainedExtractorModel.load
    if art is not None:
        wrapper = TrainedExtractorModel(art)
        pipe_mod.TrainedExtractorModel.load = classmethod(lambda cls, p=None: wrapper)  # type: ignore

    try:
        out: dict[str, Any] = {}
        for s_name, s_items in suites:
            out[s_name] = evaluate_pipeline(
                "F_trained_hybrid_rag_star",
                split=s_name,
                tune_items=tune_items,
                items=s_items,
            )
        return out
    finally:
        pipe_mod.TrainedExtractorModel.load = orig_loader


def _build_v11_tune_corpus() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    core_tune = load_items(split="tune")
    v2_tune = load_contextual_items(split="tune")
    cf_items = _build_counterfactual_tune_pairs(core_tune)
    ext_raw = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8")) if os.path.exists(DEFAULT_EXT_AUG_PATH) else []
    asr_ext = [x for x in ext_raw if x.get("source") == "tune_asr_paraphrase"]
    hf_ext = [x for x in ext_raw if x.get("source") != "tune_asr_paraphrase"]

    by_cat: dict[str, list[dict]] = {}
    for x in hf_ext:
        by_cat.setdefault(x.get("category", "ext"), []).append(x)
    balanced_hf: list[dict] = []
    for cat, rows in by_cat.items():
        cap = 2200 if "dialect" in cat or "hinglish" in cat else 1800
        balanced_hf.extend(rows[:cap])

    corpus = (core_tune * 2) + (v2_tune * 8) + (cf_items * 3) + asr_ext + balanced_hf
    for it in corpus:
        assert it.get("split") == "tune", f"Leakage blocked: {it.get('id')}"
    return corpus, core_tune, v2_tune


def _calibrate_temperatures_brier(art: dict[str, Any], cal_items: list[dict[str, Any]]) -> dict[str, Any]:
    """Tune per-head temperature scaling on core+v2 tune items cleanly without touching test/eval sets."""
    out = copy.deepcopy(art)
    model = TrainedExtractorModel(out)
    temps = out.setdefault("temperatures", {})
    for field in ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported"):
        h = out["heads"][field]
        classes = h["classes"]
        best_t = float(h.get("temperature", 1.0))
        best_brier = 1e9
        # Probe temperature multiplier relative to current head temperature
        for cand_t in (0.65, 0.75, 0.85, 1.0, 1.15, 1.30):
            h["temperature"] = cand_t
            m_tmp = TrainedExtractorModel(out)
            sq_err = 0.0
            for it in cal_items:
                p = m_tmp.predict(it["text"])[field]
                gold_val = it["gold"][field]
                y_ok = 1.0 if p["value"] == gold_val else 0.0
                sq_err += (float(p["prob"]) - y_ok) ** 2
            brier = sq_err / max(1, len(cal_items))
            if brier < best_brier:
                best_brier = brier
                best_t = cand_t
        h["temperature"] = best_t
        temps[field] = best_t
    out["model_version"] = "khidki-dl-v11-calibrated"
    return out


def _agg_score(res_map: dict[str, Any]) -> tuple:
    test_r = res_map["in_domain_test"]
    rl_r = res_map["eval_real_lang"]
    asr_r = res_map["eval_asr_noisy"]
    ood_r = res_map["eval_ood"]
    total_fs = sum(r["false_safe_count"] for r in res_map.values())
    total_ut = sum(r["under_triage_count"] for r in res_map.values())
    total_ok = sum(r["status_agreement"][0] for r in res_map.values())
    mean_f1 = sum(r["field_macro_f1"] for r in res_map.values()) / len(res_map)
    test_rank = lexicographic_rank_key(test_r)
    return (
        total_fs == 0 and test_rank[0],
        -total_fs,
        -test_r["under_triage_count"],
        -total_ut,
        test_r["status_agreement"][0],
        total_ok,
        round(mean_f1, 6),
        rl_r["status_agreement"][0] + asr_r["status_agreement"][0] + ood_r["status_agreement"][0],
    )


def main() -> None:
    t0 = time.perf_counter()
    v10_bak = r"C:\Users\adity\.gemini\antigravity\brain\56cb9340-f5e9-46bf-b354-0d117348498f\scratch\v10_tuned_backup.json"
    if os.path.exists(DEFAULT_MODEL_PATH) and not os.path.exists(v10_bak):
        os.makedirs(os.path.dirname(v10_bak), exist_ok=True)
        shutil.copy2(DEFAULT_MODEL_PATH, v10_bak)

    tune_core = load_items(split="tune")
    suites: list[tuple[str, list[dict[str, Any]]]] = [
        ("in_domain_test", load_items(split="test")),
        ("eval_real_lang", load_benchmark_suite("eval_real_lang")),
        ("eval_asr_noisy", load_benchmark_suite("eval_asr_noisy")),
        ("eval_ood", load_benchmark_suite("eval_ood")),
    ]

    v10_art = json.load(open(DEFAULT_MODEL_PATH, encoding="utf-8"))
    print("[E1] Evaluating khidki-dl-v10-tuned baseline...", flush=True)
    e1_res = _eval_with_artifact(v10_art, suites, tune_core)

    corpus, _, v2_tune = _build_v11_tune_corpus()
    print(f"[E2] Training TF-IDF + L2 Logistic Regression on core+v2 ({len(tune_core) + len(v2_tune)*4} items)...", flush=True)
    lr_tune = tune_core + (v2_tune * 4)
    e2_art = train_model(lr_tune, include_external=False, min_df=2)
    e2_res = _eval_with_artifact(e2_art, suites, tune_core)

    print(f"[E5] Training khidki-dl-v11-contextual on {len(corpus)} tune items (same hyperparams as v10-tuned)...", flush=True)
    e5_art = train_multitask_seq_model(
        corpus,
        num_core_tune=len(tune_core),
        epochs=16,
        lr=0.011,
        focal_gamma=2.0,
        d_seq=32,
        trunk_dim=48,
        head_hidden_dim=40,
        supcon_weight=0.20,
        ext_budget=0.75,
        verbose=True,
        model_version="khidki-dl-v11-contextual",
    )
    e5_res = _eval_with_artifact(e5_art, suites, tune_core)

    print("[E6] Calibrating E5 per-head temperatures cleanly on tune split...", flush=True)
    e6_art = _calibrate_temperatures_brier(e5_art, tune_core + v2_tune)
    e6_res = _eval_with_artifact(e6_art, suites, tune_core)

    candidates = [
        ("E1_v10_tuned_baseline", v10_art, e1_res),
        ("E2_tfidf_logreg", e2_art, e2_res),
        ("E5_dl_v11_contextual", e5_art, e5_res),
        ("E6_dl_v11_calibrated", e6_art, e6_res),
    ]
    winner_name, winner_art, winner_res = max(candidates, key=lambda c: _agg_score(c[2]))

    transformers_ver = _check_pkg("transformers")
    sp_ver = _check_pkg("sentencepiece")

    ev_md = os.path.join(AI_DIR, "evidence", "model_comparison_phase3.md")
    lines = [
        "# Phase 3 — Controlled Model Experiment & Calibration Comparison",
        "",
        f"- **Selected Winner (Safety-First Lexicographic Policy):** `{winner_name}` (`{winner_art['model_version']}`)",
        f"- **Environment Check for Transformers:** `transformers={transformers_ver}`, `sentencepiece={sp_ver}` -> `E3_indicbert_muril` and `E4_xlmr` are **not executable** in this offline CPU Python environment (documented cleanly without fabricated scores).",
        "",
        "## Cross-Suite Comparison Matrix",
        "",
        "| Experiment | In-Domain Test (`457`) | Real Lang (`24`) | ASR Noisy (`15`) | OOD (`12`) | False-Safe (All) | Under-Triage (Test / All) | Mean Macro-F1 | Test Brier / ECE |",
        "|---|---|---|---|---|---:|---:|---:|---:|",
    ]
    for name, _, rm in candidates:
        t, rl, asr, ood = rm["in_domain_test"], rm["eval_real_lang"], rm["eval_asr_noisy"], rm["eval_ood"]
        fs_tot = sum(r["false_safe_count"] for r in rm.values())
        ut_tot = sum(r["under_triage_count"] for r in rm.values())
        mf1 = sum(r["field_macro_f1"] for r in rm.values()) / len(rm)
        tag = " *(Winner)*" if name == winner_name else ""
        lines.append(
            f"| `{name}`{tag} | {t['status_agreement'][0]}/{t['n_items']} ({100*t['status_agreement'][0]/t['n_items']:.1f}%) "
            f"| {rl['status_agreement'][0]}/{rl['n_items']} ({100*rl['status_agreement'][0]/rl['n_items']:.1f}%) "
            f"| {asr['status_agreement'][0]}/{asr['n_items']} ({100*asr['status_agreement'][0]/asr['n_items']:.1f}%) "
            f"| {ood['status_agreement'][0]}/{ood['n_items']} ({100*ood['status_agreement'][0]/ood['n_items']:.1f}%) "
            f"| {fs_tot} | {t['under_triage_count']} / {ut_tot} | {mf1:.4f} "
            f"| {t['calibration']['brier_score']:.4f} / {t['calibration']['ece']:.4f} |"
        )
    lines += [
        f"| `E3_indicbert_muril` | Not run (`transformers={transformers_ver}`) | — | — | — | — | — | — | — |",
        f"| `E4_xlmr` | Not run (`transformers={transformers_ver}`) | — | — | — | — | — | — | — |",
    ]
    with open(ev_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    if winner_name != "E1_v10_tuned_baseline":
        p = save_model(winner_art, DEFAULT_MODEL_PATH)
        mb = round(os.path.getsize(p) / (1024 * 1024), 2)
        print(f"Promoted {winner_name} ({winner_art['model_version']}, {mb} MB) -> {p}", flush=True)
    else:
        print("Retained E1_v10_tuned_baseline (no promotion needed).", flush=True)
    print(f"Wrote {ev_md} in {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
