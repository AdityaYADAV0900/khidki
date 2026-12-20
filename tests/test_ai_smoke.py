# -*- coding: utf-8 -*-
"""Root-level integration smoke tests bridging risk_engine, shared contracts, and ai pipeline."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI = os.path.join(ROOT, "ai")
for p in (ROOT, AI):
    if p not in sys.path:
        sys.path.insert(0, p)

from khidki_ai.pipeline import KhidkiPipeline, PIPELINE_PRESETS
from risk_engine import assert_safe_output, block_advice, evaluate


def test_risk_engine_and_pipeline_integration():
    pipe = KhidkiPipeline(PIPELINE_PRESETS["E_hybrid_rag_star"])
    res = pipe.run_checkin("SMOKE-1", "कमरे में अंगीठी जल रही है, खिड़की खुली है, बच्चे सो रहे हैं।")
    assessment = evaluate(res["parsed"])
    assert_safe_output(assessment)
    assert assessment["status"] == "URGENT_FOLLOWUP"

    blocked = block_advice("खिड़की खोल दें तो कोयला जलाना ठीक है?")
    assert blocked["advice_status"] == "NO_APPROVED_RULE"
    assert blocked["advice_text"] is None
