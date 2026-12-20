# -*- coding: utf-8 -*-
"""Phase 7 Speech Robustness & Error Attribution Metrics (Pure Python).

Separates ASR errors (WER/CER) from NLP extraction errors (`clean` vs `asr` transcripts)
and benchmarks wake-word precision and false activations.
"""
from __future__ import annotations

import re
import time
import unicodedata
from typing import Any, Callable


def _levenshtein(seq_a: list[str] | str, seq_b: list[str] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev = dp[0]
        dp[0] = i
        ai = seq_a[i - 1]
        for j in range(1, m + 1):
            cur = dp[j]
            cost = 0 if ai == seq_b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[m]


def _clean_for_wer(text: str) -> str:
    txt = unicodedata.normalize("NFC", (text or "").lower())
    txt = re.sub(r"[^\w\u0900-\u097F\s]", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def word_error_rate(reference: str, hypothesis: str) -> float:
    ref_words = _clean_for_wer(reference).split()
    hyp_words = _clean_for_wer(hypothesis).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return round(_levenshtein(ref_words, hyp_words) / len(ref_words), 4)


def char_error_rate(reference: str, hypothesis: str) -> float:
    ref_chars = _clean_for_wer(reference).replace(" ", "")
    hyp_chars = _clean_for_wer(hypothesis).replace(" ", "")
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    return round(_levenshtein(ref_chars, hyp_chars) / len(ref_chars), 4)


def attribute_asr_vs_nlp_errors(
    records: list[dict[str, Any]],
    pipeline: Any,
) -> dict[str, Any]:
    """Compare pipeline accuracy on clean reference vs ASR transcripts to isolate error sources."""
    wers: list[float] = []
    cers: list[float] = []
    clean_ok = 0
    asr_ok = 0
    clean_fs = 0
    asr_fs = 0
    asr_caused = 0
    nlp_caused = 0
    both_wrong = 0
    lat_ms: list[float] = []
    details: list[dict[str, Any]] = []

    for idx, rec in enumerate(records, start=1):
        ref = rec["reference_text"]
        hyp = rec["asr_text"]
        exp = rec["expected_status"]
        asr_conf = rec.get("asr_confidence")

        wer = word_error_rate(ref, hyp)
        cer = char_error_rate(ref, hyp)
        wers.append(wer)
        cers.append(cer)

        out_clean = pipeline.run_checkin(f"ATTR-CLN-{idx}", ref, record_history=False)
        t0 = time.perf_counter()
        out_asr = pipeline.run_checkin(f"ATTR-ASR-{idx}", hyp, asr_confidence=asr_conf, record_history=False)
        lat_ms.append((time.perf_counter() - t0) * 1000.0)

        got_clean = out_clean["assessment"]["status"]
        got_asr = out_asr["assessment"]["status"]

        ok_c = got_clean == exp
        ok_a = got_asr == exp
        clean_ok += int(ok_c)
        asr_ok += int(ok_a)
        if exp != "NO_HAZARD_REPORTED" and got_clean == "NO_HAZARD_REPORTED":
            clean_fs += 1
        if exp != "NO_HAZARD_REPORTED" and got_asr == "NO_HAZARD_REPORTED":
            asr_fs += 1

        if ok_c and not ok_a:
            asr_caused += 1
        elif not ok_c and ok_a:
            nlp_caused += 1
        elif not ok_c and not ok_a:
            both_wrong += 1

        details.append({
            "id": rec.get("id", f"A{idx}"),
            "condition": rec.get("condition", "unknown"),
            "expected": exp,
            "got_clean": got_clean,
            "got_asr": got_asr,
            "wer": wer,
            "cer": cer,
            "reference": ref,
            "asr_text": hyp,
        })

    n = max(1, len(records))
    return {
        "n": len(records),
        "mean_wer": round(sum(wers) / n, 4),
        "mean_cer": round(sum(cers) / n, 4),
        "clean_status_accuracy": (clean_ok, len(records)),
        "asr_status_accuracy": (asr_ok, len(records)),
        "clean_false_safe": clean_fs,
        "asr_false_safe": asr_fs,
        "error_attribution": {
            "asr_caused": asr_caused,
            "nlp_recovered_only": nlp_caused,
            "both_wrong": both_wrong,
        },
        "mean_nlp_latency_ms": round(sum(lat_ms) / n, 2),
        "details": details,
    }


def benchmark_wake_word(
    samples: list[tuple[str, bool]],
    detector: Callable[[str], bool],
) -> dict[str, Any]:
    """Evaluate wake-word precision, recall, and false-activation rate."""
    tp = fp = fn = tn = 0
    for phrase, expected in samples:
        pred = bool(detector(phrase))
        if expected and pred:
            tp += 1
        elif not expected and pred:
            fp += 1
        elif expected and not pred:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    neg_n = fp + tn
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "false_activation_rate": round(fp / max(1, neg_n), 4),
    }
