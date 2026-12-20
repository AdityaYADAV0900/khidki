# -*- coding: utf-8 -*-
"""Bilingual (Hindi / Hinglish / English) DL Intent & Dashboard Action Router for Nami.

Pure-Python inference (zero torch/numpy dependency in Lambda/backend) with PyTorch SwiGLU+LayerNorm training.
"""
from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from collections import Counter
from operator import mul
from typing import Any

from .trainer import _layer_norm_vec, _sigmoid_safe, _softmax

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_INTENT_MODEL_PATH = os.path.join(_AI_DIR, "models", "nami_intent_model.json")

NAMI_INTENTS: list[str] = [
    "identity",
    "greeting_casual",
    "schedule_ask",
    "task_nav_dash",
    "task_nav_voice",
    "task_nav_settings",
    "task_nav_rules",
    "task_status",
    "task_trigger_checkin",
    "task_dial",
    "task_mute",
    "general_chat",
]


def intent_ngrams(text: str) -> Counter:
    norm = unicodedata.normalize("NFC", (text or "").lower().strip())
    words = re.findall(r"[\w\u0900-\u097F]+", norm)
    feats: Counter = Counter()
    for i, w in enumerate(words):
        feats[f"w:{w}"] += 1
        if i + 1 < len(words):
            feats[f"b:{w}_{words[i + 1]}"] += 1
    padded = f"^{norm}$"
    for n in (3, 4):
        for i in range(max(0, len(padded) - n + 1)):
            feats[f"c{n}:{padded[i : i + n]}"] += 1
    return feats


class NamiIntentModel:
    """Fast pure-Python SwiGLU + Residual Linear classifier for bilingual Nami intents & UI tasks."""

    def __init__(self, artifact: dict[str, Any]) -> None:
        self.vocab: dict[str, int] = artifact["vocab"]
        self.idf: list[float] = artifact["idf"]
        self.classes: list[str] = artifact["classes"]
        self.bias: list[float] = artifact["bias"]
        self.w_lin: list[dict[int, float]] = [
            {int(k): float(v) for k, v in d.items()} for d in artifact["w_lin"]
        ]
        mlp = artifact.get("mlp") or {}
        self.hidden_dim: int = int(mlp.get("hidden_dim", 0))
        self.b1: list[float] = list(mlp.get("b1") or [])
        self.b_g: list[float] = list(mlp.get("b_g") or [])
        self.ln_w: list[float] = list(mlp.get("ln_w") or [])
        self.ln_b: list[float] = list(mlp.get("ln_b") or [])
        self.w1: dict[int, list[float]] = {int(k): [float(x) for x in r] for k, r in (mlp.get("w1") or {}).items()}
        self.w_g: dict[int, list[float]] = {int(k): [float(x) for x in r] for k, r in (mlp.get("w_g") or {}).items()}
        self.w2: list[list[float]] = [[float(x) for x in r] for r in (mlp.get("w2") or [])]

    @classmethod
    def load(cls, path: str | None = None) -> "NamiIntentModel | None":
        p = path or DEFAULT_INTENT_MODEL_PATH
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf-8") as f:
            return cls(json.load(f))

    def _featurize(self, text: str) -> dict[int, float]:
        tf = intent_ngrams(text)
        vec: dict[int, float] = {}
        sq = 0.0
        for feat, cnt in tf.items():
            idx = self.vocab.get(feat)
            if idx is not None:
                val = (1.0 + math.log(cnt)) * self.idf[idx]
                vec[idx] = val
                sq += val * val
        if sq > 0.0:
            inv = 1.0 / math.sqrt(sq)
            for idx in vec:
                vec[idx] *= inv
        return vec

    def predict(self, text: str) -> tuple[str, float, dict[str, float]]:
        x = self._featurize(text)
        logits = [
            self.bias[c] + sum(self.w_lin[c].get(fi, 0.0) * fv for fi, fv in x.items())
            for c in range(len(self.classes))
        ]
        if self.hidden_dim > 0 and self.w1:
            h = list(self.b1)
            bg = list(self.b_g)
            for fi, fv in x.items():
                r1 = self.w1.get(fi)
                if r1 is not None:
                    for j in range(self.hidden_dim):
                        h[j] += fv * r1[j]
                rg = self.w_g.get(fi)
                if rg is not None:
                    for j in range(self.hidden_dim):
                        bg[j] += fv * rg[j]
            h = _layer_norm_vec(h, self.ln_w, self.ln_b)
            h = [(h[j] * _sigmoid_safe(h[j])) * _sigmoid_safe(bg[j]) for j in range(self.hidden_dim)]
            for c in range(len(self.classes)):
                logits[c] += sum(map(mul, self.w2[c], h))
        probs = _softmax(logits)
        best_i = max(range(len(probs)), key=lambda i: probs[i])
        return (
            self.classes[best_i],
            round(probs[best_i], 4),
            {self.classes[i]: round(probs[i], 4) for i in range(len(self.classes))},
        )
