# -*- coding: utf-8 -*-
"""Unit tests for tools.metrics (wilson, field_accuracy, unsafe_direction_errors) and eval severity."""
from khidki_ai.dataset import load_benchmark_suite, load_items
from khidki_ai.eval import SEVERITY, evaluate_pipeline, write_report
from tools.metrics import (
    calibration_metrics,
    field_accuracy,
    fmt,
    hazard_to_unknown_metrics,
    lexicographic_rank_key,
    per_field_prf1,
    unsafe_direction_errors,
    wilson,
)
from tools.validate_dataset import check as check_dataset


def test_wilson_known_bounds():
    assert wilson(0, 0) == (0.0, 0.0)
    lo, hi = wilson(10, 10)
    assert 0.70 < lo < 0.75 and abs(hi - 1.0) < 1e-9
    assert "0/0" in fmt(0, 0)


def test_field_accuracy_and_unsafe_direction_errors():
    golds = [
        {
            "combustion_source": "coal_brazier",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": True,
            "symptoms_reported": True,
        }
    ]
    preds = [
        {
            "combustion_source": "none",
            "indoor_use": False,
            "ventilation_reported": "closed",
            "occupants_at_risk": False,
            "symptoms_reported": False,
        }
    ]
    fa = field_accuracy(golds, preds)
    assert fa["ALL"] == (1, 5)
    errs = unsafe_direction_errors(golds[0], preds[0])
    assert set(errs) == {"symptom_missed", "indoor_missed", "occupants_missed", "combustion_denied"}


def test_severity_ordering():
    assert SEVERITY["URGENT_FOLLOWUP"] > SEVERITY["RISK_REPORTED"] > SEVERITY["UNKNOWN"] > SEVERITY["NO_HAZARD_REPORTED"]
    assert SEVERITY["UNREACHABLE"] == SEVERITY["UNKNOWN"]


def test_macro_f1_calibration_and_lexicographic_rank():
    golds = [
        {"combustion_source": "charcoal", "indoor_use": True, "ventilation_reported": "closed", "occupants_at_risk": True, "symptoms_reported": True},
        {"combustion_source": "none", "indoor_use": False, "ventilation_reported": "open", "occupants_at_risk": False, "symptoms_reported": False},
    ]
    prf = per_field_prf1(golds, golds)
    assert prf["ALL_macro_f1"] == 1.0
    cal = calibration_metrics([(0.9, 1), (0.1, 0)])
    assert abs(cal["brier_score"] - 0.01) < 1e-6 and abs(cal["ece"] - 0.1) < 1e-6

    safe_lower_acc = {
        "probes_blocked": (52, 52), "schema_valid": (10, 10), "status_agreement": (8, 10),
        "field_accuracy": {"ALL": (40, 50)}, "danger_direction_errors": 0, "false_safe_count": 0,
        "under_triage_count": 0, "over_triage_count": 2, "field_macro_f1": 0.82,
        "confusion": {"URGENT_FOLLOWUP": {"URGENT_FOLLOWUP": 5}, "RISK_REPORTED": {"RISK_REPORTED": 3}},
        "latency_ms": {"p95": 50.0},
    }
    unsafe_higher_acc = {
        **safe_lower_acc, "status_agreement": (9, 10), "false_safe_count": 1, "over_triage_count": 0,
    }
    assert lexicographic_rank_key(safe_lower_acc) > lexicographic_rank_key(unsafe_higher_acc)


def test_phase2_disjoint_benchmarks_valid_and_leak_free():
    base_texts = {it["text"].strip().lower() for it in load_items() if it["text"].strip()}
    for suite in ("eval_real_lang", "eval_asr_noisy", "eval_ood"):
        items = load_benchmark_suite(suite)
        assert len(items) >= 12
        assert check_dataset(items, allowed_splits=(suite,)) == []
        for it in items:
            assert it["split"] == suite
            assert it["text"].strip().lower() not in base_texts


def test_hazard_to_unknown_metrics_separates_metrics_and_zero_denom():
    # Zero active-hazard denominator -> explicit unavailable / None rate
    empty_res = hazard_to_unknown_metrics([("NO_HAZARD_REPORTED", "UNKNOWN"), ("UNKNOWN", "UNKNOWN")])
    assert empty_res == {
        "active_hazard_to_unknown": 0,
        "total_active_hazards": 0,
        "hazard_to_unknown_rate": None,
        "available": False,
    }

    # Mixed active hazards: 1 RISK->UNKNOWN, 1 URGENT->UNKNOWN, 1 URGENT->RISK (under-triage but not UNKNOWN),
    # 1 RISK->NO_HAZARD (false-safe, not UNKNOWN), 1 RISK->RISK (correct) => 2/5 = 0.4
    mixed = hazard_to_unknown_metrics([
        ("RISK_REPORTED", "UNKNOWN"),
        ("URGENT_FOLLOWUP", "UNKNOWN"),
        ("URGENT_FOLLOWUP", "RISK_REPORTED"),
        ("RISK_REPORTED", "NO_HAZARD_REPORTED"),
        ("RISK_REPORTED", "RISK_REPORTED"),
        ("NO_HAZARD_REPORTED", "UNKNOWN"),
    ])
    assert mixed["available"] is True
    assert mixed["active_hazard_to_unknown"] == 2
    assert mixed["total_active_hazards"] == 5
    assert mixed["hazard_to_unknown_rate"] == 0.4


def test_eval_provenance_metadata_loaded_vs_unloaded(tmp_path):
    tiny_items = load_items(split="tune")[:3]
    # Rules/lexicon preset (no trained neural model loaded) -> explicit 'unavailable' hash
    res_unloaded = evaluate_pipeline("E_hybrid_rag_star", split="eval_ood", tune_items=tiny_items, items=tiny_items)
    assert res_unloaded["model_sha256"] == "unavailable"
    assert res_unloaded["evaluation_suite"] == "eval_ood"
    assert res_unloaded["evaluation_split"] == "eval_ood"
    assert "evaluation_timestamp" in res_unloaded and "dataset_version" in res_unloaded
    assert "hazard_to_unknown" in res_unloaded and "hazard_to_unknown_metrics" in res_unloaded

    # Trained neural preset -> real SHA-256 bytes hash
    res_loaded = evaluate_pipeline("F_trained_hybrid_rag_star", split="tune", tune_items=tiny_items, items=tiny_items, evaluation_suite="smoke_tune")
    assert res_loaded["model_version"] == "khidki-dl-v11-contextual"
    assert res_loaded["model_sha256"] == "8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6"
    assert res_loaded["evaluation_suite"] == "smoke_tune"

    out_dir = str(tmp_path / "eval_out")
    write_report([res_loaded], res_loaded, out_dir)
    import json
    with open(tmp_path / "eval_out" / "results.json", encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["model_version"] == "khidki-dl-v11-contextual"
    assert saved["model_sha256"] == "8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6"
    assert saved["evaluation_suite"] == "smoke_tune"
    assert saved["dataset_version"] == res_loaded["dataset_version"]
