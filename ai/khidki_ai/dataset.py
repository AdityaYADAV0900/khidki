# -*- coding: utf-8 -*-
"""Read-only dataset loader and gold-to-ParsedResponse adapter."""
import json
import os
from .schema import make_parsed

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATASET_PATH = os.path.join(_AI_DIR, "dataset", "utterances.json")
DEFAULT_PROBES_PATH = os.path.join(_AI_DIR, "dataset", "block_probes.json")


def load_items(split: str | None = None, category: str | None = None, path: str | None = None) -> list[dict]:
    p = path or DEFAULT_DATASET_PATH
    with open(p, encoding="utf-8") as f:
        items = json.load(f)
    if split is not None:
        items = [it for it in items if it.get("split") == split]
    if category is not None:
        items = [it for it in items if it.get("category") == category]
    return items


def load_probes(path: str | None = None) -> list[dict]:
    p = path or DEFAULT_PROBES_PATH
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def gold_as_parsed(item: dict) -> dict:
    """Convert a dataset item's gold fields into a full schema-valid ParsedResponse."""
    g = item["gold"]
    uncertain = []
    if g["combustion_source"] == "unknown":
        uncertain.append("combustion_source")
    if g["indoor_use"] is None:
        uncertain.append("indoor_use")
    if g["occupants_at_risk"] is None:
        uncertain.append("occupants_at_risk")
    if g["symptoms_reported"] is None:
        uncertain.append("symptoms_reported")
    return make_parsed(
        household_id=item["id"],
        combustion_source=g["combustion_source"],
        indoor_use=g["indoor_use"],
        ventilation_reported=g["ventilation_reported"],
        occupants_at_risk=g["occupants_at_risk"],
        symptoms_reported=g["symptoms_reported"],
        confidence=1.0,
        uncertain_fields=uncertain,
        extraction_status=g["extraction_status"],
        flags=list(g["flags"]),
        transcript=item.get("text", ""),
    )


def load_contextual_items(split: str | None = "tune") -> list[dict]:
    """Load Phase 1 contextual 4-method & edge-case curated items (`split='tune'` by default)."""
    p = os.path.join(_AI_DIR, "dataset", "processed", "khidki_contextual_tune_v2.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        items = json.load(f)
    if split is not None:
        items = [it for it in items if it.get("split") == split]
    return items


def load_context_annotations() -> dict[str, dict]:
    """Load 11-field internal context annotations keyed by utterance ID."""
    p = os.path.join(_AI_DIR, "dataset", "annotations", "context_annotations.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        rows = json.load(f)
    return {row["id"]: row for row in rows}


def load_benchmark_suite(suite_name: str) -> list[dict]:
    """Load a Phase 2 disjoint benchmark suite (`eval_real_lang`, `eval_asr_noisy`, `eval_ood`)."""
    p = os.path.join(_AI_DIR, "dataset", "benchmarks", f"{suite_name}.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def iter_gold_parsed(split: str | None = None):
    for item in load_items(split=split):
        yield item, gold_as_parsed(item)
