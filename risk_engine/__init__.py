# -*- coding: utf-8 -*-
"""Deterministic safety & triage engine entrypoint for Project Khidki."""
import os
import sys

_AI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ai")
if _AI_DIR not in sys.path:
    sys.path.insert(0, _AI_DIR)

from khidki_rules import (  # noqa: E402
    DISCLAIMER_NO_HAZARD,
    RULE_SET_VERSION,
    SafetyGuardError,
    assert_safe_output,
    block_advice,
    evaluate,
    get_advice,
    get_rule_map,
    load_registry,
)

__all__ = [
    "evaluate",
    "RULE_SET_VERSION",
    "DISCLAIMER_NO_HAZARD",
    "load_registry",
    "get_rule_map",
    "block_advice",
    "get_advice",
    "assert_safe_output",
    "SafetyGuardError",
]
