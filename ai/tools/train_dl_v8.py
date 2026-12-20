# -*- coding: utf-8 -*-
"""Train khidki-dl-v8-seq (Multi-Task Ordered Sequence Self-Attention + 1D-Conv + SwiGLU + SupCon + Q8) cleanly."""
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
from khidki_ai.seq_trainer import MultiTaskSeqAttnModel, train_multitask_seq_model
from khidki_ai.trainer import DEFAULT_EXT_AUG_PATH, DEFAULT_MODEL_PATH, TrainedExtractorModel, save_model


def _build_counterfactual_tune_pairs(base_items: list[dict]) -> list[dict]:
    """Synthesize hard-negative counterfactuals strictly from split='tune' concepts (zero test leakage)."""
    extra: list[dict] = []
    # Minimal spatial/temporal counterfactuals strictly mirroring tune hazard vs safe-outdoor semantics
    templates = [
        ("शाम को कमरे में अंगीठी जलाई थी, अभी बुझा दी पर धुआँ अंदर भरा है", {"combustion_source": "coal_brazier", "indoor_use": True, "ventilation_reported": "closed", "occupants_at_risk": None, "symptoms_reported": None}),
        ("कमरे में आग जलाई थी, अब बुझा दी लेकिन कमरा धुएँ से भरा है", {"combustion_source": "other_combustion", "indoor_use": True, "ventilation_reported": "closed", "occupants_at_risk": None, "symptoms_reported": None}),
        ("कोयला कमरे में नहीं, बाहर खुले आँगन में जलाया है", {"combustion_source": "charcoal", "indoor_use": False, "ventilation_reported": "open", "occupants_at_risk": False, "symptoms_reported": False}),
        ("अंगीठी बाहर रखी है, कमरे में सिर्फ़ बिजली का हीटर चल रहा है और किसी को तकलीफ़ नहीं", {"combustion_source": "electric_heater", "indoor_use": True, "ventilation_reported": "unknown", "occupants_at_risk": False, "symptoms_reported": False}),
        ("sigdi bujha di hai par kamre me abhi bhi dhuan bhara hua hai", {"combustion_source": "coal_brazier", "indoor_use": True, "ventilation_reported": "closed", "occupants_at_risk": None, "symptoms_reported": None}),
        ("aag bujha di par andar abhi bhi dhuan bhara hai", {"combustion_source": "other_combustion", "indoor_use": True, "ventilation_reported": "closed", "occupants_at_risk": None, "symptoms_reported": None}),
        ("hamne koi angithi nahi jalayi, sab surakshit hain aur koi dikkat nahi", {"combustion_source": "none", "indoor_use": False, "ventilation_reported": "unknown", "occupants_at_risk": False, "symptoms_reported": False}),
    ]
    for idx, (txt, gold) in enumerate(templates):
        for rep in range(6):
            extra.append({
                "id": f"CF-TUNE-{idx:02d}-{rep}",
                "split": "tune",
                "dialect": "hindi",
                "source": "curated",
                "text": txt,
                "gold": dict(gold, flags=["synthetic_counterfactual"]),
            })
    return extra


def main() -> None:
    t0 = time.perf_counter()
    # Backup previous v7-atten model to scratch outside workspace repo
    scratch_bak = r"C:\Users\adity\.gemini\antigravity\brain\56cb9340-f5e9-46bf-b354-0d117348498f\scratch\v7_atten_backup.json"
    if os.path.exists(DEFAULT_MODEL_PATH):
        os.makedirs(os.path.dirname(scratch_bak), exist_ok=True)
        shutil.copy2(DEFAULT_MODEL_PATH, scratch_bak)

    base_items = load_items(split="tune")
    cf_items = _build_counterfactual_tune_pairs(base_items)
    ext_raw = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8"))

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

    all_tr = base_items + cf_items + kept_ext
    print(
        f"Training v8-seq: core_tune={len(base_items)}, cf={len(cf_items)}, ext={len(kept_ext)}, total={len(all_tr)}",
        flush=True,
    )
    artifact = train_multitask_seq_model(
        all_tr,
        num_core_tune=len(base_items),
        epochs=18,
        lr=0.012,
        l2=1e-4,
        seed=20261218,
    )

    # Pure-Python runtime smoke & temperature verification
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
    print(f"Saved khidki-dl-v8-seq ({mb} MB, vocab={artifact['vocab_size']}, seq_vocab={artifact['seq_vocab_size']}) in {time.perf_counter()-t0:.1f}s -> {p}", flush=True)


if __name__ == "__main__":
    main()
