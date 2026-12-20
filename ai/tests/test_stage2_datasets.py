# -*- coding: utf-8 -*-
"""Stage 2 Dataset Quality, Leakage Hygiene & Baseline Immutability Tests."""
from __future__ import annotations

import hashlib
import json
import os

from khidki_rules import evaluate
from tools import validate_dataset as vd
from tools.build_phase11_stage2_datasets import V2_CLEAN_DIR, verify_leakage


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def test_immutable_phase9_10_baselines_untouched() -> None:
    ai_dir = os.path.dirname(V2_CLEAN_DIR)
    ai_dir = os.path.dirname(ai_dir)
    assert _sha256(os.path.join(ai_dir, "models", "khidki_trained_model.json")) == "8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6"
    assert _sha256(os.path.join(ai_dir, "dataset", "utterances.json")) == "f5baaecef2dec807ecfe2a09e1871d4f9e6714ab4698826828f850b6b35282ad"


def test_stage2_clean_datasets_schema_oracle_and_zero_leakage() -> None:
    core_split = json.load(open(os.path.join(V2_CLEAN_DIR, "core_group_split.json"), encoding="utf-8"))
    train = json.load(open(os.path.join(V2_CLEAN_DIR, "train_hinglish_balanced.json"), encoding="utf-8"))
    dev = json.load(open(os.path.join(V2_CLEAN_DIR, "dev_unfamiliar_v2.json"), encoding="utf-8"))
    heldout = json.load(open(os.path.join(V2_CLEAN_DIR, "independent_heldout_v2.json"), encoding="utf-8"))
    manifest = json.load(open(os.path.join(V2_CLEAN_DIR, "stage2_dataset_manifest.json"), encoding="utf-8"))

    assert len(core_split["core_group_tune_dev"]) >= 30
    assert len(core_split["unleaked_locked_test_subset"]) >= 150
    assert len(dev) == 60
    assert len(heldout) == 100
    assert len(train) >= 1500

    # Schema + double oracle check on dev & independent heldout
    assert vd.check(dev, allowed_splits=("dev_unfamiliar",)) == []
    assert vd.check(heldout, allowed_splits=("independent_heldout_v2",)) == []
    for it in train + dev + heldout:
        assert evaluate({"household_id": it["id"], **it["gold"]})["status"] == it["expected_status"]

    # Zero leakage across every non-historical pair
    ai_dir = os.path.dirname(os.path.dirname(V2_CLEAN_DIR))
    bench = []
    for bn in ("eval_real_lang", "eval_asr_noisy", "eval_ood"):
        bench.extend(json.load(open(os.path.join(ai_dir, "dataset", "benchmarks", f"{bn}.json"), encoding="utf-8")))
    locked_test = [x for x in vd.load() if x["split"] == "test"]
    leak = verify_leakage({
        "train_hinglish_balanced": train,
        "core_group_tune_dev": core_split["core_group_tune_dev"],
        "unleaked_locked_test_subset": core_split["unleaked_locked_test_subset"],
        "dev_unfamiliar_v2": dev,
        "independent_heldout_v2": heldout,
        "locked_test_historical": locked_test,
        "phase2_disjoint_all": bench,
    })
    for k in (
        "train_hinglish_balanced__vs__core_group_tune_dev",
        "train_hinglish_balanced__vs__unleaked_locked_test_subset",
        "train_hinglish_balanced__vs__dev_unfamiliar_v2",
        "train_hinglish_balanced__vs__independent_heldout_v2",
        "train_hinglish_balanced__vs__phase2_disjoint_all",
        "core_group_tune_dev__vs__independent_heldout_v2",
        "dev_unfamiliar_v2__vs__independent_heldout_v2",
    ):
        assert leak[k]["exact_nonempty_norm_overlap"] == 0, k
        assert leak[k]["shared_group_or_template_families"] == 0, k
        assert leak[k]["b_items_jaccard_ge_0_60"] == 0, k

    # Script de-confounding: Latin script in training must NOT be mostly UNKNOWN
    latin_train = [x for x in train if x.get("script") == "latin"]
    assert len(latin_train) >= 500
    latin_non_unknown = sum(1 for x in latin_train if x["gold"]["combustion_source"] != "unknown")
    assert latin_non_unknown >= 0.50 * len(latin_train)
    assert manifest["phase2_weak_reassurance_spec_audit"]["conflict_count"] == 8
