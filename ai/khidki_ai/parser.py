# -*- coding: utf-8 -*-
"""Main parser interface: parse(transcript, household_id, ...) -> schema-valid ParsedResponse (never raises)."""
from __future__ import annotations

import argparse
import json
import os
import re
import unicodedata
from typing import Any

from . import config
from .bedrock_backend import extract_raw_bedrock
from .dataset import load_items
from .lexicon_backend import extract_raw
from .postprocess import FORBIDDEN_KEYS, apply as apply_postprocess
from .schema import make_parsed, validate_parsed
from tools.metrics import field_accuracy, fmt


def _normalise_input(transcript: str | None, turns: list[dict[str, Any]] | None) -> str:
    if transcript is not None and str(transcript).strip():
        txt = str(transcript)
    elif turns:
        lines = []
        any_answer = False
        for idx, t in enumerate(turns, start=1):
            pid = t.get("prompt_id") or f"Q{idx}"
            ans = (t.get("text") or "").strip()
            if ans:
                any_answer = True
            lines.append(f"{pid}: {pid}\nA{idx}: {ans}")
        txt = "\n".join(lines) if any_answer else ""
    else:
        txt = transcript or ""
    txt = unicodedata.normalize("NFC", txt)
    return re.sub(r"[ \t]+", " ", txt).strip()


def failed_response(household_id: str, transcript: str = "", flags: list[str] | None = None) -> dict[str, Any]:
    return make_parsed(
        household_id=household_id or "UNKNOWN",
        combustion_source="unknown",
        indoor_use=None,
        ventilation_reported="unknown",
        occupants_at_risk=None,
        symptoms_reported=None,
        confidence=0.0,
        uncertain_fields=["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
        extraction_status="failed",
        flags=list(flags or []),
        transcript=transcript,
    )


def parse(
    transcript: str | None,
    household_id: str,
    turns: list[dict[str, Any]] | None = None,
    asr_confidence: float | None = None,
    backend: str | None = None,
    *,
    rag_hits: list[dict[str, Any]] | None = None,
    bedrock_client: Any = None,
    use_postprocess: bool = True,
) -> dict[str, Any]:
    """Extract facts into a schema-valid ParsedResponse dict. NEVER raises."""
    hid = str(household_id or "UNKNOWN")
    try:
        text = _normalise_input(transcript, turns)
        if not text:
            res = failed_response(hid, transcript="", flags=["no_response"])
            return apply_postprocess(res, asr_confidence=asr_confidence) if use_postprocess else res

        be = (backend or config.PARSER_BACKEND or "mock").lower()
        if be == "bedrock":
            raw = extract_raw_bedrock(text, household_id=hid, rag_hits=rag_hits, client=bedrock_client)
        elif be == "mock":
            raw = extract_raw(text)
        else:
            raise ValueError(f"Unsupported backend: {be!r}")

        for fk in FORBIDDEN_KEYS:
            raw.pop(fk, None)

        obj = make_parsed(
            household_id=hid,
            combustion_source=raw.get("combustion_source", "unknown"),
            indoor_use=raw.get("indoor_use", None),
            ventilation_reported=raw.get("ventilation_reported", "unknown"),
            occupants_at_risk=raw.get("occupants_at_risk", None),
            symptoms_reported=raw.get("symptoms_reported", None),
            confidence=raw.get("confidence", 0.0),
            uncertain_fields=raw.get("uncertain_fields", []),
            extraction_status=raw.get("extraction_status", "partial"),
            flags=raw.get("flags", []),
            transcript=text,
        )
        validate_parsed(obj)
        return apply_postprocess(obj, asr_confidence=asr_confidence) if use_postprocess else obj
    except Exception:
        return failed_response(hid, transcript=str(transcript or ""))


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Khidki parser over dataset split.")
    ap.add_argument("--split", choices=["tune", "test", "all"], default="tune")
    ap.add_argument("--backend", choices=["mock", "bedrock"], default="mock")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    items = load_items(split=None if args.split == "all" else args.split)
    preds = [parse(it["text"], it["id"], backend=args.backend) for it in items]
    fa = field_accuracy([it["gold"] for it in items], preds)
    print(f"Split={args.split} ({len(items)} items), backend={args.backend}")
    for k, (c, n) in fa.items():
        print(f"  {k:22s}: {fmt(c, n)}")
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(preds, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
