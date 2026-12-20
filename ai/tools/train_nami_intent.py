# -*- coding: utf-8 -*-
"""Train khidki-nami-intent-dl (Bilingual Hindi + Hinglish + English SwiGLU Intent & Task Router)."""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from collections import Counter

import torch
import torch.nn as nn
import torch.nn.functional as F

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.intent_model import DEFAULT_INTENT_MODEL_PATH, NAMI_INTENTS, NamiIntentModel, intent_ngrams

INTENT_EXAMPLES: dict[str, list[str]] = {
    "identity": [
        "kya naam hai", "tumhara naam kya hai", "aapka naam kya hai", "tera naam kya hai", "apna naam batao",
        "naam kya hai", "naam batao", "kaun ho tum", "tum kaun ho", "who are you", "what is your name",
        "what's your name", "tell me your name", "introduce yourself", "tumhara parichay kya hai",
        "क्या नाम है", "तुम्हारा नाम क्या है", "आपका नाम क्या है", "तुम कौन हो", "अपना नाम बताओ",
        "naam kya hai aapka", "nami kaun hai", "what can you do", "kya kar sakti ho",
    ],
    "greeting_casual": [
        "kaise ho", "kaisi ho", "how are you", "how r u", "what's up", "whats up", "kya haal hai",
        "haal chal", "kya chal raha hai", "sab badhiya", "aap kaise hain", "tum kaisi ho",
        "कैसे हो", "कैसी हो", "क्या हाल है", "सब ठीक है", "hello", "hi", "namaste", "नमस्ते",
        "good evening", "good morning", "good night", "hey", "sab kaisa hai",
    ],
    "schedule_ask": [
        "schedule a check in", "set a check in time", "change check in time", "check in time badlo",
        "check in ka samay badal do", "mera check in time set karo", "time set karna hai",
        "rat ka check in kab hai", "mera schedule kya hai", "kab check in hoga", "timer badal do",
        "चेक-इन का समय बदलो", "मेरा चेक-इन टाइम सेट करो", "रोज़ कितने बजे कॉल करोगी",
        "update my check in schedule", "set daily check in",
    ],
    "task_nav_dash": [
        "open dashboard", "go to dashboard", "show dashboard", "home tab", "dashboard kholo",
        "dashboard pe le chalo", "home screen dikhao", "summary dikhao", "mukhya page kholo",
        "डैशबोर्ड खोलो", "होम पेज दिखाओ", "डैशबोर्ड पर जाओ", "show me the dashboard",
    ],
    "task_nav_voice": [
        "open voice", "go to voice", "call log", "show calls", "phone tab", "voice tab kholo",
        "call history dikhao", "phone wale tab par chalo", "baatcheet dikhao", "कॉल लॉग दिखाओ",
        "वॉइस टैब खोलो", "फोन टैब दिखाओ", "show my calls",
    ],
    "task_nav_settings": [
        "open settings", "go to settings", "open profile", "my profile", "edit profile",
        "settings kholo", "profile dikhao", "mera profile kholo", "settings me le chalo",
        "सेटिंग्स खोलो", "प्रोफ़ाइल दिखाओ", "अकाउंट सेटिंग्स खोलो", "open account settings",
    ],
    "task_nav_rules": [
        "open rules", "show rules", "audit log", "show audit", "rules dikhao", "safety rules batao",
        "niyam dikhao", "audit log kholo", "नियम दिखाओ", "ऑडिट लॉग खोलो", "what are the rules",
    ],
    "task_status": [
        "ward status", "dashboard summary", "households at risk", "how many escalations",
        "open escalations", "my status", "any risk", "ward ka haal kya hai", "kitne log khatre me hain",
        "kitne alert khule hain", "aaj ki report batao", "kya kisi ko khatra hai", "status batao",
        "वार्ड का स्टेटस बताओ", "कितने अलर्ट हैं", "आज की स्थिति क्या है", "khatre mein kaun hai",
    ],
    "task_trigger_checkin": [
        "run check in now", "run checkin now", "trigger check in", "start auto check in", "test check in",
        "abhi check in shuru karo", "check in abhi chalao", "turant check in lo", "auto check in chalao",
        "अभी चेक-इन शुरू करो", "तुरंत चेक-इन करो", "start my check in now",
    ],
    "task_dial": [
        "call my phone", "ring my phone", "dial my number", "mere phone par call karo",
        "mujhe call lagao", "mera number dial karo", "phone milao", "mere mobile pe ring karo",
        "मेरे फोन पर कॉल करो", "मुझे कॉल लगाओ", "dial my mobile",
    ],
    "task_mute": [
        "stop speaking", "shut up", "be quiet", "chup", "chup ho", "chup ho jao",
        "awaz band karo", "bolna band karo", "shant raho", "चुप रहो", "बोलना बंद करो",
        "mute yourself", "silence", "stop talking",
    ],
    "general_chat": [
        "okay", "fine", "great", "accha", "theek hai", "thik hai", "haan", "ok", "cool",
        "batao", "aur sunao", "kuch naya batao", "good", "nice", "yes sure", "ya sure",
        "अच्छा", "ठीक है", "बढ़िया", "सही है", "tell me a joke", "ek kahani sunao",
    ],
}


def train_intent_model() -> dict:
    t0 = time.perf_counter()
    samples: list[tuple[str, int]] = []
    c2i = {c: i for i, c in enumerate(NAMI_INTENTS)}
    for intent, phrases in INTENT_EXAMPLES.items():
        idx = c2i[intent]
        for p in phrases:
            samples.append((p, idx))
            samples.append((p + "?", idx))
            samples.append(("please " + p, idx))
            samples.append(("nami " + p, idx))

    df: Counter = Counter()
    for txt, _ in samples:
        for k in intent_ngrams(txt):
            df[k] += 1
    kept = sorted(k for k, c in df.items() if c >= 2)
    vocab = {k: i for i, k in enumerate(kept)}
    n_docs = len(samples)
    idf = [math.log((1.0 + n_docs) / (1.0 + df[k])) + 1.0 for k in kept]

    def featurize(t: str) -> dict[int, float]:
        tf = intent_ngrams(t)
        v = {}
        sq = 0.0
        for feat, cnt in tf.items():
            vi = vocab.get(feat)
            if vi is not None:
                val = (1.0 + math.log(cnt)) * idf[vi]
                v[vi] = val
                sq += val * val
        if sq > 0.0:
            inv = 1.0 / math.sqrt(sq)
            for vi in v:
                v[vi] *= inv
        return v

    xs = [featurize(txt) for txt, _ in samples]
    ys = torch.tensor([y for _, y in samples], dtype=torch.long)

    torch.manual_seed(20261218)
    d = max(1, len(vocab))
    k_cls = len(NAMI_INTENTS)
    h_dim = 32

    emb_lin = nn.EmbeddingBag(d, k_cls, mode="sum", sparse=True)
    nn.init.zeros_(emb_lin.weight)
    b2 = nn.Parameter(torch.zeros(k_cls))
    emb_h = nn.EmbeddingBag(d, h_dim, mode="sum", sparse=True)
    emb_g = nn.EmbeddingBag(d, h_dim, mode="sum", sparse=True)
    nn.init.normal_(emb_h.weight, 0.0, 0.04)
    nn.init.normal_(emb_g.weight, 0.0, 0.04)
    b1 = nn.Parameter(torch.zeros(h_dim))
    b_g = nn.Parameter(torch.zeros(h_dim))
    ln = nn.LayerNorm(h_dim)
    w2 = nn.Linear(h_dim, k_cls, bias=False)

    idx_flat, val_flat, off_list = [], [], [0]
    for x in xs:
        if x:
            for fi, fv in x.items():
                idx_flat.append(fi)
                val_flat.append(fv)
        else:
            idx_flat.append(0)
            val_flat.append(0.0)
        off_list.append(len(idx_flat))
    all_idx = torch.tensor(idx_flat, dtype=torch.long)
    all_val = torch.tensor(val_flat, dtype=torch.float32)
    off_t = torch.tensor(off_list[:-1], dtype=torch.long)

    opt_s = torch.optim.SparseAdam([emb_lin.weight, emb_h.weight, emb_g.weight], lr=0.05)
    opt_d = torch.optim.AdamW([b2, b1, b_g, ln.weight, ln.bias, w2.weight], lr=0.03, weight_decay=1e-4)

    for _ in range(90):
        lg = emb_lin(all_idx, off_t, per_sample_weights=all_val) + b2
        hv = ln(emb_h(all_idx, off_t, per_sample_weights=all_val) + b1)
        hg = torch.sigmoid(emb_g(all_idx, off_t, per_sample_weights=all_val) + b_g)
        h = F.silu(hv) * hg
        lg = lg + w2(h)
        loss = F.cross_entropy(lg, ys, label_smoothing=0.03)
        opt_s.zero_grad()
        opt_d.zero_grad()
        loss.backward()
        opt_s.step()
        opt_d.step()

    with torch.no_grad():
        wl = emb_lin.weight.cpu().tolist()
        w1_l = emb_h.weight.cpu().tolist()
        wg_l = emb_g.weight.cpu().tolist()
        art = {
            "model_version": "khidki-nami-intent-dl-v1",
            "architecture": "DL_Intent_SwiGLU_32",
            "classes": NAMI_INTENTS,
            "vocab": vocab,
            "idf": [round(v, 5) for v in idf],
            "bias": [round(v, 5) for v in b2.cpu().tolist()],
            "w_lin": [
                {str(fi): round(wl[fi][c], 4) for fi in range(d) if abs(wl[fi][c]) >= 0.005}
                for c in range(k_cls)
            ],
            "mlp": {
                "hidden_dim": h_dim,
                "b1": [round(v, 5) for v in b1.cpu().tolist()],
                "b_g": [round(v, 5) for v in b_g.cpu().tolist()],
                "ln_w": [round(v, 5) for v in ln.weight.cpu().tolist()],
                "ln_b": [round(v, 5) for v in ln.bias.cpu().tolist()],
                "w1": {str(fi): [round(v, 4) for v in w1_l[fi]] for fi in range(d) if max(abs(x) for x in w1_l[fi]) >= 0.04},
                "w_g": {str(fi): [round(v, 4) for v in wg_l[fi]] for fi in range(d) if max(abs(x) for x in wg_l[fi]) >= 0.04},
                "w2": [[round(v, 5) for v in r] for r in w2.weight.cpu().tolist()],
            },
        }
    os.makedirs(os.path.dirname(DEFAULT_INTENT_MODEL_PATH), exist_ok=True)
    with open(DEFAULT_INTENT_MODEL_PATH, "w", encoding="utf-8") as f:
        json.dump(art, f, ensure_ascii=False)

    m = NamiIntentModel(art)
    ok = sum(int(m.predict(txt)[0] == NAMI_INTENTS[y]) for txt, y in samples)
    kb = round(os.path.getsize(DEFAULT_INTENT_MODEL_PATH) / 1024.0, 1)
    print(f"Trained khidki-nami-intent-dl-v1: acc={ok}/{len(samples)} ({100*ok/len(samples):.1f}%), size={kb} KB in {time.perf_counter()-t0:.1f}s -> {DEFAULT_INTENT_MODEL_PATH}", flush=True)
    return art


if __name__ == "__main__":
    train_intent_model()
