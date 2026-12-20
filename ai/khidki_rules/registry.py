# -*- coding: utf-8 -*-
"""Rule registry loader for ai/registry/rules.json."""
import json
import os
from functools import lru_cache

_RULES_DIR = os.path.dirname(os.path.abspath(__file__))
_AI_DIR = os.path.dirname(_RULES_DIR)
DEFAULT_REGISTRY_PATH = os.path.join(_AI_DIR, "registry", "rules.json")


@lru_cache(maxsize=4)
def load_registry(path: str | None = None) -> dict:
    p = path or DEFAULT_REGISTRY_PATH
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def get_rule_map(path: str | None = None) -> dict[str, dict]:
    reg = load_registry(path)
    return {r["id"]: r for r in reg.get("rules", [])}


def approved_advice_texts(path: str | None = None) -> set[str]:
    reg = load_registry(path)
    out = set()
    for r in reg.get("rules", []):
        if r.get("kind") in ("ADVICE", "EMERGENCY") and r.get("review_status") == "APPROVED":
            txt = r.get("approved_text") or r.get("excerpt")
            if txt:
                out.add(txt)
    return out
