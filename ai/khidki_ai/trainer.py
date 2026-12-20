# -*- coding: utf-8 -*-
"""Multi-task L2-regularized Multinomial Logistic Regression trainer with 5-fold CV fine-tuning.

Trained & fine-tuned strictly on split='tune' utterances using sublinear TF-IDF word (1-2 gram)
+ char (3-5 gram) features, class-balanced + handcrafted-aware sample weighting, and 5-fold CV
hyperparameter selection.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import unicodedata
from collections import Counter
from operator import mul
from typing import Any

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover - optional training speedup
    np = None  # type: ignore

try:
    import torch  # type: ignore
    import torch.nn as nn  # type: ignore
    import torch.nn.functional as F  # type: ignore
except ImportError:  # pragma: no cover - pure-Python / NumPy fallback
    torch = None  # type: ignore
    nn = None  # type: ignore
    F = None  # type: ignore

from .cross_script import cross_script_ngrams, cross_script_seq_tokens
from .dataset import load_items
from .rag import _ngrams

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL_PATH = os.path.join(_AI_DIR, "models", "khidki_trained_model.json")
DEFAULT_EXT_AUG_PATH = os.path.join(_AI_DIR, "dataset", "external_tune_aug.json")

TASKS: dict[str, list[str]] = {
    "combustion_source": [
        "coal_brazier",
        "wood_fire",
        "charcoal",
        "other_combustion",
        "electric_heater",
        "none",
        "unknown",
    ],
    "indoor_use": ["true", "false", "null"],
    "ventilation_reported": ["open", "closed", "unknown"],
    "occupants_at_risk": ["true", "false", "null"],
    "symptoms_reported": ["true", "false", "null"],
}

# Hyperparameters selected by 5-fold CV on split="tune" + large-scale corpus sweep
BEST_CV_HYPERPARAMS: dict[str, dict[str, Any]] = {
    "combustion_source": {"epochs": 24, "lr": 0.65, "l2": 2e-5},
    "indoor_use": {"epochs": 26, "lr": 0.65, "l2": 2e-5},
    "ventilation_reported": {"epochs": 24, "lr": 0.60, "l2": 2e-5},
    "occupants_at_risk": {"epochs": 22, "lr": 0.55, "l2": 2e-5},
    "symptoms_reported": {"epochs": 26, "lr": 0.65, "l2": 2e-5},
}


def encode_label(val: Any) -> str:
    if val is True:
        return "true"
    if val is False:
        return "false"
    if val is None:
        return "null"
    return str(val)


def decode_label(field: str, label: str) -> Any:
    if field in ("indoor_use", "occupants_at_risk", "symptoms_reported"):
        if label == "true":
            return True
        if label == "false":
            return False
        return None
    return label


def _softmax(logits: list[float], temperature: float = 1.0) -> list[float]:
    t = temperature if temperature > 1e-4 else 1.0
    scaled = [x / t for x in logits]
    m = max(scaled)
    exps = [math.exp(max(-40.0, x - m)) for x in scaled]
    s = sum(exps) or 1.0
    return [e / s for e in exps]


_MAX_SEQ_LEN = 36


def _tokenize_ordered(text: str, max_len: int = _MAX_SEQ_LEN) -> list[str]:
    norm = unicodedata.normalize("NFC", (text or "").lower())
    return re.findall(r"[\w\u0900-\u097F]+", norm)[:max_len]


def _quantize_mat_q8(rows: list[list[float]]) -> list[list[Any]]:
    """Quantize dense float matrix rows into compact [scale, [q_int8...]] pairs."""
    out: list[list[Any]] = []
    for row in rows:
        if not row:
            out.append([1.0, []])
            continue
        mx = max(abs(float(v)) for v in row)
        if mx <= 1e-9:
            out.append([0.0, [0] * len(row)])
        else:
            sc = mx / 127.0
            out.append([round(sc, 6), [max(-127, min(127, int(round(float(v) / sc)))) for v in row]])
    return out


def _dequantize_mat_q8(qrows: Any) -> list[list[float]]:
    out: list[list[float]] = []
    for item in qrows:
        if isinstance(item, list) and len(item) == 2 and isinstance(item[1], list):
            sc = float(item[0])
            out.append([sc * q for q in item[1]])
        else:
            out.append([float(v) for v in item])
    return out


def _dequantize_sparse_q8(qdict: dict[str, Any]) -> dict[int, list[float]]:
    out: dict[int, list[float]] = {}
    for k, val in qdict.items():
        idx = int(k)
        if isinstance(val, list) and len(val) == 2 and isinstance(val[1], list):
            sc = float(val[0])
            out[idx] = [sc * q for q in val[1]]
        else:
            out[idx] = [float(v) for v in val]
    return out


def _featurize(text: str, vocab: dict[str, int], idf: list[float], *, feature_mode: str = "legacy_v11") -> dict[int, float]:
    tf = cross_script_ngrams(text) if feature_mode == "cross_script_phonetic_v1" else _ngrams(text)
    vec: dict[int, float] = {}
    sq = 0.0
    for feat, cnt in tf.items():
        idx = vocab.get(feat)
        if idx is not None:
            sub_tf = 1.0 + math.log(cnt) if cnt > 0 else 0.0
            w = sub_tf * idf[idx]
            vec[idx] = w
            sq += w * w
    if sq > 0.0:
        inv = 1.0 / math.sqrt(sq)
        for idx in vec:
            vec[idx] *= inv
    return vec


def _fit_single_head(
    xs: list[dict[int, float]],
    ys: list[int],
    sample_weights: list[float],
    k_cls: int,
    *,
    epochs: int,
    lr: float,
    l2: float,
    seed: int,
) -> tuple[list[dict[int, float]], list[float]]:
    if np is not None and len(xs) >= 1500:
        return _fit_single_head_numpy(xs, ys, sample_weights, k_cls, epochs=epochs, lr=lr, l2=l2, seed=seed)

    rnd = random.Random(seed)
    order = list(range(len(xs)))
    max_fi = max((max(x.keys()) for x in xs if x), default=-1) + 1
    weights: list[list[float]] = [[0.0] * max_fi for _ in range(k_cls)]
    bias = [0.0] * k_cls
    x_items = [list(x.items()) for x in xs]

    for ep in range(epochs):
        rnd.shuffle(order)
        step_lr = lr / (1.0 + 0.04 * ep)
        decay = 1.0 - step_lr * l2
        for idx in order:
            pairs = x_items[idx]
            y = ys[idx]
            sw = sample_weights[idx]
            logits = []
            for c in range(k_cls):
                wc = weights[c]
                s = bias[c]
                for fi, fv in pairs:
                    s += wc[fi] * fv
                logits.append(s)
            probs = _softmax(logits)
            for c in range(k_cls):
                grad = (probs[c] - (1.0 if c == y else 0.0)) * sw
                bias[c] -= step_lr * grad
                step_g = step_lr * grad
                wc = weights[c]
                for fi, fv in pairs:
                    wc[fi] = wc[fi] * decay - step_g * fv

    sparse_weights = [
        {fi: w for fi, w in enumerate(wc) if abs(w) >= 1e-3}
        for wc in weights
    ]
    return sparse_weights, bias


def _fit_single_head_numpy(
    xs: list[dict[int, float]],
    ys: list[int],
    sample_weights: list[float],
    k_cls: int,
    *,
    epochs: int,
    lr: float,
    l2: float,
    seed: int,
) -> tuple[list[dict[int, float]], list[float]]:
    """Fast BLAS mini-batch vectorized NumPy SGD (X_b @ W) for 20k+ items -> sparse JSON export."""
    assert np is not None
    n = len(xs)
    max_fi = max((max(x.keys()) for x in xs if x), default=-1) + 2  # last index = pad slot
    pad_col = max_fi - 1
    max_nnz = min(140, max((len(x) for x in xs), default=1))

    f_idx = np.full((n, max_nnz), pad_col, dtype=np.int32)
    f_val = np.zeros((n, max_nnz), dtype=np.float32)
    for i, x in enumerate(xs):
        if not x:
            continue
        pairs = sorted(x.items(), key=lambda kv: kv[1], reverse=True)[:max_nnz]
        m = len(pairs)
        f_idx[i, :m] = [p[0] for p in pairs]
        f_val[i, :m] = [p[1] for p in pairs]

    y_arr = np.asarray(ys, dtype=np.int32)
    sw_arr = np.asarray(sample_weights, dtype=np.float32)
    W = np.zeros((max_fi, k_cls), dtype=np.float32)
    b = np.zeros((k_cls,), dtype=np.float32)
    rng = np.random.default_rng(seed)
    batch_size = 1024
    row_base = np.arange(batch_size, dtype=np.int32)[:, None]

    for ep in range(epochs):
        perm = rng.permutation(n)
        step_lr = float(lr / (1.0 + 0.04 * ep))
        ep_decay = float(max(0.0, 1.0 - step_lr * l2 * 10.0))
        for start in range(0, n, batch_size):
            bi = perm[start:start + batch_size]
            bs = len(bi)
            idx_b = f_idx[bi]
            val_b = f_val[bi]
            yb = y_arr[bi]
            swb = sw_arr[bi]

            uniq_cols, inv = np.unique(idx_b, return_inverse=True)
            inv = inv.reshape(bs, max_nnz)
            X_sub = np.zeros((bs, len(uniq_cols)), dtype=np.float32)
            X_sub[row_base[:bs], inv] = val_b

            W_sub = W[uniq_cols]
            logits = X_sub @ W_sub + b
            logits -= logits.max(axis=1, keepdims=True)
            exps = np.exp(logits)
            probs = exps / exps.sum(axis=1, keepdims=True)

            probs[np.arange(bs), yb] -= 1.0
            grad_logits = probs * swb[:, None]
            b -= step_lr * grad_logits.mean(axis=0) * min(10.0, float(bs) ** 0.5)
            W[uniq_cols] = W_sub - (X_sub.T @ grad_logits) * step_lr
            W[pad_col] = 0.0
        W *= ep_decay

    sparse_weights: list[dict[int, float]] = []
    for c in range(k_cls):
        col = W[:pad_col, c]
        nz = np.flatnonzero(np.abs(col) >= 1e-3)
        sparse_weights.append({int(fi): float(col[fi]) for fi in nz})
    return sparse_weights, [float(v) for v in b]


def _fit_single_head_torch_mlp(
    xs: list[dict[int, float]],
    ys: list[int],
    sample_weights: list[float],
    k_cls: int,
    *,
    vocab_size: int | None = None,
    hidden_dim: int = 48,
    epochs: int = 24,
    lr: float = 0.015,
    l2: float = 1e-4,
    seed: int = 20261217,
    use_swiglu: bool = True,
    focal_gamma: float = 1.5,
    label_smoothing: float = 0.04,
) -> tuple[list[dict[int, float]], list[float], dict[str, Any] | None]:
    """Train sparse Linear skip + Deep Learning SwiGLU + LayerNorm + Focal Loss head via EmbeddingBag."""
    assert torch is not None and nn is not None and F is not None
    torch.manual_seed(seed)
    n = len(xs)
    d = vocab_size or (max((max(x.keys()) for x in xs if x), default=-1) + 1)
    d = max(1, d)

    # Shuffle once before flattening so mini-batches use zero-copy C++ tensor slicing!
    perm_all = list(range(n))
    rng = random.Random(seed)
    rng.shuffle(perm_all)

    offsets_list: list[int] = [0]
    idx_flat: list[int] = []
    val_flat: list[float] = []
    y_shuf: list[int] = []
    sw_shuf: list[float] = []
    for orig_i in perm_all:
        x = xs[orig_i]
        y_shuf.append(ys[orig_i])
        sw_shuf.append(sample_weights[orig_i])
        if x:
            for fi, fv in x.items():
                idx_flat.append(fi)
                val_flat.append(fv)
        else:
            idx_flat.append(0)
            val_flat.append(0.0)
        offsets_list.append(len(idx_flat))

    all_idx = torch.tensor(idx_flat, dtype=torch.long)
    all_val = torch.tensor(val_flat, dtype=torch.float32)
    off_arr = offsets_list
    off_t = torch.tensor(offsets_list[:-1], dtype=torch.long)
    y_all = torch.tensor(y_shuf, dtype=torch.long)
    sw_all = torch.tensor(sw_shuf, dtype=torch.float32)

    class _ResidualSparseHead(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.emb_lin = nn.EmbeddingBag(d, k_cls, mode="sum", sparse=True)
            nn.init.zeros_(self.emb_lin.weight)
            self.b2 = nn.Parameter(torch.zeros(k_cls))
            if hidden_dim > 0:
                self.emb_h = nn.EmbeddingBag(d, hidden_dim, mode="sum", sparse=True)
                nn.init.normal_(self.emb_h.weight, mean=0.0, std=0.03)
                self.b1 = nn.Parameter(torch.zeros(hidden_dim))
                self.ln = nn.LayerNorm(hidden_dim)
                self.w2 = nn.Parameter(torch.randn(k_cls, hidden_dim) * 0.04)
                if use_swiglu:
                    self.emb_g = nn.EmbeddingBag(d, hidden_dim, mode="sum", sparse=True)
                    nn.init.normal_(self.emb_g.weight, mean=0.0, std=0.03)
                    self.b_g = nn.Parameter(torch.zeros(hidden_dim))
                else:
                    self.emb_g = None
            else:
                self.emb_h = None
                self.emb_g = None

        def forward(self, b_idx: Any, b_off: Any, b_val: Any) -> Any:
            out = self.emb_lin(b_idx, b_off, per_sample_weights=b_val) + self.b2
            if self.emb_h is not None:
                v = self.ln(self.emb_h(b_idx, b_off, per_sample_weights=b_val) + self.b1)
                if self.emb_g is not None:
                    g = torch.sigmoid(self.emb_g(b_idx, b_off, per_sample_weights=b_val) + self.b_g)
                    h = F.silu(v) * g
                else:
                    h = F.relu(v)
                h = F.dropout(h, p=0.15, training=self.training)
                out = out + h @ self.w2.t()
            return out

    model = _ResidualSparseHead()
    sparse_params = [model.emb_lin.weight]
    dense_params = [model.b2]
    if model.emb_h is not None:
        sparse_params.append(model.emb_h.weight)
        dense_params.extend([model.b1, model.w2, model.ln.weight, model.ln.bias])
        if model.emb_g is not None:
            sparse_params.append(model.emb_g.weight)
            dense_params.append(model.b_g)
    opt_sparse = torch.optim.SparseAdam(sparse_params, lr=lr)
    opt_dense = torch.optim.AdamW(dense_params, lr=lr, weight_decay=l2)
    batch_size = 1024 if n >= 4000 else 128
    blocks = [(s, min(n, s + batch_size)) for s in range(0, n, batch_size)]

    model.train()
    for _ in range(epochs):
        rng.shuffle(blocks)
        for s, e in blocks:
            p0 = off_arr[s]
            p1 = off_arr[e]
            logits = model(all_idx[p0:p1], off_t[s:e] - p0, all_val[p0:p1])
            yb = y_all[s:e]
            ce = F.cross_entropy(logits, yb, reduction="none", label_smoothing=label_smoothing)
            if focal_gamma > 0.0:
                with torch.no_grad():
                    pt = F.softmax(logits, dim=1).gather(1, yb.unsqueeze(1)).squeeze(1).clamp(1e-4, 1.0)
                    focal_w = (1.0 - pt) ** focal_gamma
            else:
                focal_w = 1.0
            loss = (ce * focal_w * sw_all[s:e]).mean()
            opt_sparse.zero_grad()
            opt_dense.zero_grad()
            loss.backward()
            opt_sparse.step()
            opt_dense.step()

    model.eval()
    with torch.no_grad():
        w_lin = model.emb_lin.weight.cpu().numpy()
        bias_out = [float(v) for v in model.b2.cpu().tolist()]
        sparse_weights = []
        for c in range(k_cls):
            col = w_lin[:, c]
            nz = [int(i) for i in col.nonzero()[0] if abs(float(col[i])) >= 0.008] if np is None else [int(i) for i in np.flatnonzero(np.abs(col) >= 0.008)]
            sparse_weights.append({fi: round(float(col[fi]), 4) for fi in nz})

        mlp_out: dict[str, Any] | None = None
        if hidden_dim > 0 and model.emb_h is not None:
            w1 = model.emb_h.weight.cpu().numpy()
            b1_list = [round(float(v), 5) for v in model.b1.cpu().tolist()]
            w2_list = [[round(float(v), 5) for v in row] for row in model.w2.cpu().tolist()]
            if np is not None:
                nz_rows = np.flatnonzero(np.abs(w1).max(axis=1) >= 0.12)
                w1_sparse = {int(fi): [round(float(v), 3) for v in w1[fi].tolist()] for fi in nz_rows}
            else:
                w1_sparse = {
                    fi: [round(float(v), 3) for v in w1[fi]]
                    for fi in range(len(w1))
                    if max(abs(float(v)) for v in w1[fi]) >= 0.12
                }
            mlp_out = {
                "hidden_dim": hidden_dim,
                "activation": "swiglu" if use_swiglu else "relu",
                "b1": b1_list,
                "W1": w1_sparse,
                "W2": w2_list,
                "ln_w": [round(float(v), 5) for v in model.ln.weight.cpu().tolist()],
                "ln_b": [round(float(v), 5) for v in model.ln.bias.cpu().tolist()],
            }
            if model.emb_g is not None:
                wg = model.emb_g.weight.cpu().numpy()
                if np is not None:
                    nz_g = np.flatnonzero(np.abs(wg).max(axis=1) >= 0.12)
                    wg_sparse = {int(fi): [round(float(v), 3) for v in wg[fi].tolist()] for fi in nz_g}
                else:
                    wg_sparse = {
                        fi: [round(float(v), 3) for v in wg[fi]]
                        for fi in range(len(wg))
                        if max(abs(float(v)) for v in wg[fi]) >= 0.12
                    }
                mlp_out["b_g"] = [round(float(v), 5) for v in model.b_g.cpu().tolist()]
                mlp_out["W_gate"] = wg_sparse
    return sparse_weights, bias_out, mlp_out


def _fit_single_head_ext(
    xs: list[dict[int, float]],
    ys: list[int],
    sample_weights: list[float],
    k_cls: int,
    *,
    epochs: int,
    lr: float,
    l2: float,
    seed: int,
    hidden_dim: int = 0,
    vocab_size: int | None = None,
) -> tuple[list[dict[int, float]], list[float], dict[str, Any] | None]:
    if torch is not None and (hidden_dim > 0 or len(xs) >= 1500):
        return _fit_single_head_torch_mlp(
            xs, ys, sample_weights, k_cls,
            vocab_size=vocab_size, hidden_dim=hidden_dim, epochs=epochs, lr=lr, l2=l2, seed=seed,
        )
    w, b = _fit_single_head(xs, ys, sample_weights, k_cls, epochs=epochs, lr=lr, l2=l2, seed=seed)
    return w, b, None


def _sigmoid_safe(z: float) -> float:
    if z >= 30.0:
        return 1.0
    if z <= -30.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def _layer_norm_vec(h: list[float], ln_w: list[float] | None, ln_b: list[float] | None) -> list[float]:
    if not ln_w or not ln_b or not h:
        return h
    h_dim = len(h)
    mean = sum(h) / h_dim
    var = sum((v - mean) * (v - mean) for v in h) / h_dim
    inv_std = 1.0 / math.sqrt(var + 1e-5)
    return [((h[j] - mean) * inv_std) * ln_w[j] + ln_b[j] for j in range(h_dim)]


def _encode_seq_trunk(text: str, seq_trunk: dict[str, Any]) -> list[float]:
    """Fast C-accelerated pure-Python forward pass for ordered SeqAttn + Conv1D + SwiGLU Trunk."""
    tok_vocab: dict[str, int] = seq_trunk["seq_vocab"]
    max_len = int(seq_trunk.get("max_len", _MAX_SEQ_LEN))
    if seq_trunk.get("feature_mode") == "cross_script_phonetic_v1":
        tokens = cross_script_seq_tokens(text, max_len=max_len)
    else:
        tokens = _tokenize_ordered(text, max_len=max_len)
    ids = [tok_vocab.get(t, 1) for t in tokens] or [0]
    L = len(ids)
    D = int(seq_trunk["d_seq"])
    emb = seq_trunk["emb"]
    pos = seq_trunk["pos"]

    # 1. Token + Positional Embeddings
    x = [
        [a + b for a, b in zip(emb[ids[t]], pos[min(t, len(pos) - 1)])]
        for t in range(L)
    ]

    # 2. 1D Temporal Conv (kernel=3, pad=1) + SiLU + Residual + LayerNorm
    cw0, cw1, cw2 = seq_trunk["cw0"], seq_trunk["cw1"], seq_trunk["cw2"]
    conv_b = seq_trunk["conv_b"]
    conv_ln_w = seq_trunk["conv_ln_w"]
    conv_ln_b = seq_trunk["conv_ln_b"]
    x_c: list[list[float]] = []
    for t in range(L):
        res_t = [0.0] * D
        prev_v = x[t - 1] if t > 0 else None
        curr_v = x[t]
        next_v = x[t + 1] if t + 1 < L else None
        for oc in range(D):
            s = conv_b[oc] + sum(map(mul, cw1[oc], curr_v))
            if prev_v is not None:
                s += sum(map(mul, cw0[oc], prev_v))
            if next_v is not None:
                s += sum(map(mul, cw2[oc], next_v))
            res_t[oc] = curr_v[oc] + s * _sigmoid_safe(s)
        x_c.append(_layer_norm_vec(res_t, conv_ln_w, conv_ln_b))

    # 3. 2-Head Scaled Dot-Product Self-Attention + Residual + LayerNorm
    d_h = D // 2
    inv_sqrt_dh = 1.0 / math.sqrt(d_h)
    wq, wk, wv, wo = seq_trunk["wq"], seq_trunk["wk"], seq_trunk["wv"], seq_trunk["wo"]
    bq, bk, bv, bo = seq_trunk["bq"], seq_trunk["bk"], seq_trunk["bv"], seq_trunk["bo"]
    attn_ln_w, attn_ln_b = seq_trunk["attn_ln_w"], seq_trunk["attn_ln_b"]

    Q = [[bq[o] + sum(map(mul, wq[o], x_c[t])) for o in range(D)] for t in range(L)]
    K = [[bk[o] + sum(map(mul, wk[o], x_c[t])) for o in range(D)] for t in range(L)]
    V = [[bv[o] + sum(map(mul, wv[o], x_c[t])) for o in range(D)] for t in range(L)]

    h_seq: list[list[float]] = []
    attn_out_all = [[0.0] * D for _ in range(L)]
    for h_i in range(2):
        off = h_i * d_h
        end = off + d_h
        K_h = [K[s_t][off:end] for s_t in range(L)]
        V_h = [V[s_t][off:end] for s_t in range(L)]
        for t in range(L):
            qh = Q[t][off:end]
            w_att = _softmax([sum(map(mul, qh, K_h[s_t])) * inv_sqrt_dh for s_t in range(L)])
            at_row = attn_out_all[t]
            for s_t, wa in enumerate(w_att):
                if wa > 1e-4:
                    vs = V_h[s_t]
                    for k in range(d_h):
                        at_row[off + k] += wa * vs[k]

    for t in range(L):
        at_v = attn_out_all[t]
        xc_v = x_c[t]
        h_seq.append(_layer_norm_vec([xc_v[o] + bo[o] + sum(map(mul, wo[o], at_v)) for o in range(D)], attn_ln_w, attn_ln_b))

    # 4. Dual Pooling (Mean + Attention-Weighted Pool) -> Shared SwiGLU Trunk
    mean_p = [0.0] * D
    inv_l = 1.0 / L
    for ht in h_seq:
        for j in range(D):
            mean_p[j] += ht[j] * inv_l
    w_pool = seq_trunk["w_pool"]
    b_pool = seq_trunk["b_pool"]
    pool_w = _softmax([b_pool + sum(map(mul, w_pool, h_seq[t])) for t in range(L)])
    att_p = [0.0] * D
    for t, pw in enumerate(pool_w):
        ht = h_seq[t]
        for j in range(D):
            att_p[j] += pw * ht[j]
    concat = mean_p + att_p

    t_dim = int(seq_trunk["trunk_dim"])
    wt1, wtg = seq_trunk["wt1"], seq_trunk["wtg"]
    bt1, btg = seq_trunk["bt1"], seq_trunk["btg"]
    trunk_ln_w, trunk_ln_b = seq_trunk["trunk_ln_w"], seq_trunk["trunk_ln_b"]
    hv = _layer_norm_vec([bt1[j] + sum(map(mul, wt1[j], concat)) for j in range(t_dim)], trunk_ln_w, trunk_ln_b)
    hg = [btg[j] + sum(map(mul, wtg[j], concat)) for j in range(t_dim)]
    return [(hv[j] * _sigmoid_safe(hv[j])) * _sigmoid_safe(hg[j]) for j in range(t_dim)]


def _predict_head(
    x: dict[int, float],
    weights: list[dict[int, float]],
    bias: list[float],
    mlp: dict[str, Any] | None = None,
    *,
    z_seq: list[float] | None = None,
    w_seq: list[list[float]] | None = None,
    temperature: float = 1.0,
) -> tuple[int, list[float]]:
    logits = [
        bias[c] + sum(weights[c].get(fi, 0.0) * fv for fi, fv in x.items())
        for c in range(len(bias))
    ]
    if mlp is not None:
        h = list(mlp["b1"])
        h_dim = len(h)
        w1 = mlp["W1"]
        for fi, fv in x.items():
            row = w1.get(fi)
            if row is not None:
                for j in range(h_dim):
                    h[j] += fv * row[j]

        ln_w = mlp.get("ln_w")
        ln_b = mlp.get("ln_b")
        if ln_w and ln_b:
            h = _layer_norm_vec(h, ln_w, ln_b)

        if mlp.get("activation") == "swiglu" and "W_gate" in mlp:
            bg = list(mlp.get("b_g") or [0.0] * h_dim)
            wg = mlp["W_gate"]
            for fi, fv in x.items():
                grow = wg.get(fi)
                if grow is not None:
                    for j in range(h_dim):
                        bg[j] += fv * grow[j]
            for j in range(h_dim):
                hj = h[j]
                swish_v = hj * _sigmoid_safe(hj)
                h[j] = swish_v * _sigmoid_safe(bg[j])
        else:
            for j in range(h_dim):
                if h[j] < 0.0:
                    h[j] = 0.0

        w2 = mlp["W2"]
        for c in range(len(logits)):
            w2c = w2[c]
            logits[c] += sum(w2c[j] * h[j] for j in range(h_dim))
    if z_seq is not None and w_seq is not None:
        for c in range(len(logits)):
            wsc = w_seq[c]
            logits[c] += sum(wsc[j] * z_seq[j] for j in range(len(z_seq)))
    probs = _softmax(logits, temperature=temperature)
    best_i = max(range(len(probs)), key=lambda i: probs[i])
    return best_i, probs


def _build_vocab_and_features(
    items: list[dict[str, Any]],
    min_df: int,
    *,
    feature_mode: str = "legacy_v11",
) -> tuple[dict[str, int], list[float], list[dict[int, float]]]:
    df: Counter = Counter()
    core_df: Counter = Counter()
    for it in items:
        feats = cross_script_ngrams(it.get("text", "")) if feature_mode == "cross_script_phonetic_v1" else _ngrams(it.get("text", ""))
        is_core = not it.get("id", "").startswith("EXT") or it.get("source") == "tune_asr_paraphrase"
        for k in feats:
            df[k] += 1
            if is_core:
                core_df[k] += 1
    ext_min_df = max(min_df, 75 if len(items) > 120000 else (25 if len(items) > 40000 else (12 if len(items) > 3000 else min_df)))
    kept_feats = sorted(k for k, c in df.items() if core_df.get(k, 0) >= 2 or c >= ext_min_df)
    vocab = {k: i for i, k in enumerate(kept_feats)}
    n_docs = len(items)
    idf = [math.log((1.0 + n_docs) / (1.0 + df[k])) + 1.0 for k in kept_feats]
    xs = [_featurize(it.get("text", ""), vocab, idf, feature_mode=feature_mode) for it in items]
    return vocab, idf, xs


def _compute_sample_weights(
    items: list[dict[str, Any]],
    ys: list[int],
    k_cls: int,
    *,
    ext_budget: float = 0.75,
) -> list[float]:
    base_items = [(it, y) for it, y in zip(items, ys) if not it.get("id", "").startswith("EXT")]
    use_counts_src = [y for _, y in base_items] if len(base_items) >= 50 else ys
    counts = Counter(use_counts_src)
    n_base = max(1, len(use_counts_src))
    cls_w = {
        c: min(3.0, math.sqrt(n_base / max(1, k_cls * counts.get(c, 1))))
        for c in range(k_cls)
    }

    ext_hf_count = sum(1 for it in items if it.get("id", "").startswith("EXT") and it.get("source") != "tune_asr_paraphrase")
    hf_unit_w = min(0.45, (n_base * ext_budget) / max(1, ext_hf_count)) if ext_hf_count > 0 else ext_budget

    sws = []
    for it, y in zip(items, ys):
        src = it.get("source", "")
        uid = it.get("id", "")
        if src in ("curated", "handcrafted"):
            src_boost = 1.8
        elif src == "tune_asr_paraphrase":
            src_boost = 0.75
        elif uid.startswith("EXT"):
            src_boost = hf_unit_w
        else:
            src_boost = 1.15
        sws.append(cls_w[y] * src_boost)
    return sws


def fine_tune_cv(
    tune_items: list[dict[str, Any]] | None = None,
    *,
    folds: int = 5,
    min_df: int = 2,
    seed: int = 20261217,
) -> dict[str, Any]:
    """Run 5-fold cross-validation over split='tune' to select optimal hyperparameters per task."""
    items = tune_items if tune_items is not None else load_items(split="tune")
    for it in items:
        if it.get("split") != "tune":
            raise ValueError(f"Data leakage guard: non-tune item {it.get('id')} passed to fine_tune_cv.")

    rnd = random.Random(seed)
    indices = list(range(len(items)))
    rnd.shuffle(indices)
    fold_buckets = [indices[i::folds] for i in range(folds)]

    grid = [
        {"epochs": 40, "lr": 0.40, "l2": 5e-5},
        {"epochs": 55, "lr": 0.45, "l2": 1e-4},
        {"epochs": 55, "lr": 0.35, "l2": 3e-4},
        {"epochs": 65, "lr": 0.50, "l2": 2e-5},
    ]

    best_per_task: dict[str, dict[str, Any]] = {}
    for field, classes in TASKS.items():
        c2i = {c: idx for idx, c in enumerate(classes)}
        k_cls = len(classes)
        best_cfg = grid[0]
        best_score = -1.0

        for cfg in grid:
            correct = 0
            total = 0
            for f_idx in range(folds):
                val_idx = set(fold_buckets[f_idx])
                tr_items = [items[i] for i in range(len(items)) if i not in val_idx]
                va_items = [items[i] for i in range(len(items)) if i in val_idx]
                vocab, idf, tr_xs = _build_vocab_and_features(tr_items, min_df)
                va_xs = [_featurize(it.get("text", ""), vocab, idf) for it in va_items]
                tr_ys = [c2i[encode_label(it["gold"][field])] for it in tr_items]
                va_ys = [c2i[encode_label(it["gold"][field])] for it in va_items]
                sw = _compute_sample_weights(tr_items, tr_ys, k_cls)
                w, b = _fit_single_head(
                    tr_xs, tr_ys, sw, k_cls,
                    epochs=cfg["epochs"], lr=cfg["lr"], l2=cfg["l2"], seed=seed,
                )
                for x, y in zip(va_xs, va_ys):
                    pred, _ = _predict_head(x, w, b)
                    correct += int(pred == y)
                    total += 1
            acc = correct / max(1, total)
            if acc > best_score:
                best_score = acc
                best_cfg = dict(cfg, cv_accuracy=round(acc, 4))
        best_per_task[field] = best_cfg

    return best_per_task


def train_model(
    tune_items: list[dict[str, Any]] | None = None,
    *,
    epochs: int = 55,
    lr: float = 0.45,
    l2: float = 1e-4,
    min_df: int = 3,
    seed: int = 20261217,
    use_cv_tuning: bool = False,
    include_external: bool = True,
    feature_mode: str = "legacy_v11",
    allowed_splits: tuple[str, ...] = ("tune",),
) -> dict[str, Any]:
    """Train multi-task softmax classifiers strictly on split='tune'/'train' (+ optional external HF tune data)."""
    base_items = list(tune_items) if tune_items is not None else load_items(split="tune")
    if not base_items:
        raise ValueError("Cannot train model on empty dataset.")
    for it in base_items:
        if it.get("split") not in allowed_splits:
            raise ValueError(f"Data leakage guard: disallowed split item {it.get('id')} ({it.get('split')}) passed to trainer.")

    items = list(base_items)
    ext_count = 0
    if include_external and tune_items is None and os.path.exists(DEFAULT_EXT_AUG_PATH):
        with open(DEFAULT_EXT_AUG_PATH, encoding="utf-8") as f:
            ext_items = json.load(f)
        for it in ext_items:
            if it.get("split") != "tune":
                raise ValueError(f"External item {it.get('id')} must have split='tune'.")
        items.extend(ext_items)
        ext_count = len(ext_items)

    per_task_cfg = fine_tune_cv(base_items, min_df=min_df, seed=seed) if use_cv_tuning else BEST_CV_HYPERPARAMS
    vocab, idf, xs = _build_vocab_and_features(items, min_df=min_df, feature_mode=feature_mode)

    heads: dict[str, Any] = {}
    train_acc: dict[str, float] = {}

    for field, classes in TASKS.items():
        c2i = {c: idx for idx, c in enumerate(classes)}
        k_cls = len(classes)
        ys = [c2i[encode_label(it["gold"][field])] for it in items]
        sw = _compute_sample_weights(items, ys, k_cls)
        cfg = per_task_cfg.get(field, {"epochs": epochs, "lr": lr, "l2": l2})

        weights, bias = _fit_single_head(
            xs, ys, sw, k_cls,
            epochs=int(cfg["epochs"]), lr=float(cfg["lr"]), l2=float(cfg["l2"]), seed=seed,
        )

        eval_n = min(len(base_items), len(xs))
        correct = 0
        for idx in range(eval_n):
            pred_c, _ = _predict_head(xs[idx], weights, bias)
            correct += int(pred_c == ys[idx])
        train_acc[field] = round(correct / max(1, eval_n), 4)
        print(f"Trained head {field}: vocab={len(vocab)}, core_tune_acc={train_acc[field]}", flush=True)

        heads[field] = {
            "classes": classes,
            "bias": [round(b, 5) for b in bias],
            "weights": [
                {str(fi): round(w, 5) for fi, w in wc.items() if abs(w) >= 1e-3}
                for wc in weights
            ],
            "hyperparams": cfg,
        }

    return {
        "model_version": "khidki-logreg-v5-large" if ext_count > 1000 else ("khidki-logreg-v3-ext" if ext_count > 0 else ("khidki-logreg-v2-finetuned" if use_cv_tuning else "khidki-logreg-v1")),
        "feature_mode": feature_mode,
        "trained_on_split": ",".join(allowed_splits),
        "num_tune_items": len(base_items),
        "num_external_items": ext_count,
        "vocab_size": len(vocab),
        "vocab": vocab,
        "idf": [round(v, 5) for v in idf],
        "heads": heads,
        "tune_fit_accuracy": train_acc,
        "cv_summary": per_task_cfg,
    }


class TrainedExtractorModel:
    """Inference wrapper around a saved Khidki neural/hybrid JSON artifact (float or q8)."""

    def __init__(
        self,
        artifact: dict[str, Any],
        *,
        loaded_path: str | None = None,
        artifact_sha256: str | None = None,
    ) -> None:
        self.artifact = artifact
        self.loaded_path = loaded_path
        self.artifact_sha256 = artifact_sha256
        self.vocab: dict[str, int] = artifact["vocab"]
        self.idf: list[float] = artifact["idf"]
        self.feature_mode: str = str(artifact.get("feature_mode", "legacy_v11"))

        seq_raw = artifact.get("seq_trunk")
        self.seq_trunk: dict[str, Any] | None = None
        if isinstance(seq_raw, dict):
            d_s = int(seq_raw["d_seq"])
            cw_full = _dequantize_mat_q8(seq_raw["conv_w"])
            self.seq_trunk = {
                "seq_vocab": seq_raw["seq_vocab"],
                "max_len": int(seq_raw.get("max_len", _MAX_SEQ_LEN)),
                "d_seq": d_s,
                "trunk_dim": int(seq_raw["trunk_dim"]),
                "emb": _dequantize_mat_q8(seq_raw["emb"]),
                "pos": [list(r) for r in seq_raw["pos"]],
                "cw0": [r[:d_s] for r in cw_full],
                "cw1": [r[d_s : 2 * d_s] for r in cw_full],
                "cw2": [r[2 * d_s :] for r in cw_full],
                "conv_b": list(seq_raw["conv_b"]),
                "conv_ln_w": list(seq_raw["conv_ln_w"]),
                "conv_ln_b": list(seq_raw["conv_ln_b"]),
                "wq": _dequantize_mat_q8(seq_raw["wq"]),
                "wk": _dequantize_mat_q8(seq_raw["wk"]),
                "wv": _dequantize_mat_q8(seq_raw["wv"]),
                "wo": _dequantize_mat_q8(seq_raw["wo"]),
                "bq": list(seq_raw["bq"]),
                "bk": list(seq_raw["bk"]),
                "bv": list(seq_raw["bv"]),
                "bo": list(seq_raw["bo"]),
                "attn_ln_w": list(seq_raw["attn_ln_w"]),
                "attn_ln_b": list(seq_raw["attn_ln_b"]),
                "w_pool": list(seq_raw["w_pool"]),
                "b_pool": float(seq_raw["b_pool"]),
                "wt1": _dequantize_mat_q8(seq_raw["wt1"]),
                "wtg": _dequantize_mat_q8(seq_raw["wtg"]),
                "bt1": list(seq_raw["bt1"]),
                "btg": list(seq_raw["btg"]),
                "trunk_ln_w": list(seq_raw["trunk_ln_w"]),
                "trunk_ln_b": list(seq_raw["trunk_ln_b"]),
            }

        self.heads: dict[str, dict[str, Any]] = {}
        for field, h in artifact["heads"].items():
            mlp_raw = h.get("mlp")
            mlp_parsed = None
            if isinstance(mlp_raw, dict):
                mlp_parsed = {
                    "hidden_dim": int(mlp_raw["hidden_dim"]),
                    "activation": mlp_raw.get("activation", "relu"),
                    "b1": list(mlp_raw["b1"]),
                    "W1": _dequantize_sparse_q8(mlp_raw["W1"]),
                    "W2": list(mlp_raw["W2"]),
                    "ln_w": list(mlp_raw["ln_w"]) if "ln_w" in mlp_raw else None,
                    "ln_b": list(mlp_raw["ln_b"]) if "ln_b" in mlp_raw else None,
                    "b_g": list(mlp_raw["b_g"]) if "b_g" in mlp_raw else None,
                    "W_gate": _dequantize_sparse_q8(mlp_raw["W_gate"]) if "W_gate" in mlp_raw else None,
                }
                if mlp_parsed["W_gate"] is None:
                    mlp_parsed.pop("W_gate", None)
            self.heads[field] = {
                "classes": h["classes"],
                "bias": h["bias"],
                "weights": [{int(k): v for k, v in wdict.items()} for wdict in h["weights"]],
                "mlp": mlp_parsed,
                "w_seq": [list(r) for r in h["w_seq"]] if "w_seq" in h else None,
                "temperature": float(h.get("temperature", 1.0)),
            }

    @classmethod
    def load(cls, path: str | None = None) -> "TrainedExtractorModel":
        p = path or DEFAULT_MODEL_PATH
        with open(p, "rb") as fb:
            raw_bytes = fb.read()
        import hashlib
        sha = hashlib.sha256(raw_bytes).hexdigest()
        return cls(json.loads(raw_bytes.decode("utf-8")), loaded_path=p, artifact_sha256=sha)

    def predict(self, transcript: str) -> dict[str, dict[str, Any]]:
        """Return {field: {'value': decoded_val, 'prob': float, 'probs': dict}}."""
        txt = transcript or ""
        x = _featurize(txt, self.vocab, self.idf, feature_mode=self.feature_mode)
        z_seq = _encode_seq_trunk(txt, self.seq_trunk) if self.seq_trunk is not None else None
        out: dict[str, dict[str, Any]] = {}
        for field, head in self.heads.items():
            classes = head["classes"]
            best_i, probs = _predict_head(
                x,
                head["weights"],
                head["bias"],
                head.get("mlp"),
                z_seq=z_seq,
                w_seq=head.get("w_seq"),
                temperature=head.get("temperature", 1.0),
            )
            out[field] = {
                "value": decode_label(field, classes[best_i]),
                "prob": round(probs[best_i], 4),
                "probs": {classes[i]: round(probs[i], 4) for i in range(len(classes))},
            }
        return out


def save_model(artifact: dict[str, Any], path: str | None = None) -> str:
    p = path or DEFAULT_MODEL_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cv", action="store_true", help="Skip 5-fold CV hyperparameter search.")
    args = ap.parse_args()
    art = train_model(use_cv_tuning=not args.no_cv)
    out_path = save_model(art)
    print(f"Fine-tuned {art['model_version']} on {art['num_tune_items']} tune items (vocab={art['vocab_size']}) -> {out_path}")
    print("5-fold CV summary:", art["cv_summary"])
    print("Tune fit accuracy:", art["tune_fit_accuracy"])
