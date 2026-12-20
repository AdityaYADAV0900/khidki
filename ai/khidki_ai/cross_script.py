# -*- coding: utf-8 -*-
"""Cross-script Devanagari/Hinglish/ASR canonical feature & token normalization.

Pure-Python module (zero external dependencies) shared by Stage 3+ experimental
training (`cross_script_phonetic_v1`) and pure-Python inference (`TrainedExtractorModel`).
Does NOT mutate legacy `khidki-dl-v11-contextual` feature computation.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

_DEVA_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
}
_DEVA_VOWELS = {
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e",
}
_DEVA_MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e",
}

# Keep aspirates and vowel lengths intact so Hinglish words stay distinct (bahar != bhar);
# only bridge high-frequency Devanagari vowel equivalents cleanly.
_PHONETIC_FOLDS: tuple[tuple[str, str], ...] = (
    ("ee", "i"),
    ("oo", "u"),
    ("w", "v"),
    ("q", "k"),
)

# Bridge high-value ASR space splits before token extraction (reversible feature view only)
_ASR_JOIN_FEATURES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bबं\s+द\b"), "बंद"),
    (re.compile(r"\b(?:अं|अन्)\s+दर\b"), "अंदर"),
    (re.compile(r"\bखि[ड़ड]़?\s*की\b"), "खिड़की"),
    (re.compile(r"\bकोई\s+ला\b"), "कोयला"),
    (re.compile(r"\bkoi\s+la\b"), "koyla"),
    (re.compile(r"\bकोय\s+ला\b"), "कोयला"),
    (re.compile(r"\bबो\s*र\s*सी\b"), "बोरसी"),
    (re.compile(r"\bचक्\s*कर\b"), "चक्कर"),
    (re.compile(r"\bउ\s*ल्टी\b"), "उल्टी"),
    (re.compile(r"\bchar\s+kol\b"), "charcoal"),
)


def romanize_and_fold_token(tok: str) -> str:
    """Map Devanagari or noisy Latin Hinglish token to a compact phonetic Latin stem."""
    t = unicodedata.normalize("NFC", tok or "").lower().strip()
    if not t:
        return ""
    if re.search(r"[\u0900-\u097F]", t):
        buf: list[str] = []
        i = 0
        n = len(t)
        while i < n:
            if i + 1 < n and t[i : i + 2] in _DEVA_CONSONANTS:
                c = _DEVA_CONSONANTS[t[i : i + 2]]
                i += 2
            elif t[i] in _DEVA_CONSONANTS:
                c = _DEVA_CONSONANTS[t[i]]
                i += 1
            elif t[i] in _DEVA_VOWELS:
                buf.append(_DEVA_VOWELS[t[i]])
                i += 1
                continue
            elif t[i] in ("ं", "ँ"):
                buf.append("n")
                i += 1
                continue
            elif t[i] in ("़", "ः", "।"):
                i += 1
                continue
            else:
                buf.append(t[i])
                i += 1
                continue
            if i < n and t[i] == "्":
                buf.append(c)
                i += 1
            elif i < n and t[i] in _DEVA_MATRAS:
                buf.append(c + _DEVA_MATRAS[t[i]])
                i += 1
            else:
                is_end = i >= n or (i == n - 1 and t[i] in ("ं", "ँ"))
                buf.append(c if (is_end and buf) else c + "a")
        t = "".join(buf)

    for src, dst in _PHONETIC_FOLDS:
        t = t.replace(src, dst)
    # Collapse 3+ repeated chars only (preserve valid double letters like chh/bb), plus ASR suffix fold on >3 chars
    t = re.sub(r"([a-z0-9])\1{2,}", r"\1\1", t)
    return t


def cross_script_ngrams(text: str) -> Counter:
    """Dual-view sparse features: exact surface n-grams + cross-script phonetic word/char stems."""
    norm = unicodedata.normalize("NFC", text or "").lower()
    norm = re.sub(r"\s+", " ", norm).strip()
    if not norm:
        return Counter()
    for pat, repl in _ASR_JOIN_FEATURES:
        norm = pat.sub(repl, norm)

    feats: Counter = Counter()
    words = re.findall(r"[\w\u0900-\u097F]+", norm)
    folded_words: list[str] = []
    for w in words:
        feats[f"w:{w}"] += 1.2
        fw = romanize_and_fold_token(w)
        if fw:
            folded_words.append(fw)
            feats[f"xs:{fw}"] += 1.5
    for a, b in zip(words, words[1:]):
        feats[f"w2:{a}_{b}"] += 1.6
    for a, b in zip(folded_words, folded_words[1:]):
        feats[f"xs2:{a}_{b}"] += 2.0
    for a, b, c in zip(folded_words, folded_words[1:], folded_words[2:]):
        feats[f"xs3:{a}_{b}_{c}"] += 1.5

    # Cross-script char 3..4-grams over folded Latin string
    folded_sent = " ".join(folded_words)
    padded_f = f"^{folded_sent}$"
    for n in (3, 4):
        if len(padded_f) >= n:
            for i in range(len(padded_f) - n + 1):
                feats[f"xc{n}:{padded_f[i : i + n]}"] += 0.65
    # Retain surface char 3..4-grams
    padded = f"^{norm}$"
    for n in (3, 4):
        if len(padded) >= n:
            for i in range(len(padded) - n + 1):
                feats[f"c{n}:{padded[i : i + n]}"] += 0.45
    return feats


def cross_script_seq_tokens(text: str, max_len: int = 36) -> list[str]:
    """Ordered phonetic cross-script sequence tokens for neural Conv+Attention trunk."""
    norm = unicodedata.normalize("NFC", text or "").lower()
    norm = re.sub(r"\s+", " ", norm).strip()
    if not norm:
        return []
    for pat, repl in _ASR_JOIN_FEATURES:
        norm = pat.sub(repl, norm)
    raw_toks = re.findall(r"[\w\u0900-\u097F]+", norm)[:max_len]
    return [romanize_and_fold_token(t) or t for t in raw_toks]
