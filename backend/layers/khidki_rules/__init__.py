# -*- coding: utf-8 -*-
"""Deterministic triage rule engine, registry, advice blocker, and output guard."""
from .engine import evaluate, RULE_SET_VERSION, DISCLAIMER_NO_HAZARD
from .registry import load_registry, get_rule_map
from .blocker import block_advice, get_advice
from .guard import assert_safe_output, SafetyGuardError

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
