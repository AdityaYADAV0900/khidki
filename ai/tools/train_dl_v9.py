# -*- coding: utf-8 -*-
"""Train khidki-dl-v9-max on the ENTIRE validated tune+external corpus (~173k+ rows, zero cap)."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_items
from khidki_ai.seq_trainer import train_multitask_seq_model
from khidki_ai.trainer import DEFAULT_EXT_AUG_PATH, DEFAULT_MODEL_PATH, TrainedExtractorModel, save_model
from tools.train_dl_v8 import _build_counterfactual_tune_pairs


def main() -> None:
    t0 = time.perf_counter()
    scratch_bak = r"C:\Users\adity\.gemini\antigravity\brain\56cb9340-f5e9-46bf-b354-0d117348498f\scratch\v8_seq_backup.json"
    if os.path.exists(DEFAULT_MODEL_PATH):
        os.makedirs(os.path.dirname(scratch_bak), exist_ok=True)
        shutil.copy2(DEFAULT_MODEL_PATH, scratch_bak)

    base_items = load_items(split="tune")
    cf_items = _build_counterfactual_tune_pairs(base_items)
    ext_raw = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8"))

    asr_ext = [x for x in ext_raw if x.get("source") == "tune_asr_paraphrase"]
    hf_ext = [x for x in ext_raw if x.get("source") != "tune_asr_paraphrase"]
    all_tr = (base_items * 6) + (cf_items * 5) + (asr_ext * 2) + hf_ext
    print(
        f"Training v9-max on FULL corpus: unique_ext={len(ext_raw)}, upsampled_total={len(all_tr)}",
        flush=True,
    )
    artifact = train_multitask_seq_model(
        all_tr,
        num_core_tune=len(base_items),
        epochs=6,
        lr=0.018,
        l2=1e-4,
        seed=20261218,
        d_seq=24,
        trunk_dim=40,
        head_hidden_dim=32,
        model_version="khidki-dl-v9-max",
    )

    wrapper = TrainedExtractorModel(artifact)
    correct_core = {f: 0 for f in artifact["heads"]}
    for it in base_items:
        p = wrapper.predict(it["text"])
        for f in correct_core:
            if p[f]["value"] == it["gold"][f]:
                correct_core[f] += 1
    core_acc = {f: round(c / len(base_items), 4) for f, c in correct_core.items()}
    artifact["tune_fit_accuracy"] = core_acc

    p = save_model(artifact, DEFAULT_MODEL_PATH)
    mb = round(os.path.getsize(p) / (1024 * 1024), 2)
    print(f"Pure-Python core tune accuracy: {core_acc}", flush=True)
    print(f"Calibrated temperatures: {artifact['temperatures']}", flush=True)
    print(
        f"Saved khidki-dl-v9-max ({mb} MB, vocab={artifact['vocab_size']}, seq_vocab={artifact['seq_vocab_size']}) in {time.perf_counter()-t0:.1f}s -> {p}",
        flush=True,
    )


if __name__ == "__main__":
    main()
