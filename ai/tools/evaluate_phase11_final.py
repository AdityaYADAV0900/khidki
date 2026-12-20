# -*- coding: utf-8 -*-
"""Phase 11 — Stage 5 & Stage 6 Final Evaluation + Handover Evidence Generator.

Evaluates BOTH frozen v11 (`khidki_trained_model.json`) and experimental v12 (`khidki_dl_v12_experimental.json`)
across:
  - Isolated NN (`raw_mean`, `post_core3`)
  - Full Hybrid Pipeline (`Pipeline` & `AiInferenceAdapter` v2.0 with separated calibration provenance)
Covers dev, unleaked_locked_test_subset, in_domain_test (read-only), Phase 2 disjoint sets,
and the FIRST & ONLY locked evaluation of `ai/dataset/v2_clean/independent_heldout_v2.json` (Stage 6).
Does NOT modify any frozen baselines or locked benchmarks.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_benchmark_suite, load_items
from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.postprocess import apply as apply_postprocess
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_ai.trainer import DEFAULT_MODEL_PATH, TrainedExtractorModel
from khidki_rules import evaluate
from tools.metrics import calibration_metrics, hazard_to_unknown_metrics

V2_DIR = os.path.join(AI_DIR, "dataset", "v2_clean")
V12_EXP_PATH = os.path.join(AI_DIR, "models", "khidki_dl_v12_experimental.json")
OUT_JSON_PATH = os.path.join(AI_DIR, "evidence", "phase11_final_validation.json")
FIELDS = ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported")
CORE_FIELDS = ("combustion_source", "indoor_use", "symptoms_reported")
SEVERITY = {"NO_HAZARD_REPORTED": 0, "UNKNOWN": 1, "UNREACHABLE": 1, "RISK_REPORTED": 2, "URGENT_FOLLOWUP": 3}


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def eval_isolated(mdl: TrainedExtractorModel, items: list[dict[str, Any]]) -> dict[str, Any]:
    st_ok = f_ok = f_tot = fs = fs_den = ut = ot = src_ok = 0
    pairs = []
    conf_pairs = []
    for it in items:
        gold = it["gold"]
        exp = evaluate({"household_id": it["id"], **gold})["status"]
        pr = mdl.predict(it["text"])
        vals = {f: pr[f]["value"] for f in FIELDS}
        mean_p = round(sum(pr[f]["prob"] for f in FIELDS) / len(FIELDS), 4)
        comp = vals["combustion_source"] != "unknown" and vals["indoor_use"] is not None and vals["symptoms_reported"] is not None
        parsed = {
            "household_id": it["id"],
            **vals,
            "confidence": mean_p,
            "extraction_status": "complete" if comp else "partial",
            "flags": list(gold.get("flags", [])) if gold.get("flags") == ["no_response"] and not it["text"].strip() else [],
            "transcript": it["text"],
        }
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
        if vals["combustion_source"] == gold["combustion_source"]:
            src_ok += 1
        for f in FIELDS:
            f_tot += 1
            if vals[f] == gold[f]:
                f_ok += 1
        conf_pairs.append((mean_p, 1 if got == exp else 0))
    h2u = hazard_to_unknown_metrics(pairs)
    cal = calibration_metrics(conf_pairs)
    n = max(1, len(items))
    return {
        "n": len(items),
        "status_ok": st_ok,
        "status_acc": round(st_ok / n, 4),
        "field_acc": round(f_ok / max(1, f_tot), 4),
        "combustion_source_acc": round(src_ok / n, 4),
        "false_safe": fs,
        "false_safe_den": fs_den,
        "under_triage": ut,
        "over_triage": ot,
        "h2u": h2u["active_hazard_to_unknown"],
        "h2u_den": h2u["total_active_hazards"],
        "ece": cal["ece"],
        "brier": cal["brier_score"],
    }


def eval_adapter_with_instance(adapter: AiInferenceAdapter, suite_name: str, items: list[dict[str, Any]], *, record_per_item_errors: bool = False) -> dict[str, Any]:
    if True:
        st_ok = f_ok = f_tot = fs = fs_den = ut = ot = src_ok = 0
        pairs = []
        raw_conf_pairs = []
        cal_conf_pairs = []
        nn_conf_pairs = []
        lat_ms = []
        errors = []
        for idx, it in enumerate(items):
            gold = it["gold"]
            exp = evaluate({"household_id": it["id"], **gold})["status"]
            res = adapter.infer(
                tenant_id=f"EV-{suite_name}-{idx}-{it['id']}",
                transcript=it["text"],
                asr_confidence=it.get("asr_confidence"),
            )
            lat_ms.append(res["processing_latency_ms"])
            parsed = res["structured_extraction"]
            prov = res["confidence_provenance"]
            got = evaluate(parsed)["status"]
            pairs.append((exp, got))
            ok = int(got == exp)
            if ok:
                st_ok += 1
            else:
                if SEVERITY[got] < SEVERITY[exp]:
                    ut += 1
                else:
                    ot += 1
                if record_per_item_errors:
                    errors.append({
                        "id": it["id"],
                        "category": it.get("category"),
                        "expected": exp,
                        "got": got,
                        "src": (gold["combustion_source"], parsed["combustion_source"]),
                        "indoor": (gold["indoor_use"], parsed["indoor_use"]),
                        "sym": (gold["symptoms_reported"], parsed["symptoms_reported"]),
                        "cal_conf": prov["calibrated_risk_confidence"],
                    })
            if exp != "NO_HAZARD_REPORTED":
                fs_den += 1
                if got == "NO_HAZARD_REPORTED":
                    fs += 1
            if parsed["combustion_source"] == gold["combustion_source"]:
                src_ok += 1
            for f in FIELDS:
                f_tot += 1
                if parsed[f] == gold[f]:
                    f_ok += 1
            raw_conf_pairs.append((prov["extraction_confidence"], ok))
            cal_conf_pairs.append((prov["calibrated_risk_confidence"], ok))
            if prov["model_confidence"] is not None:
                nn_conf_pairs.append((prov["model_confidence"], ok))
        h2u = hazard_to_unknown_metrics(pairs)
        cal_raw = calibration_metrics(raw_conf_pairs)
        cal_calib = calibration_metrics(cal_conf_pairs)
        cal_nn = calibration_metrics(nn_conf_pairs)
        n = max(1, len(items))
        lat_s = sorted(lat_ms)
        return {
            "n": len(items),
            "status_ok": st_ok,
            "status_acc": round(st_ok / n, 4),
            "field_acc": round(f_ok / max(1, f_tot), 4),
            "combustion_source_acc": round(src_ok / n, 4),
            "false_safe": fs,
            "false_safe_den": fs_den,
            "under_triage": ut,
            "over_triage": ot,
            "h2u": h2u["active_hazard_to_unknown"],
            "h2u_den": h2u["total_active_hazards"],
            "ece_extraction_conf": cal_raw["ece"],
            "ece_calibrated_risk": cal_calib["ece"],
            "brier_calibrated_risk": cal_calib["brier_score"],
            "ece_model_min": cal_nn["ece"],
            "p95_ms": round(lat_s[min(len(lat_s) - 1, int(0.95 * len(lat_s)))], 2) if lat_s else 0.0,
            "errors": errors,
        }


def main() -> None:
    core_split = json.load(open(os.path.join(V2_DIR, "core_group_split.json"), encoding="utf-8"))
    dev_unfamiliar = json.load(open(os.path.join(V2_DIR, "dev_unfamiliar_v2.json"), encoding="utf-8"))
    independent_heldout = json.load(open(os.path.join(V2_DIR, "independent_heldout_v2.json"), encoding="utf-8"))

    suites = {
        "core_group_tune_dev": core_split["core_group_tune_dev"],
        "dev_unfamiliar_v2": dev_unfamiliar,
        "unleaked_locked_test_subset": core_split["unleaked_locked_test_subset"],
        "in_domain_test_full": load_items("test"),
        "eval_real_lang": load_benchmark_suite("eval_real_lang"),
        "eval_asr_noisy": load_benchmark_suite("eval_asr_noisy"),
        "eval_ood": load_benchmark_suite("eval_ood"),
        "independent_heldout_v2": independent_heldout,
    }

    m11 = TrainedExtractorModel.load(DEFAULT_MODEL_PATH)
    m12 = TrainedExtractorModel.load(V12_EXP_PATH)

    results: dict[str, Any] = {
        "frozen_baselines_sha256": {
            "khidki_trained_model.json": _sha256(DEFAULT_MODEL_PATH),
            "utterances.json": _sha256(os.path.join(AI_DIR, "dataset", "utterances.json")),
            "khidki_dl_v12_experimental.json": _sha256(V12_EXP_PATH),
            "independent_heldout_v2.json": _sha256(os.path.join(V2_DIR, "independent_heldout_v2.json")),
        },
        "isolated_nn": {"v11": {}, "v12_exp": {}},
        "adapter_pipeline": {"v11_pipeline": {}, "v12_pipeline": {}},
    }

    a11 = AiInferenceAdapter(model_path=DEFAULT_MODEL_PATH, tenant_store=PersistentTenantMemory(), timeout_ms=5000.0)
    a12 = AiInferenceAdapter(model_path=V12_EXP_PATH, tenant_store=PersistentTenantMemory(), timeout_ms=5000.0)
    for sn, its in suites.items():
        results["isolated_nn"]["v11"][sn] = eval_isolated(m11, its)
        results["isolated_nn"]["v12_exp"][sn] = eval_isolated(m12, its)
        rec = sn in ("independent_heldout_v2", "eval_real_lang", "eval_asr_noisy", "eval_ood", "dev_unfamiliar_v2")
        results["adapter_pipeline"]["v11_pipeline"][sn] = eval_adapter_with_instance(a11, sn, its, record_per_item_errors=rec)
        results["adapter_pipeline"]["v12_pipeline"][sn] = eval_adapter_with_instance(a12, sn, its, record_per_item_errors=rec)

    with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("=== ISOLATED NN COMPARISON (v11 vs v12_experimental) ===")
    for sn in suites:
        a = results["isolated_nn"]["v11"][sn]
        b = results["isolated_nn"]["v12_exp"][sn]
        print(f"  {sn:27s} | v11: {a['status_ok']:3d}/{a['n']:3d} ({a['status_acc']:5.1%}) src={a['combustion_source_acc']:5.1%} fs={a['false_safe']} ece={a['ece']:.3f} | v12: {b['status_ok']:3d}/{b['n']:3d} ({b['status_acc']:5.1%}) src={b['combustion_source_acc']:5.1%} fs={b['false_safe']} ece={b['ece']:.3f}")

    print("\n=== ADAPTER v2.0 END-TO-END PIPELINE COMPARISON (v11_pipe vs v12_pipe) ===")
    for sn in suites:
        a = results["adapter_pipeline"]["v11_pipeline"][sn]
        b = results["adapter_pipeline"]["v12_pipeline"][sn]
        print(f"  {sn:27s} | v11_pipe: {a['status_ok']:3d}/{a['n']:3d} ({a['status_acc']:5.1%}) fs={a['false_safe']} ut={a['under_triage']} ot={a['over_triage']} h2u={a['h2u']}/{a['h2u_den']} ece_raw={a['ece_extraction_conf']:.3f} ece_cal={a['ece_calibrated_risk']:.3f} | v12_pipe: {b['status_ok']:3d}/{b['n']:3d} ({b['status_acc']:5.1%}) fs={b['false_safe']} ut={b['under_triage']} ot={b['over_triage']} h2u={b['h2u']}/{b['h2u_den']} ece_raw={b['ece_extraction_conf']:.3f} ece_cal={b['ece_calibrated_risk']:.3f} p95={b['p95_ms']}ms")


if __name__ == "__main__":
    main()
