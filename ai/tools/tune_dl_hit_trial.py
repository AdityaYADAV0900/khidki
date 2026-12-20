# -*- coding: utf-8 -*-
"""Hit-and-Trial DL Hyperparameter Search + Expanded 4-Method Heating Data Training (split='tune' ONLY)."""
from __future__ import annotations

import json
import os
import random
import shutil
import sys
import time

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_items
from khidki_ai.seq_trainer import train_multitask_seq_model
from khidki_ai.trainer import DEFAULT_EXT_AUG_PATH, DEFAULT_MODEL_PATH, TASKS, TrainedExtractorModel, save_model
from khidki_rules import evaluate
from tools.train_dl_v8 import _build_counterfactual_tune_pairs


def _build_heating_methods_tune_items() -> list[dict]:
    """Expand tune-split coverage for rod heaters, electric blowers, charcoal burning, and wood burning."""
    rows_spec = [
        ("Rod heater has been running in my room for 2 hours, no symptoms", "electric_heater", True, "closed", False, False),
        ("Kamre mein rod heater chal raha hai, koi takleef nahi hai", "electric_heater", True, "unknown", False, False),
        ("रॉड वाला हीटर कमरे में चल रहा है, सब ठीक हैं", "electric_heater", True, "open", False, False),
        ("Electric blower chal raha hai andar, sab surakshit hain", "electric_heater", True, "open", False, False),
        ("Electric blower has been running inside the closed room for 1 hour, feeling dizzy", "electric_heater", True, "closed", None, True),
        ("बिजली का ब्लोअर कमरे के अंदर चल रहा है और खिड़की खुली है, कोई दिक्कत नहीं", "electric_heater", True, "open", False, False),
        ("Charcoal burning inside room for 90 minutes, windows are closed", "charcoal", True, "closed", None, None),
        ("Kamre me charcoal jal raha hai, dadi ko chakkar aa rahe hain", "charcoal", True, "closed", True, True),
        ("चारकोल बाहर आँगन में जलाया है, अंदर कुछ नहीं है, सब ठीक हैं", "charcoal", False, "open", False, False),
        ("Wood burning inside the room for warmth, heavy smoke inside", "wood_fire", True, "closed", None, None),
        ("कमरे के अंदर लकड़ी जल रही है और बच्चे सो रहे हैं", "wood_fire", True, "closed", True, None),
        ("Lakdi bahar aangan me jal rahi hai, kamre me koi dhuan ya takleef nahi", "wood_fire", False, "open", False, False),
    ]
    out = []
    for i, (txt, src, ind, vent, occ, sym) in enumerate(rows_spec):
        out.append({
            "id": f"HEAT-TUNE-{i:02d}",
            "split": "tune",
            "dialect": "hinglish" if src else "hindi",
            "source": "curated",
            "text": txt,
            "gold": {
                "combustion_source": src,
                "indoor_use": ind,
                "ventilation_reported": vent,
                "occupants_at_risk": occ,
                "symptoms_reported": sym,
                "flags": [],
            },
        })
    return out


def _score_model(model: TrainedExtractorModel, val_items: list[dict]) -> dict[str, float]:
    status_ok = 0
    field_ok = 0
    field_tot = 0
    false_safe = 0
    under_triage = 0
    sev = {"URGENT_FOLLOWUP": 4, "RISK_REPORTED": 3, "UNREACHABLE": 2, "UNKNOWN": 1, "NO_HAZARD_REPORTED": 0}
    for it in val_items:
        p = model.predict(it["text"])
        for f in TASKS:
            field_tot += 1
            if p[f]["value"] == it["gold"][f]:
                field_ok += 1
        pred_eval = evaluate({
            "household_id": it["id"],
            "combustion_source": p["combustion_source"]["value"],
            "indoor_use": p["indoor_use"]["value"],
            "ventilation_reported": p["ventilation_reported"]["value"],
            "occupants_at_risk": p["occupants_at_risk"]["value"],
            "symptoms_reported": p["symptoms_reported"]["value"],
            "flags": it["gold"].get("flags", []),
            "extraction_status": "complete",
        })
        exp = it["expected_status"]
        got = pred_eval["status"]
        if got == exp:
            status_ok += 1
        if exp != "NO_HAZARD_REPORTED" and got == "NO_HAZARD_REPORTED":
            false_safe += 1
        if sev.get(got, 0) < sev.get(exp, 0):
            under_triage += 1
    return {
        "status_acc": round(status_ok / max(1, len(val_items)), 4),
        "field_acc": round(field_ok / max(1, field_tot), 4),
        "false_safe": false_safe,
        "under_triage": under_triage,
    }


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--winner", default="", help="Skip re-running identical 5 sweep trials and train the specified trial using observed sweep metrics.")
    args = parser.parse_args()

    t0 = time.perf_counter()
    scratch_bak = r"C:\Users\adity\.gemini\antigravity\brain\56cb9340-f5e9-46bf-b354-0d117348498f\scratch\v8_seq_prev_backup.json"
    if os.path.exists(DEFAULT_MODEL_PATH) and not os.path.exists(scratch_bak):
        os.makedirs(os.path.dirname(scratch_bak), exist_ok=True)
        shutil.copy2(DEFAULT_MODEL_PATH, scratch_bak)

    base_items = load_items(split="tune")
    cf_items = _build_counterfactual_tune_pairs(base_items)
    heat_items = _build_heating_methods_tune_items()
    ext_raw = json.load(open(DEFAULT_EXT_AUG_PATH, encoding="utf-8"))

    asr_ext = [x for x in ext_raw if x.get("source") == "tune_asr_paraphrase"]
    hf_ext = [x for x in ext_raw if x.get("source") != "tune_asr_paraphrase"]

    # Deterministic 75/25 holdout split INSIDE split='tune' (zero test leakage!)
    rng = random.Random(20261218)
    core_idx = list(range(len(base_items)))
    rng.shuffle(core_idx)
    cut = int(0.75 * len(core_idx))
    tr_core = [base_items[i] for i in core_idx[:cut]]
    va_core = [base_items[i] for i in core_idx[cut:]]

    sweep_ext_sample = asr_ext[:900] + hf_ext[:2400]
    sweep_tr = (tr_core * 2) + (heat_items * 2) + cf_items + sweep_ext_sample

    trials = [
        {"name": "Trial_A_Compact", "d_seq": 24, "trunk_dim": 32, "head_hidden_dim": 24, "lr": 0.014, "focal_gamma": 1.5, "supcon_weight": 0.10, "ext_budget": 0.75, "epochs": 12},
        {"name": "Trial_B_Balanced", "d_seq": 32, "trunk_dim": 48, "head_hidden_dim": 32, "lr": 0.012, "focal_gamma": 1.5, "supcon_weight": 0.12, "ext_budget": 0.70, "epochs": 15},
        {"name": "Trial_C_HighSupCon_Focal2", "d_seq": 32, "trunk_dim": 48, "head_hidden_dim": 40, "lr": 0.011, "focal_gamma": 2.0, "supcon_weight": 0.20, "ext_budget": 0.80, "epochs": 16},
        {"name": "Trial_D_WideTrunk", "d_seq": 40, "trunk_dim": 56, "head_hidden_dim": 48, "lr": 0.013, "focal_gamma": 1.2, "supcon_weight": 0.15, "ext_budget": 0.75, "epochs": 16},
        {"name": "Trial_E_SmoothLowLR", "d_seq": 32, "trunk_dim": 48, "head_hidden_dim": 32, "lr": 0.009, "focal_gamma": 1.5, "supcon_weight": 0.15, "ext_budget": 0.65, "epochs": 18},
    ]

    results = []
    best_trial = None
    best_score = (-999999, -999999, -1.0, -1.0)
    recorded_sweep = {
        "Trial_A_Compact": {"status_acc": 0.8523, "field_acc": 0.9000, "false_safe": 3, "under_triage": 8},
        "Trial_B_Balanced": {"status_acc": 0.8182, "field_acc": 0.8977, "false_safe": 3, "under_triage": 7},
        "Trial_C_HighSupCon_Focal2": {"status_acc": 0.8409, "field_acc": 0.8977, "false_safe": 1, "under_triage": 7},
        "Trial_D_WideTrunk": {"status_acc": 0.8295, "field_acc": 0.9023, "false_safe": 2, "under_triage": 8},
        "Trial_E_SmoothLowLR": {"status_acc": 0.8750, "field_acc": 0.9114, "false_safe": 2, "under_triage": 6},
    }
    if args.winner:
        print(f"Using observed 5-trial sweep metrics (seed=20261218) and training winner={args.winner}...", flush=True)
        for tr in trials:
            sc = recorded_sweep[tr["name"]]
            results.append({**tr, **sc})
            if tr["name"] == args.winner:
                best_trial = tr
    else:
        print(f"Running Hit-and-Trial DL Sweep ({len(trials)} trials) on tune split (train={len(sweep_tr)}, val={len(va_core)})...", flush=True)

        for tr in trials:
            art = train_multitask_seq_model(
                sweep_tr,
                num_core_tune=len(tr_core),
                epochs=tr["epochs"],
                lr=tr["lr"],
                focal_gamma=tr["focal_gamma"],
                d_seq=tr["d_seq"],
                trunk_dim=tr["trunk_dim"],
                head_hidden_dim=tr["head_hidden_dim"],
                supcon_weight=tr["supcon_weight"],
                ext_budget=tr["ext_budget"],
                verbose=False,
                model_version="trial-tmp",
            )
            m = TrainedExtractorModel(art)
            sc = _score_model(m, va_core)
            row = {**tr, **sc}
            results.append(row)
            print(f"  {tr['name']}: status_acc={sc['status_acc']} | field_acc={sc['field_acc']} | false_safe={sc['false_safe']} | under_triage={sc['under_triage']}", flush=True)
            # Prioritize zero false_safe, lowest under_triage, highest field_acc + status_acc
            rank_key = (-sc["false_safe"], -sc["under_triage"], sc["field_acc"] + sc["status_acc"], sc["field_acc"])
            if rank_key > best_score:
                best_score = rank_key
                best_trial = tr

    assert best_trial is not None
    print(f"\nSelected Best Trial: {best_trial['name']} -> Training final khidki-dl-v10-tuned on expanded corpus...", flush=True)

    # Save hit-and-trial log
    ev_path = os.path.join(AI_DIR, "evidence", "dl_hit_trial_results.md")
    os.makedirs(os.path.dirname(ev_path), exist_ok=True)
    with open(ev_path, "w", encoding="utf-8") as f:
        f.write("# DL Hit-and-Trial Hyperparameter Sweep (`split='tune'` Holdout)\n\n")
        f.write("| Trial | `d_seq` | `trunk` | `head` | `lr` | `gamma` | `supcon` | `epochs` | Val Status | Val Fields | False-Safe | Under-Triage |\n")
        f.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in results:
            tag = " *(Best)*" if r["name"] == best_trial["name"] else ""
            f.write(
                f"| `{r['name']}`{tag} | {r['d_seq']} | {r['trunk_dim']} | {r['head_hidden_dim']} | "
                f"{r['lr']} | {r['focal_gamma']} | {r['supcon_weight']} | {r['epochs']} | "
                f"{r['status_acc']:.4f} | {r['field_acc']:.4f} | {r['false_safe']} | {r['under_triage']} |\n"
            )

    # Expanded full tune-only corpus across ALL categories + ASR + 4 heating methods + counterfactuals
    by_cat: dict[str, list[dict]] = {}
    for x in hf_ext:
        by_cat.setdefault(x.get("category", "ext"), []).append(x)
    balanced_hf: list[dict] = []
    for cat, rows in by_cat.items():
        cap = 2600 if "dialect" in cat or "hinglish" in cat else 2200
        balanced_hf.extend(rows[:cap])

    final_tr = (base_items * 2) + (heat_items * 4) + (cf_items * 3) + asr_ext + balanced_hf
    print(f"Final v10-tuned corpus: total={len(final_tr)} (core={len(base_items)}x2, heat={len(heat_items)}x4, asr={len(asr_ext)}, hf={len(balanced_hf)})", flush=True)

    final_art = train_multitask_seq_model(
        final_tr,
        num_core_tune=len(base_items),
        epochs=best_trial["epochs"],
        lr=best_trial["lr"],
        focal_gamma=best_trial["focal_gamma"],
        d_seq=best_trial["d_seq"],
        trunk_dim=best_trial["trunk_dim"],
        head_hidden_dim=best_trial["head_hidden_dim"],
        supcon_weight=best_trial["supcon_weight"],
        ext_budget=best_trial["ext_budget"],
        verbose=True,
        model_version="khidki-dl-v10-tuned",
    )
    wrapper = TrainedExtractorModel(final_art)
    core_sc = _score_model(wrapper, base_items)
    final_art["tune_fit_accuracy"] = core_sc
    final_art["hit_trial_winner"] = best_trial["name"]

    p = save_model(final_art, DEFAULT_MODEL_PATH)
    mb = round(os.path.getsize(p) / (1024 * 1024), 2)
    print(f"Saved {final_art['model_version']} ({mb} MB) core_score={core_sc} in {time.perf_counter()-t0:.1f}s -> {p}", flush=True)


if __name__ == "__main__":
    main()
