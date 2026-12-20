import json, os, sys
from khidki_ai.dataset import load_context_annotations, load_contextual_items
from tools import validate_dataset as v
def test_dataset_valid():
    items = v.load(); assert len(items) >= 400
    assert v.check(items) == []
def test_core_ids_present():
    ids = {i["id"] for i in v.load()}; assert all(f"U{n:02d}" in ids for n in range(1, 32))
def test_split_both_nonempty():
    it = v.load(); assert sum(i["split"] == "test" for i in it) > 100 and sum(i["split"] == "tune" for i in it) > 100
def test_contextual_v2_and_provenance_manifests():
    assert v.check_contextual_v2() == []
    v2 = load_contextual_items("tune")
    assert len(v2) >= 31
    anns = load_context_annotations()
    assert len(anns) == len(v.load()) + len(v2)
    ai_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for fn in ("raw_sources.json", "processed_manifest.json", "splits_manifest.json"):
        p = os.path.join(ai_dir, "dataset", "manifests", fn)
        assert os.path.exists(p), f"Missing {fn}"
    splits = json.load(open(os.path.join(ai_dir, "dataset", "manifests", "splits_manifest.json"), encoding="utf-8"))
    assert splits["leakage_checks"]["nonempty_normalized_overlap_tune_test"] == 0
    assert splits["leakage_checks"]["shared_template_families_v2_vs_test"] == 0
