# -*- coding: utf-8 -*-
"""Transcript-grounded evidence span extraction for explainable risk review."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from .lexicon_backend import _INDOOR_GENITIVE_RE, load_lexicon


def _find_verbatim_span(transcript: str, candidates: list[str]) -> tuple[str, int, int] | None:
    """Locate an exact substring in `transcript` matching any normalized candidate cue."""
    if not transcript:
        return None
    low = transcript.lower()
    for cand in candidates:
        c = (cand or "").strip().lower()
        if len(c) < 2:
            continue
        idx = low.find(c)
        if idx >= 0:
            span = transcript[idx : idx + len(c)]
            if span in transcript:
                return span, idx, idx + len(c)
    # Fallback regex search tolerant of chandrabindu/space jitter while returning exact raw slice
    for cand in candidates:
        words = [w for w in re.split(r"\s+", unicodedata.normalize("NFC", (cand or "").strip())) if len(w) >= 2]
        if not words:
            continue
        pat = r"\s+".join(re.escape(w).replace("ं", "[ंँ]") for w in words)
        m = re.search(pat, transcript, flags=re.IGNORECASE)
        if m:
            span = transcript[m.start() : m.end()]
            if span and span in transcript:
                return span, m.start(), m.end()
    return None


def extract_evidence_spans(
    transcript: str,
    parsed: dict[str, Any],
    lex: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return verbatim evidence spans in `transcript` supporting non-null extracted fields."""
    if not transcript or parsed.get("extraction_status") == "failed":
        return []
    lx = lex or load_lexicon()
    st = lx.get("source_terms", {})
    conf = round(float(parsed.get("confidence", 0.0)), 4)

    field_candidates: list[tuple[str, Any, list[str]]] = []
    src = parsed.get("combustion_source", "unknown")
    if src != "unknown":
        src_key = "none_cues" if src == "none" else src
        extra_src: list[str] = []
        if src == "charcoal":
            extra_src = ["कोई ला", "कोय ला", "koy la"]
        elif src == "coal_brazier":
            extra_src = ["बोर सी", "बो र सी", "कोई ला", "कोय ला"]
        field_candidates.append(("combustion_source", src, list(st.get(src_key, [])) + extra_src))

    ind = parsed.get("indoor_use")
    if ind is True:
        gen_hits = [m.group(0) for m in _INDOOR_GENITIVE_RE.finditer(transcript)]
        field_candidates.append((
            "indoor_use",
            True,
            list(lx.get("indoor_cues", [])) + gen_hits + ["room mein", "kamre mein", "kamre me", "को ठ री में", "को ठ री"],
        ))
    elif ind is False:
        field_candidates.append(("indoor_use", False, list(lx.get("outdoor_cues", [])) + list(st.get("electric_heater", [])) + list(st.get("none_cues", []))))

    vent = parsed.get("ventilation_reported", "unknown")
    if vent == "open":
        field_candidates.append(("ventilation_reported", "open", list(lx.get("vent_open", [])) + ["window open", "khidki khuli"]))
    elif vent == "closed":
        field_candidates.append(("ventilation_reported", "closed", list(lx.get("vent_closed", [])) + ["बं द", "खिड़ की", "खिड की", "khidki band", "darwaza band"]))

    occ = parsed.get("occupants_at_risk")
    if occ is True:
        field_candidates.append(("occupants_at_risk", True, list(lx.get("occupants_true", [])) + ["kids", "bachche", "dadi", "dada", "बच् चन", "ब च्चे", "बच् चे"]))
    elif occ is False:
        field_candidates.append(("occupants_at_risk", False, list(lx.get("occupants_false", [])) + ["ब च्चे यहाँ न हीं", "बच्चे यहाँ नहीं"]))

    sym = parsed.get("symptoms_reported")
    if sym is True:
        field_candidates.append(("symptoms_reported", True, list(lx.get("symptom_true", [])) + ["साँ स ले वे में तक ली फ़", "साँ स ले वे", "तक ली फ़", "ulti", "matli", "ghabrahat", "saans"]))
    elif sym is False:
        field_candidates.append(("symptoms_reported", False, list(lx.get("symptom_explicit_negation", [])) + ["koi dikkat nahi", "koi takleef nahi"]))

    spans: list[dict[str, Any]] = []
    for field, val, cands in field_candidates:
        hit = _find_verbatim_span(transcript, cands)
        if hit is not None:
            ev_txt, start, end = hit
            spans.append({
                "field": field,
                "value": val,
                "evidence": ev_txt,
                "start": start,
                "end": end,
                "confidence": conf,
            })
    return spans
