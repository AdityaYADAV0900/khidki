# -*- coding: utf-8 -*-
"""Optional live AWS voice integration test (skipped unless RUN_AWS_TESTS=1)."""
import os
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_AWS_TESTS") != "1",
    reason="Set RUN_AWS_TESTS=1 with valid AWS credentials to run live Polly/Transcribe checks.",
)


def test_live_polly_synthesize_q1():
    from khidki_ai.voice import synthesize_prompt
    key = synthesize_prompt("Q1", force=False)
    assert key == "audio/prompts/Q1.mp3"
