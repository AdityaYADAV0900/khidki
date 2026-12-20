# -*- coding: utf-8 -*-
"""Tests for Phase 7 Speech Robustness Metrics, ASR vs NLP Error Attribution, and Wake-Word Precision."""
from khidki_ai.dataset import load_benchmark_suite
from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from khidki_ai.voice_metrics import (
    attribute_asr_vs_nlp_errors,
    benchmark_wake_word,
    char_error_rate,
    word_error_rate,
)


def test_wer_and_cer_math():
    assert word_error_rate("kamre mein koyla jal raha hai", "kamre mein koyla jal raha hai") == 0.0
    assert word_error_rate("a b c d", "a x c d") == 0.25
    assert char_error_rate("abcde", "abxde") == 0.2


def test_asr_vs_nlp_attribution_and_no_asr_false_safe():
    pipe = KhidkiPipeline(PIPELINE_PRESETS["E_hybrid_rag_star"])
    records = [
        {
            "id": "SYN-ASR-1",
            "condition": "noisy",
            "reference_text": "कमरे में अंगीठी जल रही है, बच्चे सो रहे हैं।",
            "asr_text": "कमरे में अँगीठी जल... [noisy]",
            "expected_status": "URGENT_FOLLOWUP",
            "asr_confidence": 0.55,
        },
        {
            "id": "SYN-ASR-2",
            "condition": "clean",
            "reference_text": "आज कोई अंगीठी नहीं जलाई, किसी को कोई तकलीफ़ नहीं है।",
            "asr_text": "आज कोई अंगीठी नहीं जलाई किसी को कोई तकलीफ़ नहीं",
            "expected_status": "NO_HAZARD_REPORTED",
            "asr_confidence": 0.90,
        },
    ]
    res = attribute_asr_vs_nlp_errors(records, pipe)
    assert res["asr_false_safe"] == 0
    assert res["clean_false_safe"] == 0
    assert res["clean_status_accuracy"] == (2, 2)

    # All ASR-noisy benchmark items must also yield 0 false_safe
    asr_suite = load_benchmark_suite("eval_asr_noisy")
    for it in asr_suite:
        out = pipe.run_checkin(it["id"], it["text"], asr_confidence=it.get("asr_confidence"))
        if it["expected_status"] != "NO_HAZARD_REPORTED":
            assert out["assessment"]["status"] != "NO_HAZARD_REPORTED"


def test_wake_word_precision_and_false_activation():
    samples = [
        ("Nami", True),
        ("नामी सुनो", True),
        ("Mami ghar gayi", False),
        ("Naani so rahi hain", False),
        ("Paani laao", False),
    ]
    detector = lambda s: ("nami" in s.lower() or "नामी" in s)
    metrics = benchmark_wake_word(samples, detector)
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["false_activation_rate"] == 0.0
