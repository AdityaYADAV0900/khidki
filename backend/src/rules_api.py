# -*- coding: utf-8 -*-
"""Rules registry endpoint (B5): GET /api/v1/rules."""
from __future__ import annotations

import os
import sys
from typing import Any

_LAYERS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "layers")
if _LAYERS_DIR not in sys.path:
    sys.path.insert(0, _LAYERS_DIR)

from khidki_rules.registry import load_registry  # noqa: E402


def get_rules() -> dict[str, Any]:
    reg_path = os.path.join(_LAYERS_DIR, "registry", "rules.json")
    return load_registry(reg_path)
