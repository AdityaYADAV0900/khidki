# -*- coding: utf-8 -*-
"""Calm Neural Siri/Alexa-quality Hindi TTS (edge-tts hi-IN-SwaraNeural) & Offline faster-whisper ASR."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from collections import OrderedDict
from typing import Any

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_BACKEND_DIR)
WHISPER_MODEL_DIR = os.path.join(_REPO_ROOT, "ai", "models", "whisper")
AUDIO_CACHE_DIR = os.path.join(_BACKEND_DIR, "tmp", "nami_voice_cache")

# Calm, soothing, natural Indian female Siri/Alexa-like neural voice defaults
DEFAULT_NEURAL_VOICE = "hi-IN-SwaraNeural"
DEFAULT_EN_NEURAL_VOICE = "en-IN-NeerjaExpressiveNeural"
DEFAULT_CALM_RATE = "-8%"
DEFAULT_CALM_PITCH = "-2Hz"

_PY312_CANDIDATES = [
    r"C:\Users\adity\AppData\Local\Programs\Python\Python312\python.exe",
    sys.executable,
]

_MEM_TTS_CACHE: OrderedDict[str, bytes] = OrderedDict()
_TTS_LOCK = threading.Lock()
_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL: Any = None
_WORKER_LOCK = threading.Lock()
_WORKER_PROC: subprocess.Popen[str] | None = None

HINDI_DOMAIN_PROMPT = (
    "नमस्ते नामी, आज रात घर में अंगीठी, सिगड़ी, कोयला, लकड़ी, बोरसी, हीटर, ब्लोअर, "
    "कमरे के अंदर, बाहर आँगन, खिड़की खुली है, खिड़की बंद है, बच्चे सो रहे हैं, "
    "सिरदर्द, चक्कर, उल्टी, घबराहट, साँस लेने में तकलीफ़, कोई तकलीफ़ नहीं है।"
)


def _find_media_python() -> str | None:
    for p in _PY312_CANDIDATES:
        if p and os.path.exists(p):
            return p
    return None


def _get_whisper_model() -> Any:
    global _WHISPER_MODEL
    with _WHISPER_LOCK:
        if _WHISPER_MODEL is not None:
            return _WHISPER_MODEL
        from faster_whisper import WhisperModel  # type: ignore

        os.makedirs(WHISPER_MODEL_DIR, exist_ok=True)
        local_only = os.path.isdir(os.path.join(WHISPER_MODEL_DIR, "models--Systran--faster-whisper-small"))
        _WHISPER_MODEL = WhisperModel(
            "small",
            device="cpu",
            compute_type="int8",
            download_root=WHISPER_MODEL_DIR,
            local_files_only=local_only,
        )
        return _WHISPER_MODEL


def _direct_edge_tts(text: str, voice: str, rate: str, pitch: str) -> bytes:
    import edge_tts  # type: ignore

    async def _run() -> bytes:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
        chunks: list[bytes] = []
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    return asyncio.run(_run())


def _direct_whisper(audio_bytes: bytes, mime: str, language: str | None) -> dict[str, Any]:
    ext = ".webm"
    low = (mime or "").lower()
    if "wav" in low:
        ext = ".wav"
    elif "ogg" in low:
        ext = ".ogg"
    elif "mp4" in low or "m4a" in low:
        ext = ".m4a"

    model = _get_whisper_model()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
        tf.write(audio_bytes)
        tmp_path = tf.name
    try:
        lang = None if not language or language == "auto" else language.split("-")[0]
        segs, info = model.transcribe(
            tmp_path,
            language=lang,
            vad_filter=True,
            beam_size=2,
            initial_prompt=HINDI_DOMAIN_PROMPT if lang == "hi" else None,
        )
        texts = [s.text.strip() for s in segs if getattr(s, "text", "").strip()]
        transcript = " ".join(texts).strip()
        return {
            "transcript": transcript,
            "language": getattr(info, "language", lang or "hi"),
            "language_probability": round(float(getattr(info, "language_probability", 0.0) or 0.0), 4),
            "provider": "faster_whisper_small",
        }
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def _call_worker(payload: dict[str, Any]) -> dict[str, Any]:
    """Persistent JSON-lines bridge to Python312 (holds Whisper + Edge-TTS outside minimal Lambda venv)."""
    global _WORKER_PROC
    py_exe = _find_media_python()
    if not py_exe:
        raise RuntimeError("No media Python interpreter found.")
    with _WORKER_LOCK:
        if _WORKER_PROC is None or _WORKER_PROC.poll() is not None:
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            _WORKER_PROC = subprocess.Popen(
                [py_exe, "-m", "backend.src.neural_voice", "--worker"],
                cwd=_REPO_ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                env=env,
            )
        assert _WORKER_PROC.stdin is not None and _WORKER_PROC.stdout is not None
        _WORKER_PROC.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        _WORKER_PROC.stdin.flush()
        line = _WORKER_PROC.stdout.readline()
        if not line:
            _WORKER_PROC = None
            raise RuntimeError("Neural voice worker closed unexpectedly.")
        return json.loads(line)


def _select_voice(text: str, requested_voice: str | None) -> str:
    req = (requested_voice or "auto").strip()
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
    if req.lower() == "auto":
        return DEFAULT_NEURAL_VOICE if has_devanagari else DEFAULT_EN_NEURAL_VOICE
    if req == DEFAULT_NEURAL_VOICE and not has_devanagari:
        return DEFAULT_EN_NEURAL_VOICE
    return req


def synthesize_neural_speech(
    text: str,
    *,
    voice: str = "auto",
    rate: str = DEFAULT_CALM_RATE,
    pitch: str = DEFAULT_CALM_PITCH,
    use_worker_fallback: bool = True,
) -> dict[str, Any]:
    """Return calm neural Hindi/Indian-English MP3 as base64 (cached in memory + disk)."""
    clean = str(text or "").strip()
    if not clean:
        return {"ok": False, "provider": "none", "audio_base64": None, "mime": "audio/mpeg"}

    chosen_voice = _select_voice(clean, voice)
    key = hashlib.sha256(f"{chosen_voice}|{rate}|{pitch}|{clean}".encode("utf-8")).hexdigest()[:24]
    with _TTS_LOCK:
        if key in _MEM_TTS_CACHE:
            _MEM_TTS_CACHE.move_to_end(key)
            return {
                "ok": True,
                "provider": "edge_tts_cached",
                "voice": chosen_voice,
                "mime": "audio/mpeg",
                "audio_base64": base64.b64encode(_MEM_TTS_CACHE[key]).decode("ascii"),
            }

    disk_path = os.path.join(AUDIO_CACHE_DIR, f"{key}.mp3")
    if os.path.exists(disk_path):
        with open(disk_path, "rb") as f:
            raw = f.read()
        if raw:
            with _TTS_LOCK:
                _MEM_TTS_CACHE[key] = raw
                if len(_MEM_TTS_CACHE) > 256:
                    _MEM_TTS_CACHE.popitem(last=False)
            return {
                "ok": True,
                "provider": "edge_tts_disk_cache",
                "voice": chosen_voice,
                "mime": "audio/mpeg",
                "audio_base64": base64.b64encode(raw).decode("ascii"),
            }

    raw_bytes = b""
    provider = "edge_tts"
    try:
        try:
            import edge_tts  # noqa: F401
            raw_bytes = _direct_edge_tts(clean, chosen_voice, rate, pitch)
        except ImportError:
            if not use_worker_fallback:
                raise
            res = _call_worker({"op": "tts", "text": clean, "voice": chosen_voice, "rate": rate, "pitch": pitch})
            if res.get("ok") and res.get("audio_base64"):
                raw_bytes = base64.b64decode(res["audio_base64"])
                provider = res.get("provider", "edge_tts_worker")
    except Exception as exc:
        return {
            "ok": False,
            "provider": "browser_tts_fallback",
            "voice": chosen_voice,
            "mime": "audio/mpeg",
            "audio_base64": None,
            "error": str(exc),
        }

    if raw_bytes:
        os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)
        with open(disk_path, "wb") as f:
            f.write(raw_bytes)
        with _TTS_LOCK:
            _MEM_TTS_CACHE[key] = raw_bytes
            if len(_MEM_TTS_CACHE) > 256:
                _MEM_TTS_CACHE.popitem(last=False)
        return {
            "ok": True,
            "provider": provider,
            "voice": chosen_voice,
            "mime": "audio/mpeg",
            "audio_base64": base64.b64encode(raw_bytes).decode("ascii"),
        }

    return {"ok": False, "provider": "browser_tts_fallback", "voice": chosen_voice, "mime": "audio/mpeg", "audio_base64": None}


def prewarm_common_phrases(phrases: list[str] | None = None) -> dict[str, Any]:
    """Warm disk/memory cache for frequent calm neural voice prompts so playback is instant."""
    targets = phrases or [
        "नमस्ते! मैं नामी हूँ। बताइए आज रात ठंड से बचने के लिए घर में कुछ जला रहे हैं क्या?",
        "Hello, how are you doing?",
    ]
    warmed = 0
    for txt in targets:
        res = synthesize_neural_speech(txt)
        if res.get("ok"):
            warmed += 1
    return {"warmed": warmed, "total": len(targets)}


def transcribe_audio_base64(
    audio_base64: str,
    *,
    mime: str = "audio/webm",
    language: str | None = "hi",
) -> dict[str, Any]:
    """Transcribe browser audio clip using cached faster-whisper small model."""
    b64 = (audio_base64 or "").split(",", 1)[-1].strip()
    if not b64:
        return {"ok": False, "transcript": "", "provider": "none", "error": "Empty audio payload."}
    try:
        raw_bytes = base64.b64decode(b64)
        try:
            import faster_whisper  # noqa: F401
            out = _direct_whisper(raw_bytes, mime, language)
            out["ok"] = True
            return out
        except ImportError:
            res = _call_worker({"op": "asr", "audio_base64": b64, "mime": mime, "language": language})
            return res
    except Exception as exc:
        return {"ok": False, "transcript": "", "provider": "whisper_unavailable", "error": str(exc)}


def _worker_loop() -> None:
    """Persistent stdin/stdout JSON-lines worker running in Python 3.12."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            op = req.get("op")
            if op == "tts":
                mp3 = _direct_edge_tts(
                    req["text"],
                    req.get("voice", DEFAULT_NEURAL_VOICE),
                    req.get("rate", DEFAULT_CALM_RATE),
                    req.get("pitch", DEFAULT_CALM_PITCH),
                )
                out = {
                    "ok": bool(mp3),
                    "provider": "edge_tts",
                    "audio_base64": base64.b64encode(mp3).decode("ascii") if mp3 else None,
                }
            elif op == "asr":
                raw = base64.b64decode(req["audio_base64"])
                out = _direct_whisper(raw, req.get("mime", "audio/webm"), req.get("language", "hi"))
                out["ok"] = True
            else:
                out = {"ok": False, "error": f"Unknown op: {op}"}
        except Exception as exc:
            out = {"ok": False, "error": str(exc)}
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _worker_loop()
