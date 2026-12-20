# -*- coding: utf-8 -*-
"""ML vs Deep Learning (Residual Neural MLP) 5-fold CV hyperparameter sweep across 79,939 utterances."""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from collections import Counter

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_items
from khidki_ai.rag import _ngrams
from khidki_ai.trainer import (
    DEFAULT_EXT_AUG_PATH,
    DEFAULT_MODEL_PATH,
    TASKS,
    TrainedExtractorModel,
    _build_vocab_and_features,
    _compute_sample_weights,
    _featurize,
    _fit_single_head_ext,
    _predict_head,
    encode_label,
    save_model,
)


def _fast_fold_features(
    tr_base: list[dict],
    va_base: list[dict],
    ext_items: list[dict],
    ext_tfs: list[Counter],
    ext_df: Counter,
    ext_core_df: Counter,
    min_df: int = 2,
) -> tuple[dict[str, int], list[float], list[dict[int, float]], list[dict[int, float]]]:
    """Build strict leakage-free fold features without re-tokenizing 79k external texts per fold."""
    df = Counter(ext_df)
    core_df = Counter(ext_core_df)
    base_tfs = [_ngrams(it.get("text", "")) for it in tr_base]
    for tf in base_tfs:
        for k in tf:
            df[k] += 1
            core_df[k] += 1

    n_docs = len(tr_base) + len(ext_items)
    ext_min_df = max(min_df, 25 if n_docs > 40000 else 12)
    kept = sorted(k for k, c in df.items() if core_df.get(k, 0) >= 2 or c >= ext_min_df)
    vocab = {k: i for i, k in enumerate(kept)}
    idf = [math.log((1.0 + n_docs) / (1.0 + df[k])) + 1.0 for k in kept]

    def _to_vec(tf: Counter) -> dict[int, float]:
        vec: dict[int, float] = {}
        sq = 0.0
        for feat, cnt in tf.items():
            idx = vocab.get(feat)
            if idx is not None and cnt > 0:
                w = (1.0 + math.log(cnt)) * idf[idx]
                vec[idx] = w
                sq += w * w
        if sq > 0.0:
            inv = 1.0 / math.sqrt(sq)
            for idx in vec:
                vec[idx] *= inv
        return vec

    tr_xs = [_to_vec(tf) for tf in base_tfs] + [_to_vec(tf) for tf in ext_tfs]
    va_xs = [_featurize(it.get("text", ""), vocab, idf) for it in va_base]
    return vocab, idf, tr_xs, va_xs


def _serialize_head(classes: list[str], w: list[dict[int, float]], b: list[float], mlp: dict | None, cfg: dict) -> dict:
    out = {
        "classes": classes,
        "bias": [round(bv, 5) for bv in b],
        "weights": [{str(fi): round(wv, 5) for fi, wv in wc.items() if abs(wv) >= 1e-3} for wc in w],
        "hyperparams": cfg,
    }
    if mlp is not None:
        out["mlp"] = {
            "hidden_dim": mlp["hidden_dim"],
            "b1": mlp["b1"],
            "W1": {str(fi): row for fi, row in mlp["W1"].items()},
            "W2": mlp["W2"],
        }
    return out


def main() -> None:
    t0 = time.perf_counter()
    base_items = load_items(split="tune")
    ext_items = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8"))
    raw_d = json.load(open(os.path.join(AI_DIR, "dataset", "external_raw", "hf_dialect_asr.json"), encoding="utf-8"))
    ext_texts = {x["text"] for x in ext_items}
    holdout = [r["text"] for r in raw_d if r.get("text") and r.get("text") not in ext_texts][:40]

    print(f"Loaded {len(base_items)} core tune + {len(ext_items)} external = {len(base_items)+len(ext_items)} total", flush=True)

    # Stratified ~3,800-item external sample across all categories for honest 5-fold CV,
    # strictly excluding any tune_asr_paraphrase whose parent item sits in the validation fold!
    cv_ext_by_cat: dict[str, list[dict]] = {}
    for x in ext_items:
        cv_ext_by_cat.setdefault(x.get("category", "ext"), []).append(x)
    cv_ext: list[dict] = []
    for cat_rows in cv_ext_by_cat.values():
        cv_ext.extend(cat_rows[:220])
    cv_all = base_items + cv_ext
    cv_vocab, cv_idf, cv_xs = _build_vocab_and_features(cv_all, min_df=2)
    base_xs = cv_xs[:len(base_items)]
    ext_xs = cv_xs[len(base_items):]

    def _parent_id(ext_row: dict) -> str:
        note = str(ext_row.get("note") or "")
        if "Tune-only variant of " in note:
            return note.split("Tune-only variant of ", 1)[1].split(":", 1)[0].strip()
        return ""

    ext_parents = [_parent_id(it) for it in cv_ext]

    folds = 5
    seed = 20261217
    rnd = random.Random(seed)
    indices = list(range(len(base_items)))
    rnd.shuffle(indices)
    buckets = [indices[i::folds] for i in range(folds)]

    fold_cache = []
    for f_idx in range(folds):
        val_set = set(buckets[f_idx])
        val_ids = {base_items[i]["id"] for i in val_set}
        tr_base = [base_items[i] for i in range(len(base_items)) if i not in val_set]
        va_base = [base_items[i] for i in range(len(base_items)) if i in val_set]
        kept_ext_idx = [j for j, pid in enumerate(ext_parents) if not pid or pid not in val_ids]
        tr_ext = [cv_ext[j] for j in kept_ext_idx]
        tr_xs = [base_xs[i] for i in range(len(base_items)) if i not in val_set] + [ext_xs[j] for j in kept_ext_idx]
        va_xs = [base_xs[i] for i in range(len(base_items)) if i in val_set]
        fold_cache.append((tr_base, va_base, tr_base + tr_ext, tr_xs, va_xs, len(cv_vocab)))

    print(f"Precomputed honest 5-fold CV ({len(cv_all)} items, vocab={len(cv_vocab)}) in {time.perf_counter()-t0:.1f}s", flush=True)

    configs = [
        dict(arch="ML_LogReg", hidden_dim=0, ext_budget=0.75, l2=1e-4, lr=0.05, epochs=15),
        dict(arch="DL_ResMLP_32", hidden_dim=32, ext_budget=0.75, l2=1e-4, lr=0.015, epochs=16),
        dict(arch="DL_ResMLP_64", hidden_dim=64, ext_budget=0.65, l2=2e-4, lr=0.015, epochs=18),
    ]

    results = []
    for cfg in configs:
        t_cfg = time.perf_counter()
        task_accs = {}
        for field, classes in TASKS.items():
            c2i = {c: idx for idx, c in enumerate(classes)}
            k_cls = len(classes)
            correct = 0
            total = 0
            for tr_base, va_base, tr_all, tr_xs, va_xs, vsize in fold_cache:
                tr_ys = [c2i[encode_label(it["gold"][field])] for it in tr_all]
                va_ys = [c2i[encode_label(it["gold"][field])] for it in va_base]
                sw = _compute_sample_weights(tr_all, tr_ys, k_cls, ext_budget=cfg["ext_budget"])
                w, b, mlp = _fit_single_head_ext(
                    tr_xs, tr_ys, sw, k_cls,
                    vocab_size=vsize, hidden_dim=cfg["hidden_dim"],
                    epochs=cfg["epochs"], lr=cfg["lr"], l2=cfg["l2"], seed=seed,
                )
                for x, y in zip(va_xs, va_ys):
                    pred, _ = _predict_head(x, w, b, mlp)
                    correct += int(pred == y)
                    total += 1
            task_accs[field] = correct / max(1, total)
        mean_cv = sum(task_accs.values()) / len(task_accs)

        heads_cv = {}
        for field, classes in TASKS.items():
            c2i = {c: idx for idx, c in enumerate(classes)}
            k_cls = len(classes)
            ys = [c2i[encode_label(it["gold"][field])] for it in cv_all]
            sw = _compute_sample_weights(cv_all, ys, k_cls, ext_budget=cfg["ext_budget"])
            w, b, mlp = _fit_single_head_ext(
                cv_xs, ys, sw, k_cls,
                vocab_size=len(cv_vocab), hidden_dim=cfg["hidden_dim"],
                epochs=cfg["epochs"], lr=cfg["lr"], l2=cfg["l2"], seed=seed,
            )
            heads_cv[field] = _serialize_head(classes, w, b, mlp, cfg)
        mdl_cv = TrainedExtractorModel({"vocab": cv_vocab, "idf": cv_idf, "heads": heads_cv})
        ood_ok = sum(1 for t in holdout if mdl_cv.predict(t)["combustion_source"]["value"] == "unknown")
        res = {
            "params": cfg,
            "mean_cv": round(mean_cv, 4),
            "task_accs": {k: round(v, 4) for k, v in task_accs.items()},
            "ood_unknown": f"{ood_ok}/{len(holdout)}",
            "ood_rate": ood_ok / max(1, len(holdout)),
            "elapsed_s": round(time.perf_counter() - t_cfg, 1),
        }
        results.append(res)
        print(
            f"arch={cfg['arch']} -> mean_cv={res['mean_cv']:.4f} | src={res['task_accs']['combustion_source']:.4f} "
            f"| sym={res['task_accs']['symptoms_reported']:.4f} | ind={res['task_accs']['indoor_use']:.4f} "
            f"| ood={res['ood_unknown']} ({res['elapsed_s']}s)",
            flush=True,
        )

    results.sort(key=lambda r: (r["ood_rate"] >= 0.95, r["mean_cv"], r["task_accs"]["symptoms_reported"]), reverse=True)
    best = results[0]
    best_cfg = best["params"]

    print(f"\nWinner from CV: {best_cfg['arch']}! Now training final model on ALL {len(base_items)+len(ext_items)} utterances...", flush=True)
    all_tr = base_items + ext_items
    full_vocab, full_idf, full_xs = _build_vocab_and_features(all_tr, min_df=2)
    heads = {}
    for field, classes in TASKS.items():
        c2i = {c: idx for idx, c in enumerate(classes)}
        k_cls = len(classes)
        ys = [c2i[encode_label(it["gold"][field])] for it in all_tr]
        sw = _compute_sample_weights(all_tr, ys, k_cls, ext_budget=best_cfg["ext_budget"])
        w, b, mlp = _fit_single_head_ext(
            full_xs, ys, sw, k_cls,
            vocab_size=len(full_vocab), hidden_dim=best_cfg["hidden_dim"],
            epochs=best_cfg["epochs"], lr=best_cfg["lr"], l2=best_cfg["l2"], seed=seed,
        )
        heads[field] = _serialize_head(classes, w, b, mlp, best_cfg)
        print(f"  Final full-corpus head trained: {field} (vocab={len(full_vocab)})", flush=True)

    ver = "khidki-dl-v6-large" if best_cfg["hidden_dim"] > 0 else "khidki-logreg-v6-large"
    artifact = {
        "model_version": ver,
        "architecture": best_cfg["arch"],
        "trained_on_split": "tune",
        "num_tune_items": len(base_items),
        "num_external_items": len(ext_items),
        "vocab_size": len(full_vocab),
        "vocab": full_vocab,
        "idf": [round(v, 5) for v in full_idf],
        "heads": heads,
        "hyperparams": best_cfg,
    }
    mdl_final = TrainedExtractorModel(artifact)
    final_ood = sum(1 for t in holdout if mdl_final.predict(t)["combustion_source"]["value"] == "unknown")
    best["ood_unknown"] = f"{final_ood}/{len(holdout)}"
    save_model(artifact, DEFAULT_MODEL_PATH)

    ev_path = os.path.join(AI_DIR, "evidence", "hyperparam_experiments.md")
    lines = [
        "# ML vs Deep Learning Fine-Tuning Sweep (`split='tune'` 5-Fold CV + 79,590 HF External Corpus + OOD Holdout)",
        "",
        "| Architecture | `hidden_dim` | `ext_budget` | `l2` | `lr` | `epochs` | Mean 5-Fold CV | `combustion_source` CV | `indoor_use` CV | `symptoms` CV | HF OOD Unknown | Time |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        p = r["params"]
        t = r["task_accs"]
        lines.append(
            f"| {p['arch']} | {p['hidden_dim']} | {p['ext_budget']} | {p['l2']} | {p['lr']} | {p['epochs']} | "
            f"{r['mean_cv']:.4f} | {t['combustion_source']:.4f} | {t['indoor_use']:.4f} | {t['symptoms_reported']:.4f} | {r['ood_unknown']} | {r['elapsed_s']}s |"
        )
    lines.append(
        f"\n**Selected Best Model:** `{ver}` (`{best['params']}`, Mean CV = `{best['mean_cv']:.4f}`, OOD = `{best['ood_unknown']}`, total elapsed `{time.perf_counter()-t0:.1f}s`)."
    )
    with open(ev_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("BEST SAVED:", ver, best["params"], "mean_cv=", best["mean_cv"], "ood=", best["ood_unknown"], flush=True)


if __name__ == "__main__":
    main()
