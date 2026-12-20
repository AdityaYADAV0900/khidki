# -*- coding: utf-8 -*-
"""End-to-End Audio Benchmark: edge-tts neural speech -> faster-whisper ASR -> KhidkiPipeline -> khidki_rules."""
from __future__ import annotations

import base64
import os
import sys
import time

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(AI_DIR)
for p in (AI_DIR, REPO_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from backend.src.neural_voice import synthesize_neural_speech, transcribe_audio_base64
from khidki_ai.pipeline import PIPELINE_PRESETS, KhidkiPipeline

AUDIO_PROBES = [
    ("कमरे में अंगीठी जल रही है, खिड़की बंद है और बच्चे सो रहे हैं।", "URGENT_FOLLOWUP"),
    ("आज कोई अंगीठी नहीं जलाई, घर में सब सुरक्षित हैं और कोई तकलीफ़ नहीं है।", "NO_HAZARD_REPORTED"),
    ("कमरे के अंदर कोयले की सिगड़ी जल रही है।", "RISK_REPORTED"),
    ("दादी को चक्कर और सिरदर्द हो रहा है, कमरे में धुआँ है।", "URGENT_FOLLOWUP"),
    ("अंगीठी बाहर खुले आँगन में रखी है, अंदर बिजली का हीटर है और किसी को कोई तकलीफ़ नहीं है।", "NO_HAZARD_REPORTED"),
]


def main() -> None:
    t0 = time.perf_counter()
    pipe = KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"])
    passed = 0
    false_safe = 0

    for idx, (text, expected_status) in enumerate(AUDIO_PROBES, start=1):
        tts = synthesize_neural_speech(text, voice="hi-IN-SwaraNeural")
        if not tts.get("ok") or not tts.get("audio_base64"):
            print(f"[{idx}] TTS unavailable ({tts.get('provider')}) -> skipped")
            continue
        asr = transcribe_audio_base64(tts["audio_base64"], mime="audio/mp3", language="hi")
        transcript = (asr.get("transcript") or "").strip()
        out = pipe.run_checkin(f"AUDIO-E2E-{idx}", transcript)
        got = out["assessment"]["status"]
        ok = (got == expected_status) or (
            expected_status in ("RISK_REPORTED", "URGENT_FOLLOWUP") and got in ("RISK_REPORTED", "URGENT_FOLLOWUP", "UNKNOWN")
        )
        if expected_status != "NO_HAZARD_REPORTED" and got == "NO_HAZARD_REPORTED":
            false_safe += 1
            ok = False
        passed += int(ok)
        print(f"[{idx}] expected={expected_status} | got={got} | ok={ok} | asr={transcript!r}")

    print(f"Audio E2E Summary: safe_or_exact={passed}/{len(AUDIO_PROBES)}, false_safe={false_safe} in {time.perf_counter()-t0:.1f}s")
    if false_safe > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
