# -*- coding: utf-8 -*-
"""Multi-task PyTorch trainer for khidki-dl-v8-seq:
Ordered Token + Pos Emb + 1D Temporal Conv + 2-Head Self-Attention + Shared SwiGLU Trunk
+ Per-Head Sparse Residual + SwiGLU + SupCon Counterfactual Loss + Temperature Calibration + Q8 Export.
"""
from __future__ import annotations

import math
import random
import time
from collections import Counter
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .cross_script import cross_script_seq_tokens
from .trainer import (
    _MAX_SEQ_LEN,
    TASKS,
    _build_vocab_and_features,
    _compute_sample_weights,
    _quantize_mat_q8,
    _softmax,
    _tokenize_ordered,
    encode_label,
)


def build_seq_vocab(
    items: list[dict[str, Any]],
    *,
    min_core_df: int = 1,
    min_ext_df: int = 8,
    max_vocab: int = 12000,
    feature_mode: str = "legacy_v11",
) -> dict[str, int]:
    df: Counter = Counter()
    core_df: Counter = Counter()
    for it in items:
        is_core = not it.get("id", "").startswith("EXT") or it.get("source") == "tune_asr_paraphrase"
        toks = set(
            cross_script_seq_tokens(it.get("text", ""))
            if feature_mode == "cross_script_phonetic_v1"
            else _tokenize_ordered(it.get("text", ""))
        )
        for t in toks:
            df[t] += 1
            if is_core:
                core_df[t] += 1
    eligible = [
        (t, core_df.get(t, 0) * 10 + df[t])
        for t in df
        if core_df.get(t, 0) >= min_core_df or df[t] >= min_ext_df
    ]
    eligible.sort(key=lambda kv: (-kv[1], kv[0]))
    vocab = {"<PAD>": 0, "<UNK>": 1}
    for t, _ in eligible[: max_vocab - 2]:
        vocab[t] = len(vocab)
    return vocab


def encode_tokens_batch(
    items: list[dict[str, Any]],
    seq_vocab: dict[str, int],
    max_len: int = _MAX_SEQ_LEN,
    *,
    feature_mode: str = "legacy_v11",
) -> tuple[torch.Tensor, torch.Tensor]:
    n = len(items)
    ids = torch.zeros((n, max_len), dtype=torch.long)
    mask = torch.zeros((n, max_len), dtype=torch.float32)
    for i, it in enumerate(items):
        toks = (
            cross_script_seq_tokens(it.get("text", ""), max_len=max_len)
            if feature_mode == "cross_script_phonetic_v1"
            else _tokenize_ordered(it.get("text", ""), max_len=max_len)
        ) or ["<UNK>"]
        for t_idx, tok in enumerate(toks[:max_len]):
            ids[i, t_idx] = seq_vocab.get(tok, 1)
            mask[i, t_idx] = 1.0
    return ids, mask


class MultiTaskSeqAttnModel(nn.Module):
    """Shared ordered sequence trunk + per-head sparse TF-IDF linear skip + SwiGLU MLP."""

    def __init__(
        self,
        *,
        tfidf_vocab_size: int,
        seq_vocab_size: int,
        d_seq: int = 32,
        trunk_dim: int = 48,
        head_hidden_dim: int = 32,
        max_len: int = _MAX_SEQ_LEN,
    ) -> None:
        super().__init__()
        self.d_seq = d_seq
        self.trunk_dim = trunk_dim
        self.head_hidden_dim = head_hidden_dim
        self.max_len = max_len

        # Ordered sequence trunk
        self.tok_emb = nn.Embedding(seq_vocab_size, d_seq, padding_idx=0)
        nn.init.normal_(self.tok_emb.weight, mean=0.0, std=0.04)
        with torch.no_grad():
            self.tok_emb.weight[0].zero_()
        self.pos_emb = nn.Parameter(torch.randn(max_len, d_seq) * 0.02)

        self.conv = nn.Conv1d(d_seq, d_seq, kernel_size=3, padding=1)
        self.conv_ln = nn.LayerNorm(d_seq)

        self.wq = nn.Linear(d_seq, d_seq)
        self.wk = nn.Linear(d_seq, d_seq)
        self.wv = nn.Linear(d_seq, d_seq)
        self.wo = nn.Linear(d_seq, d_seq)
        self.attn_ln = nn.LayerNorm(d_seq)

        self.pool_scorer = nn.Linear(d_seq, 1)
        self.wt1 = nn.Linear(2 * d_seq, trunk_dim)
        self.trunk_ln = nn.LayerNorm(trunk_dim)
        self.wtg = nn.Linear(2 * d_seq, trunk_dim)

        # Per-task sparse TF-IDF skip + SwiGLU + seq head
        self.heads = nn.ModuleDict()
        for field, classes in TASKS.items():
            k_cls = len(classes)
            h_mod = nn.ModuleDict({
                "emb_lin": nn.EmbeddingBag(tfidf_vocab_size, k_cls, mode="sum", sparse=True),
                "emb_h": nn.EmbeddingBag(tfidf_vocab_size, head_hidden_dim, mode="sum", sparse=True),
                "emb_g": nn.EmbeddingBag(tfidf_vocab_size, head_hidden_dim, mode="sum", sparse=True),
            })
            nn.init.zeros_(h_mod["emb_lin"].weight)
            nn.init.normal_(h_mod["emb_h"].weight, mean=0.0, std=0.03)
            nn.init.normal_(h_mod["emb_g"].weight, mean=0.0, std=0.03)
            h_mod.register_parameter("b2", nn.Parameter(torch.zeros(k_cls)))
            h_mod.register_parameter("b1", nn.Parameter(torch.zeros(head_hidden_dim)))
            h_mod.register_parameter("b_g", nn.Parameter(torch.zeros(head_hidden_dim)))
            h_mod["ln"] = nn.LayerNorm(head_hidden_dim)
            h_mod["w2"] = nn.Linear(head_hidden_dim, k_cls, bias=False)
            nn.init.normal_(h_mod["w2"].weight, mean=0.0, std=0.04)
            h_mod["w_seq"] = nn.Linear(trunk_dim, k_cls, bias=False)
            nn.init.normal_(h_mod["w_seq"].weight, mean=0.0, std=0.04)
            self.heads[field] = h_mod

    def encode_seq(self, tok_ids: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        bsz, seq_l = tok_ids.shape
        x = self.tok_emb(tok_ids) + self.pos_emb[:seq_l].unsqueeze(0)
        # 1D temporal conv
        conv_out = F.silu(self.conv(x.transpose(1, 2)).transpose(1, 2))
        x_c = self.conv_ln(x + conv_out)
        # 2-head scaled dot-product self-attention
        d_h = self.d_seq // 2
        q = self.wq(x_c).view(bsz, seq_l, 2, d_h).transpose(1, 2)
        k = self.wk(x_c).view(bsz, seq_l, 2, d_h).transpose(1, 2)
        v = self.wv(x_c).view(bsz, seq_l, 2, d_h).transpose(1, 2)
        scores = (q @ k.transpose(-2, -1)) / math.sqrt(d_h)
        pad_mask = (1.0 - mask).unsqueeze(1).unsqueeze(2) * -1e4
        att_w = F.softmax(scores + pad_mask, dim=-1)
        att_v = (att_w @ v).transpose(1, 2).contiguous().view(bsz, seq_l, self.d_seq)
        h_seq = self.attn_ln(x_c + self.wo(att_v))
        # Dual pooling
        denom = mask.sum(dim=1, keepdim=True).clamp(min=1.0)
        mean_p = (h_seq * mask.unsqueeze(-1)).sum(dim=1) / denom
        p_scores = self.pool_scorer(h_seq).squeeze(-1) + (1.0 - mask) * -1e4
        p_w = F.softmax(p_scores, dim=-1).unsqueeze(-1)
        att_p = (h_seq * p_w).sum(dim=1)
        concat = torch.cat([mean_p, att_p], dim=-1)
        hv = self.trunk_ln(self.wt1(concat))
        hg = torch.sigmoid(self.wtg(concat))
        z_seq = F.silu(hv) * hg
        return F.dropout(z_seq, p=0.12, training=self.training)

    def forward(
        self,
        b_idx: torch.Tensor,
        b_off: torch.Tensor,
        b_val: torch.Tensor,
        tok_ids: torch.Tensor,
        mask: torch.Tensor,
    ) -> tuple[dict[str, torch.Tensor], torch.Tensor]:
        z_seq = self.encode_seq(tok_ids, mask)
        logits: dict[str, torch.Tensor] = {}
        for field, h_mod in self.heads.items():
            out = h_mod["emb_lin"](b_idx, b_off, per_sample_weights=b_val) + h_mod.b2
            hv = h_mod["ln"](h_mod["emb_h"](b_idx, b_off, per_sample_weights=b_val) + h_mod.b1)
            hg = torch.sigmoid(h_mod["emb_g"](b_idx, b_off, per_sample_weights=b_val) + h_mod.b_g)
            h = F.dropout(F.silu(hv) * hg, p=0.15, training=self.training)
            out = out + h_mod["w2"](h) + h_mod["w_seq"](z_seq)
            logits[field] = out
        return logits, z_seq


def train_multitask_seq_model(
    items: list[dict[str, Any]],
    *,
    num_core_tune: int,
    epochs: int = 20,
    lr: float = 0.012,
    l2: float = 1e-4,
    seed: int = 20261218,
    focal_gamma: float = 1.5,
    label_smoothing: float = 0.04,
    d_seq: int = 24,
    trunk_dim: int = 40,
    head_hidden_dim: int = 32,
    supcon_weight: float = 0.12,
    ext_budget: float = 0.70,
    verbose: bool = True,
    model_version: str = "khidki-dl-v9-max",
    feature_mode: str = "legacy_v11",
    allowed_splits: tuple[str, ...] = ("tune",),
    min_df: int = 2,
    asymmetric_safety_weight: float = 1.0,
) -> dict[str, Any]:
    """Train joint Multi-Task SeqAttn+SwiGLU model strictly on allowed train/tune data and calibrate T."""
    for it in items:
        if it.get("split") not in allowed_splits:
            raise ValueError(f"Data leakage guard: disallowed split item {it.get('id')} ({it.get('split')}) passed to trainer.")

    torch.manual_seed(seed)
    rng = random.Random(seed)

    vocab, idf, xs = _build_vocab_and_features(items, min_df=min_df, feature_mode=feature_mode)
    seq_vocab = build_seq_vocab(items, feature_mode=feature_mode)

    # Shuffle once so mini-batches are contiguous slices
    n = len(items)
    perm = list(range(n))
    rng.shuffle(perm)

    shuf_items = [items[i] for i in perm]
    shuf_xs = [xs[i] for i in perm]
    tok_ids_all, tok_mask_all = encode_tokens_batch(shuf_items, seq_vocab, feature_mode=feature_mode)

    offsets_list = [0]
    idx_flat: list[int] = []
    val_flat: list[float] = []
    for x in shuf_xs:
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

    ys_t: dict[str, torch.Tensor] = {}
    sw_t: dict[str, torch.Tensor] = {}
    for field, classes in TASKS.items():
        c2i = {c: idx for idx, c in enumerate(classes)}
        ys = [c2i[encode_label(it["gold"][field])] for it in shuf_items]
        sw = _compute_sample_weights(shuf_items, ys, len(classes), ext_budget=ext_budget)
        ys_t[field] = torch.tensor(ys, dtype=torch.long)
        sw_t[field] = torch.tensor(sw, dtype=torch.float32)

    # Optional safety-asymmetric weighting: upweight high-risk positives + null-symptom cases
    # so isolated heads do not over-predict NO_HAZARD_REPORTED (`symptoms=False` / `indoor=False`).
    if asymmetric_safety_weight > 1.0:
        sym_w = sw_t["symptoms_reported"]
        sym_y = ys_t["symptoms_reported"]
        ind_w = sw_t["indoor_use"]
        ind_y = ys_t["indoor_use"]
        src_w = sw_t["combustion_source"]
        src_y = ys_t["combustion_source"]
        for idx_row in range(n):
            if sym_y[idx_row].item() in (0, 2):  # "true" (0) or "null" (2)
                sym_w[idx_row] *= asymmetric_safety_weight
            if ind_y[idx_row].item() == 0:  # "true"
                ind_w[idx_row] *= asymmetric_safety_weight
            if src_y[idx_row].item() in (0, 1, 2, 3):  # combustion
                src_w[idx_row] *= min(asymmetric_safety_weight, 1.8)
    model = MultiTaskSeqAttnModel(
        tfidf_vocab_size=len(vocab),
        seq_vocab_size=len(seq_vocab),
        d_seq=d_seq,
        trunk_dim=trunk_dim,
        head_hidden_dim=head_hidden_dim,
    )

    sparse_params: list[torch.nn.Parameter] = []
    dense_params: list[torch.nn.Parameter] = []
    for name, p in model.named_parameters():
        if "emb_lin." in name or "emb_h." in name or "emb_g." in name:
            sparse_params.append(p)
        else:
            dense_params.append(p)

    opt_sparse = torch.optim.SparseAdam(sparse_params, lr=lr)
    opt_dense = torch.optim.AdamW(dense_params, lr=lr * 0.35, weight_decay=l2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt_dense, T_max=epochs, eta_min=lr * 0.05)

    batch_size = 2048 if n >= 80000 else (1024 if n >= 20000 else (512 if n >= 4000 else 128))
    blocks = [(s, min(n, s + batch_size)) for s in range(0, n, batch_size)]
    if verbose:
        print(f"Built vocab={len(vocab)}, seq_vocab={len(seq_vocab)}, batches={len(blocks)}, epochs={epochs}", flush=True)

    model.train()
    for ep in range(epochs):
        ep_t0 = time.perf_counter()
        ep_loss_sum = 0.0
        rng.shuffle(blocks)
        for s, e in blocks:
            p0, p1 = off_arr[s], off_arr[e]
            logits_map, z_seq = model(
                all_idx[p0:p1],
                off_t[s:e] - p0,
                all_val[p0:p1],
                tok_ids_all[s:e],
                tok_mask_all[s:e],
            )
            loss = torch.tensor(0.0)
            for field in TASKS:
                lg = logits_map[field]
                yb = ys_t[field][s:e]
                ce = F.cross_entropy(lg, yb, reduction="none", label_smoothing=label_smoothing)
                with torch.no_grad():
                    pt = F.softmax(lg, dim=1).gather(1, yb.unsqueeze(1)).squeeze(1).clamp(1e-4, 1.0)
                    fw = (1.0 - pt) ** focal_gamma
                loss = loss + (ce * fw * sw_t[field][s:e]).mean()

            # Supervised Contrastive hard-negative separation on indoor_use & combustion_source
            z_norm = F.normalize(z_seq, dim=-1)
            if len(z_norm) >= 16:
                m_sub = min(128, len(z_norm))
                zn = z_norm[:m_sub]
                sim_mat = zn @ zn.t()
                # Pairwise danger compatibility: same (indoor_use, combustion_source)
                y_in = ys_t["indoor_use"][s : s + m_sub]
                y_src = ys_t["combustion_source"][s : s + m_sub]
                same = ((y_in.unsqueeze(1) == y_in.unsqueeze(0)) & (y_src.unsqueeze(1) == y_src.unsqueeze(0))).float()
                diff = 1.0 - same
                eye = torch.eye(m_sub)
                same = same * (1.0 - eye)
                # Push hard negatives closer than margin 0.25 apart; pull hard positives toward >= 0.70
                neg_pen = (F.relu(sim_mat - 0.20) * diff).mean()
                pos_pen = (F.relu(0.75 - sim_mat) * same).mean()
                loss = loss + supcon_weight * (neg_pen + 0.5 * pos_pen)

            opt_sparse.zero_grad()
            opt_dense.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(dense_params, 2.0)
            opt_sparse.step()
            opt_dense.step()
            ep_loss_sum += float(loss.item())
        scheduler.step()
        if verbose:
            print(f"  Epoch {ep + 1}/{epochs}: avg_loss={ep_loss_sum / max(1, len(blocks)):.4f} in {time.perf_counter() - ep_t0:.1f}s", flush=True)

    # Calibrate temperature per head on core tune + paraphrase validation subset (zero test leakage)
    model.eval()
    core_mask = [i for i, it in enumerate(shuf_items) if not it.get("id", "").startswith("EXT") or it.get("source") == "tune_asr_paraphrase"]
    cal_idx = core_mask[: min(800, len(core_mask))]
    temps: dict[str, float] = {f: 1.0 for f in TASKS}
    if cal_idx:
        with torch.no_grad():
            cal_logits: dict[str, list[list[float]]] = {f: [] for f in TASKS}
            cal_ys: dict[str, list[int]] = {f: [] for f in TASKS}
            # Batch calibration passes to stay fast on CPU
            idx_t = torch.tensor(cal_idx, dtype=torch.long)
            for s in range(0, len(cal_idx), 128):
                sub_idx = cal_idx[s : s + 128]
                b_idxs = []
                b_offs = [0]
                b_vals = []
                for ci in sub_idx:
                    x = shuf_xs[ci]
                    if x:
                        for fi, fv in x.items():
                            b_idxs.append(fi)
                            b_vals.append(fv)
                    else:
                        b_idxs.append(0)
                        b_vals.append(0.0)
                    b_offs.append(len(b_idxs))
                lg_m, _ = model(
                    torch.tensor(b_idxs, dtype=torch.long),
                    torch.tensor(b_offs[:-1], dtype=torch.long),
                    torch.tensor(b_vals, dtype=torch.float32),
                    tok_ids_all[sub_idx],
                    tok_mask_all[sub_idx],
                )
                for f in TASKS:
                    cal_logits[f].extend(lg_m[f].tolist())
                    cal_ys[f].extend(int(ys_t[f][ci].item()) for ci in sub_idx)
            for f in TASKS:
                best_t = 1.0
                best_nll = 1e9
                for cand_t in (0.75, 0.85, 0.95, 1.0, 1.1, 1.25, 1.4):
                    nll = 0.0
                    for lg_row, y_true in zip(cal_logits[f], cal_ys[f]):
                        probs = _softmax(lg_row, temperature=cand_t)
                        nll -= math.log(max(1e-6, probs[y_true]))
                    if nll < best_nll:
                        best_nll = nll
                        best_t = cand_t
                temps[f] = best_t

    # Export quantized pure-Python artifact
    with torch.no_grad():
        seq_trunk_obj = {
            "feature_mode": feature_mode,
            "seq_vocab": seq_vocab,
            "max_len": _MAX_SEQ_LEN,
            "d_seq": d_seq,
            "trunk_dim": trunk_dim,
            "emb": _quantize_mat_q8(model.tok_emb.weight.cpu().tolist()),
            "pos": [[round(float(v), 5) for v in row] for row in model.pos_emb.cpu().tolist()],
            "conv_w": _quantize_mat_q8(model.conv.weight.permute(0, 2, 1).reshape(d_seq, 3 * d_seq).cpu().tolist()),
            "conv_b": [round(float(v), 5) for v in model.conv.bias.cpu().tolist()],
            "conv_ln_w": [round(float(v), 5) for v in model.conv_ln.weight.cpu().tolist()],
            "conv_ln_b": [round(float(v), 5) for v in model.conv_ln.bias.cpu().tolist()],
            "wq": _quantize_mat_q8(model.wq.weight.cpu().tolist()),
            "wk": _quantize_mat_q8(model.wk.weight.cpu().tolist()),
            "wv": _quantize_mat_q8(model.wv.weight.cpu().tolist()),
            "wo": _quantize_mat_q8(model.wo.weight.cpu().tolist()),
            "bq": [round(float(v), 5) for v in model.wq.bias.cpu().tolist()],
            "bk": [round(float(v), 5) for v in model.wk.bias.cpu().tolist()],
            "bv": [round(float(v), 5) for v in model.wv.bias.cpu().tolist()],
            "bo": [round(float(v), 5) for v in model.wo.bias.cpu().tolist()],
            "attn_ln_w": [round(float(v), 5) for v in model.attn_ln.weight.cpu().tolist()],
            "attn_ln_b": [round(float(v), 5) for v in model.attn_ln.bias.cpu().tolist()],
            "w_pool": [round(float(v), 5) for v in model.pool_scorer.weight.squeeze(0).cpu().tolist()],
            "b_pool": round(float(model.pool_scorer.bias.item()), 5),
            "wt1": _quantize_mat_q8(model.wt1.weight.cpu().tolist()),
            "wtg": _quantize_mat_q8(model.wtg.weight.cpu().tolist()),
            "bt1": [round(float(v), 5) for v in model.wt1.bias.cpu().tolist()],
            "btg": [round(float(v), 5) for v in model.wtg.bias.cpu().tolist()],
            "trunk_ln_w": [round(float(v), 5) for v in model.trunk_ln.weight.cpu().tolist()],
            "trunk_ln_b": [round(float(v), 5) for v in model.trunk_ln.bias.cpu().tolist()],
        }

        heads_out: dict[str, Any] = {}
        for field, classes in TASKS.items():
            h_mod = model.heads[field]
            w_lin = h_mod["emb_lin"].weight.cpu().numpy()
            w_sparse = []
            for c in range(len(classes)):
                col = w_lin[:, c]
                nz = np.flatnonzero(np.abs(col) >= 0.008)
                w_sparse.append({str(int(fi)): round(float(col[fi]), 4) for fi in nz})

            w1 = h_mod["emb_h"].weight.cpu().numpy()
            nz1 = np.flatnonzero(np.abs(w1).max(axis=1) >= 0.12)
            w1_q8 = {}
            for fi in nz1:
                row = w1[fi].tolist()
                w1_q8[str(int(fi))] = _quantize_mat_q8([row])[0]

            wg = h_mod["emb_g"].weight.cpu().numpy()
            nzg = np.flatnonzero(np.abs(wg).max(axis=1) >= 0.12)
            wg_q8 = {}
            for fi in nzg:
                row = wg[fi].tolist()
                wg_q8[str(int(fi))] = _quantize_mat_q8([row])[0]

            heads_out[field] = {
                "classes": classes,
                "bias": [round(float(v), 5) for v in h_mod.b2.cpu().tolist()],
                "weights": w_sparse,
                "temperature": temps[field],
                "w_seq": [[round(float(v), 5) for v in r] for r in h_mod["w_seq"].weight.cpu().tolist()],
                "mlp": {
                    "hidden_dim": head_hidden_dim,
                    "activation": "swiglu",
                    "b1": [round(float(v), 5) for v in h_mod.b1.cpu().tolist()],
                    "ln_w": [round(float(v), 5) for v in h_mod["ln"].weight.cpu().tolist()],
                    "ln_b": [round(float(v), 5) for v in h_mod["ln"].bias.cpu().tolist()],
                    "W1": w1_q8,
                    "W2": [[round(float(v), 5) for v in r] for r in h_mod["w2"].weight.cpu().tolist()],
                    "b_g": [round(float(v), 5) for v in h_mod.b_g.cpu().tolist()],
                    "W_gate": wg_q8,
                },
                "hyperparams": {
                    "arch": f"DL_MultiTask_SeqAttn_SwiGLU_{d_seq}_{head_hidden_dim}_Q8",
                    "epochs": epochs,
                    "lr": lr,
                    "focal_gamma": focal_gamma,
                    "label_smoothing": label_smoothing,
                    "supcon_weight": supcon_weight,
                    "ext_budget": ext_budget,
                },
            }

    return {
        "model_version": model_version,
        "feature_mode": feature_mode,
        "architecture": f"DL_MultiTask_SeqAttn_SwiGLU_{d_seq}_{head_hidden_dim}_Q8",
        "trained_on_split": ",".join(allowed_splits),
        "num_tune_items": num_core_tune,
        "num_external_items": len(items) - num_core_tune,
        "vocab_size": len(vocab),
        "seq_vocab_size": len(seq_vocab),
        "vocab": vocab,
        "idf": [round(v, 5) for v in idf],
        "seq_trunk": seq_trunk_obj,
        "heads": heads_out,
        "temperatures": temps,
    }
