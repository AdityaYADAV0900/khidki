# -*- coding: utf-8 -*-
"""Train khidki-dl-v7-atten (SwiGLU + LayerNorm + Focal Loss Residual DL) & compare cleanly."""
from __future__ import annotations

import json
import os
import sys
import time

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_items
from khidki_ai.trainer import (
    DEFAULT_EXT_AUG_PATH,
    DEFAULT_MODEL_PATH,
    TASKS,
    TrainedExtractorModel,
    _build_vocab_and_features,
    _compute_sample_weights,
    _fit_single_head_ext,
    _predict_head,
    encode_label,
    save_model,
)


def main() -> None:
    t0 = time.perf_counter()
    base_items = load_items(split="tune")
    ext_raw = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8"))

    # Keep all 991 tune ASR variants + balanced 22,000 external HF samples across every dialect/Hinglish/Hindi category
    by_cat: dict[str, list[dict]] = {}
    kept_ext: list[dict] = []
    for x in ext_raw:
        if x.get("source") == "tune_asr_paraphrase":
            kept_ext.append(x)
        else:
            by_cat.setdefault(x.get("category", "ext"), []).append(x)
    for cat, rows in by_cat.items():
        cap = 2200 if "dialect" in cat or "hinglish" in cat else 1800
        kept_ext.extend(rows[:cap])

    all_tr = base_items + kept_ext
    vocab, idf, xs = _build_vocab_and_features(all_tr, min_df=2)
    print(f"Prepared v7-atten corpus: base={len(base_items)}, ext={len(kept_ext)}, total={len(all_tr)}, vocab={len(vocab)} in {time.perf_counter()-t0:.1f}s", flush=True)

    heads: dict = {}
    train_acc: dict[str, float] = {}
    for field, classes in TASKS.items():
        c2i = {c: i for i, c in enumerate(classes)}
        k_cls = len(classes)
        ys = [c2i[encode_label(it["gold"][field])] for it in all_tr]
        sw = _compute_sample_weights(all_tr, ys, k_cls, ext_budget=0.70)
        w, b, mlp = _fit_single_head_ext(
            xs, ys, sw, k_cls,
            vocab_size=len(vocab), hidden_dim=32, epochs=20, lr=0.015, l2=1e-4, seed=20261218,
        )
        correct = sum(int(_predict_head(xs[i], w, b, mlp)[0] == ys[i]) for i in range(len(base_items)))
        train_acc[field] = round(correct / len(base_items), 4)
        h_obj = {
            "classes": classes,
            "bias": [round(v, 5) for v in b],
            "weights": [{str(fi): round(wv, 4) for fi, wv in wc.items()} for wc in w],
            "hyperparams": {"arch": "DL_SwiGLU_LayerNorm_Focal_32", "hidden_dim": 32, "epochs": 20, "lr": 0.015, "focal_gamma": 1.5, "label_smoothing": 0.04},
        }
        if mlp is not None:
            h_obj["mlp"] = {
                "hidden_dim": mlp["hidden_dim"],
                "activation": mlp["activation"],
                "b1": mlp["b1"],
                "ln_w": mlp["ln_w"],
                "ln_b": mlp["ln_b"],
                "W1": {str(fi): row for fi, row in mlp["W1"].items()},
                "W2": mlp["W2"],
                **({"b_g": mlp["b_g"], "W_gate": {str(fi): row for fi, row in mlp["W_gate"].items()}} if "W_gate" in mlp else {}),
            }
        heads[field] = h_obj
        print(f"  Trained DL_SwiGLU head {field}: core_tune_acc={train_acc[field]}", flush=True)

    artifact = {
        "model_version": "khidki-dl-v7-atten",
        "architecture": "DL_SwiGLU_LayerNorm_Focal_32",
        "trained_on_split": "tune",
        "num_tune_items": len(base_items),
        "num_external_items": len(kept_ext),
        "vocab_size": len(vocab),
        "vocab": vocab,
        "idf": [round(v, 5) for v in idf],
        "heads": heads,
        "tune_fit_accuracy": train_acc,
    }
    p = save_model(artifact, DEFAULT_MODEL_PATH)
    mb = round(os.path.getsize(p) / (1024 * 1024), 2)
    print(f"Saved khidki-dl-v7-atten ({mb} MB) in {time.perf_counter()-t0:.1f}s -> {p}", flush=True)


if __name__ == "__main__":
    main()
