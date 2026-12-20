# -*- coding: utf-8 -*-
"""Seed script (B0-T4): loads synthetic households from backend/samples/seed_households.json."""
from __future__ import annotations

import json
import os
from typing import Any

from ..src.households import create_household
from ..src.storage import InMemoryKhidkiStore

_SAMPLES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples", "seed_households.json")


def seed_store(store: InMemoryKhidkiStore, path: str | None = None) -> list[dict[str, Any]]:
    p = path or _SAMPLES_PATH
    with open(p, encoding="utf-8") as f:
        rows = json.load(f)
    seeded = []
    for row in rows:
        seeded.append(create_household(store, row, actor="seed_script"))
    return seeded


if __name__ == "__main__":
    st = InMemoryKhidkiStore()
    out = seed_store(st)
    print(f"Seeded {len(out)} synthetic households.")
