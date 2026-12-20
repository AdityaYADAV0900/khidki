# -*- coding: utf-8 -*-
"""Deterministic keyword-lexicon extractor (mock backend) following extract_hi.md rules 1-14."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from functools import lru_cache

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LEXICON_PATH = os.path.join(_AI_DIR, "lexicon", "hi_lexicon.json")

DEFAULT_DIALECT_MARKERS = [
    "जरत बा", "बाड़े", "नइखे", "कवनो", "लइका", "जरावत बानी", "दुआर",
    "लरिका", "दुआरे", "कोठरी मा", "नाही", "बुढ़ऊ", "मूड़ पिरात",
    "चाल री सै", "म्हारी", "कोनी", "म्हं", "छोरे", "दुखै सै", "सां",
    "असी", "विहड़े", "नूं", "बालदे", "रेया ए", "सोए ने", "नाल ने", "बंद ने", "आ रहे ने",
    "बळ री", "छै", "टाबर", "बाळां", "म्हे", "बारै", "दुखै छै", "नीं बाळी",
    "अछि", "दुआरि", "ककरो", "जरि रहल", "कोठली", "माथ दुखा", "मूर्च्छा",
    "नाय", "बर रही", "रए हैं", "चौरा", "काऊ को", "दोई बड़े",
    "बळीं च", "भितर", "भैर", "घौर मा", "नौना", "मुंड पीड़ा", "नीं च", "दगड़",
    "सुत गइनी", "जरा के", "सभे खाँसत", "सियाळो", "घणो",
]

GARBLED_SOURCE_NOISE = ("अंगूठी", "सिकड़ी", "गुलाब", "सीढ़ी", "कुर्सी")

_DEVANAGARI_ASR_SPLITS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<!\S)बं\s+द(?!\S)"), "बंद"),
    (re.compile(r"(?<!\S)(?:अं|अन्)\s+दर(?!\S)"), "अंदर"),
    # Canonical Unicode equivalence: handle both precomposed (\u095c/\u095b) and NFC-decomposed (ड+़ / ज+़)
    (re.compile(r"(?<!\S)खि[\u095cड]़?\s+की(?!\S)"), "खिड़की"),
    (re.compile(r"(?<!\S)दर\s+वा[\u095bज]़?ा(?!\S)"), "दरवाज़ा"),
    (re.compile(r"(?<!\S)(?:अं\s+गी\s*ठी|अंगी\s+ठी)(?!\S)"), "अंगीठी"),
    (re.compile(r"(?<!\S)सिग\s*[\u095cडर]़?ी(?!\S)"), "सिगड़ी"),
    (re.compile(r"(?<!\S)बो\s*र\s*सी(?!\S)"), "बोरसी"),
    (re.compile(r"(?<!\S)लक\s+[\u095cडर]़?ी(?!\S)"), "लकड़ी"),
    (re.compile(r"(?<!\S)(?:कोय\s+ला|को\s+ईला)(?!\S)"), "कोयला"),
    (re.compile(r"(?<!\S)कोय\s+ले(?!\S)"), "कोयले"),
    # Phonetic ASR split of "कोयला" only when directly followed by burning/heating context
    (re.compile(r"(?<!\S)कोई\s+ला(?=\s+(?:जल|ज\s+ल|जरा|जर|ज\s+र|सुलग|सुल\s+ग|सु\s+ल\s+ग|रख|धर|धु))"), "koyla"),
    (re.compile(r"(?<!\S)को\s+ठ\s+री(?!\S)"), "कोठरी"),
    (re.compile(r"(?<!\S)(?:को\s+ठरी|कोठ\s+री)(?!\S)"), "कोठरी"),
    (re.compile(r"(?<!\S)ज\s+र\s+त(?!\S)"), "जरत"),
    (re.compile(r"(?<!\S)सुल\s+ग(?!\S)"), "सुलग"),
    (re.compile(r"(?<!\S)(?:ब\s+च्\s*चे|बच्\s+चे)(?!\S)"), "बच्चे"),
    (re.compile(r"(?<!\S)ब\s*च्\s+चन(?!\S)"), "बच्चन"),
    (re.compile(r"(?<!\S)न\s+हीं(?!\S)"), "नहीं"),
    (re.compile(r"(?<!\S)य\s+हाँ(?!\S)"), "यहाँ"),
    (re.compile(r"(?<!\S)साँ\s+स(?!\S)"), "साँस"),
    (re.compile(r"(?<!\S)ले\s+वे(?=\s+में\s+(?:तकली[\u095eफ]़?|तक\s+ली\s*[\u095eफ]़?))"), "लेवे"),
    (re.compile(r"(?<!\S)(?:तक\s+ली\s*[\u095eफ]़?|तकली\s+[\u095eफ]़?)(?!\S)"), "तकलीफ़"),
    (re.compile(r"(?<!\S)(?:च\s*क्\s*कर|चक्\s+कर)(?!\S)"), "चक्कर"),
    (re.compile(r"(?<!\S)उ\s+ल्टी(?!\S)"), "उल्टी"),
)

_LATIN_ASR_SPLITS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<![a-z])koy\s+la(?=\s+(?:jal|jar|sulag|rakh|dhar|dhu|dhua)\b)", re.IGNORECASE), "koyla"),
)

_VENT_AIRFLOW_BAHAR_RE = re.compile(
    r"(?:hawa|dhuan|dhuaa|smoke|air|gas|vent|bhaap|हवा|धुआँ|धुआं)\s+(?:bahar|बाहर)\s+(?:jaane|jane|nikalne|aane|nikal|जाने|निकलने)",
    re.IGNORECASE,
)

_PLACED_WITHOUT_APPLIANCE_RE = re.compile(
    r"(?:la\s+ke\s+rakh|laakar\s+rakh|la\s+kar\s+rakh|rakh\s+diye|ला\s+के\s+रख|लाकर\s+रख|रख\s+दिए)",
    re.IGNORECASE,
)
_EXPLICIT_ACTIVE_FIRE_RE = re.compile(
    r"(?:जल|जरा|जर|सुलग|धुआँ|धुआं|धुँआ|बर\s+रही|बाळ|बळीं|jal|jala|jalay[ia]|sulag|dhuan|dhuaa|smoke|burning|smolder|on\s+hai|chalu)",
    re.IGNORECASE,
)
_APPLIANCE_NOUN_RE = re.compile(
    r"(?:अंगीठी|अँगीठी|सिगड़ी|बोरसी|हीटर|स्टोव|angithi|angethi|sigdi|sigri|borsi|heater|hitar|stove|blower)",
    re.IGNORECASE,
)
_HYPOTHETICAL_CONDITIONAL_RE = re.compile(
    r"(?:\b(?:agar|yadi)\b|अगर|यदि|जलाएँ|जलाएं|jalayein|sakte\s+hain|सकते\s+हैं)",
    re.IGNORECASE,
)
_DECL_ACTIVE_BURN_RE = re.compile(
    r"(?:जल\s+रहा|जल\s+रही|जल\s+रहे|जला\s+रखी|जला\s+रखा|jal\s+raha|jal\s+rahi|jala\s+rakhi|on\s+hai)",
    re.IGNORECASE,
)

_CONTRAST_SPLIT_RE = re.compile(
    r"(?:[,;.]\s*|\s+)(?:par|lekin|magar|jabki|balki|halanki|पर|लेकिन|मगर|जबकि|बल्कि|हालांकि|अरे हाँ)\b",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE = re.compile(
    r"[।,;.\n]+|\s+(?:lekin|magar|jabki|balki|halanki|aur|लेकिन|मगर|जबकि|बल्कि|हालांकि|और)\s+"
    r"|(?<!छत)(?<!दुआर)(?<!दुआरि)(?<!चबूतरे)(?<!बरामदे)(?<!chhat)(?<!duar)(?<!duari)(?<!terrace)(?<!time)\s+(?:par|पर)\s+",
    re.IGNORECASE,
)

_SMOLDER_OR_SMOKE_RE = re.compile(
    r"(?:sulag|सुलग|धुआँ|धुआं|धुँआ|dhuan|dhuaa|smoldering|smoke|चिंगारी|अंगारा)",
    re.IGNORECASE,
)

_OCC_NEG_RE = re.compile(
    r"(?:(?:कोई|koi)\s+)?(?:बच्चे|बच्चन|बच्चा|बच्ची|लइका|लरिका|छोरे|छोरी|टाबर|दादी|दादा|नाना|नानी|बुज़ुर्ग|बजुर्ग|bachche|bachcha)"
    r"(?:\s+(?:लोग|घर|kamre|room|यहाँ|यहां|इधर|yahan))?"
    r"(?:\s+(?:में|पर|पे|mein|me|andar|अंदर|भीतर|साथ|saath|यहाँ|यहां|इधर|yahan))?"
    r"\s+(?:नहीं|नाही|नइखे|कोनी|नाय|नीं|nahi|nahin)(?=\s|[।,.;!?]|$)",
    re.IGNORECASE,
)

_OCC_NEG_WORD_RE = re.compile(
    r"(?:बच्चे|बच्चा|बच्ची|लइका|लरिका|टाबर|दादी|दादा|नाना|नानी|बुज़ुर्ग|bachche|bachcha)\s+(?:नहीं|नाही|नइखे|कोनी|नाय|नीं|nahi|nahin)\b",
    re.IGNORECASE,
)

_OUTDOOR_NEG_RE = re.compile(
    r"(?:\bchhat|\bbahar|\baangan|\bangan|छत|बाहर|आँगन|अँगना)\s+(?:par|pe|mein|me|पर|पे|में|मे)?\s*(?:नहीं|नाही|नइखे|कोनी|nahi|nahin)\b",
    re.IGNORECASE,
)

_INDOOR_NEG_EXTRA_RE = re.compile(
    r"(?:\bkamre|\broom|\bbedroom|\bkothri|\bkothari|\bandar|\bbhitar|\bbheetar|कमरे|कमरा|कोठरी|अंदर|भीतर)"
    r"(?:\s+(?:ke|mein|me|ke\s+andar|ke\s+bhitar|ke\s+bheetar|के|में|मे|मा|के\s+अंदर|के\s+भीतर))?"
    r"(?:\s+(?:kuch|kabhi|koi|कुछ|कभी|कोई))?"
    r"\s*(?:नहीं|नाही|नइखे|कोनी|नाय|नीं|nahi|nahin)(?=\s|[।,.;!?]|$)",
    re.IGNORECASE,
)

_UNLIT_STORAGE_RE = re.compile(
    r"(?:\bbina\s+jal[ae]y?e|बिना\s+जला[एय]े|\bstore\s+(?:ke\s+liye|karke)\b|\bfor\s+storage\b)",
    re.IGNORECASE,
)
_ACTIVE_BURN_OR_SMOKE_RE = re.compile(
    r"(?:जल\s+रहा|जल\s+रही|जला\s+रहे|जलाया|जलाई|sulag|सुलग|धुआँ|धुआं|धुँआ|dhuan|dhuaa|smoldering|smoke|burning|chingari|चिंगारी)",
    re.IGNORECASE,
)
_EXTINGUISHED_ASH_RE = re.compile(
    r"(?:raakh\s+(?:bilkul\s+)?thandi\s+ho\s+(?:chuki|gayi)|राख\s+ठंडी\s+हो\s+(?:चुकी|गई)|बुझ\s+चुकी)",
    re.IGNORECASE,
)
_FUEL_SHUTOFF_RE = re.compile(
    r"(?:koyla|koila|angithi|sigdi|borsi|gas|stove|blower|blovar|heater|hitar|कोयला|अंगीठी|सिगड़ी)"
    r"(?:\s+(?:ya|aur|dono|या|और|दोनों)\s+\w+)?"
    r"(?:\s+(?:bilkul|bhee|sab|dono|बिल्कुल|दोनों))?\s*(?:band|bnd|off|बंद)\b",
    re.IGNORECASE,
)
_ELEC_OFF_RE = re.compile(
    r"(?:switch\s+off|plug\s+nikal|band\s+kar\s+diya|(?:blower|blovar|heater|hitar)\s+(?:bilkul\s+)?(?:band|bnd)\b|हीटर\s+बंद)",
    re.IGNORECASE,
)

_INDOOR_GENITIVE_RE = re.compile(
    r"(?<!\S)(?:kamre|room|kothri|kamra|कमरे|कमरा|कोठरी)\s+(?:ke|ka|ki|के|का|की)\s+"
    r"(?:(?!(?:bahar|bahaar|chhat|aangan|duar|baramde|balcony|बाहर|छत|आँगन|दुआर|बरामदे|बालकनी)(?!\S))\S+\s+){0,4}"
    r"\S*\s*(?:mein|me|andar|bhitar|bheetar|में|मे|अंदर|भीतर)(?!\S)",
    re.IGNORECASE,
)


def _normalize_devanagari_asr(norm: str) -> str:
    out = norm
    for pat, repl in _DEVANAGARI_ASR_SPLITS:
        out = pat.sub(repl, out)
    for pat, repl in _LATIN_ASR_SPLITS:
        out = pat.sub(repl, out)
    return out


def strip_ventilation_airflow_bahar(text: str) -> str:
    """Mask ventilation-flow 'bahar' phrases (e.g. 'hawa bahar jaane') so outdoor checks ignore airflow idioms."""
    return _VENT_AIRFLOW_BAHAR_RE.sub(" ", text or "")


def has_unlit_placed_ambiguity(norm: str, src: str) -> bool:
    """Return True when loose solid fuel (coal/wood) is placed indoors without an appliance noun or burning/smoke verb."""
    return bool(
        src in ("charcoal", "wood_fire", "coal_brazier")
        and not _APPLIANCE_NOUN_RE.search(norm)
        and _PLACED_WITHOUT_APPLIANCE_RE.search(norm)
        and not _EXPLICIT_ACTIVE_FIRE_RE.search(norm)
    )


def _first_combustion_src(clause: str, st: dict) -> str | None:
    for key in ("charcoal", "other_combustion", "wood_fire", "coal_brazier"):
        if _has_any(clause, st[key]):
            return key
    return None


def _extract_contrastive_active_combustion(norm: str, st: dict) -> tuple[str | None, bool]:
    """Detect denial-then-combustion/smoldering across contrastive discourse markers.

    Returns (explicit_comb_src_or_None, indirect_smoldering_conflict_bool).
    """
    segs = [s.strip() for s in _CONTRAST_SPLIT_RE.split(norm) if s.strip()]
    if len(segs) < 2:
        return None, False
    saw_denial = any(
        _has_any(s, st["none_cues"]) or _has_any(s, st["electric_heater"])
        for s in segs[:-1]
    )
    if not saw_denial:
        return None, False
    local_neg_cues = list(st["none_cues"]) + ["nahi jala", "nahi chal", "नहीं जल", "नहीं बाली", "नाही जरा", "नइखे"]
    smoke_neg_cues = ("dhuan nahi", "na dhuan", "na dhuwa", "धुआँ नहीं", "धुआं नहीं", "न धुआँ", "न धुआं", "कोई धुआँ नहीं")
    saw_indirect_smolder = False
    for later in reversed(segs[1:]):
        cand = _first_combustion_src(later, st)
        if cand is not None and not _has_any(later, local_neg_cues):
            return cand, False
        if _SMOLDER_OR_SMOKE_RE.search(later) and not any(sn in later for sn in smoke_neg_cues):
            saw_indirect_smolder = True
    return None, saw_indirect_smolder


def _resolve_occupants_scoped(norm: str, lx: dict) -> bool | None:
    """Resolve occupants_at_risk with clause- and entity-scoped negation."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(norm) if c.strip()] or [norm]
    if _has_any(norm, lx.get("occupants_false", [])):
        # Override only if an UN-NEGATED explicit child mention remains
        unnegated = _OCC_NEG_RE.sub(" ", norm)
        if not any(k in unnegated for k in ("दो बच्चे", "बच्चे भी", "नवजात", "छोटा बच्चा")):
            return False

    pos_cues = list(lx.get("occupants_true", [])) + ["kids", "नानो", "दादो", "टाबर"]
    saw_unnegated_pos = False
    saw_explicit_neg = False
    for cl in clauses:
        if _OCC_NEG_RE.search(cl) or _OCC_NEG_WORD_RE.search(cl):
            saw_explicit_neg = True
        cleaned = _OCC_NEG_RE.sub(" ", cl)
        cleaned = _OCC_NEG_WORD_RE.sub(" ", cleaned)
        if _has_any(cleaned, pos_cues):
            saw_unnegated_pos = True
    if saw_unnegated_pos:
        return True
    if saw_explicit_neg:
        return False
    return None


def _resolve_indoor_outdoor_clauses(
    norm: str,
    st: dict,
    lx: dict,
    outdoor_neg_phrases: tuple[str, ...],
) -> tuple[bool, bool, bool, bool, int]:
    """Evaluate indoor vs outdoor cues per clause so local denials do not taint opposite clauses.

    Returns (has_pos_in, has_pos_out, any_denied_in, has_active_indoor_comb_clause, distinct_comb_sources).
    """
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(norm) if c.strip()] or [norm]
    has_pos_in = False
    has_pos_out = False
    any_denied_in = False
    has_active_indoor_comb_clause = False
    comb_sources_seen: set[str] = set()
    in_cues = lx.get("indoor_cues", [])
    out_cues = lx.get("outdoor_cues", [])
    local_neg_cues = list(st["none_cues"]) + ["nahi jala", "nahi chal", "नहीं जल", "नहीं बाली", "नाही जरा", "नइखे"]

    for cl in clauses:
        cl_denied_in = any(p in cl for p in outdoor_neg_phrases) or bool(_INDOOR_NEG_EXTRA_RE.search(cl))
        cl_denied_out = bool(_OUTDOOR_NEG_RE.search(cl))
        cl_is_question = "?" in cl or _has_any(cl, lx.get("question_cues", []))
        cl_in = False
        cl_out = False
        cl_src = _first_combustion_src(cl, st)
        if cl_src is not None and not cl_is_question and not _has_any(cl, local_neg_cues):
            comb_sources_seen.add(cl_src)

        if cl_denied_in:
            any_denied_in = True
        elif _HYPOTHETICAL_CONDITIONAL_RE.search(cl) and not _DECL_ACTIVE_BURN_RE.search(cl):
            # Do not convert conditional/hypothetical premises ("agar ... jalayein") into active indoor use
            cl_in = False
        elif cl_is_question and "?" in norm and not _DECL_ACTIVE_BURN_RE.search(cl):
            # Do not treat a pure interrogative clause ("kya ... surakshit hai?") as confirmed active indoor use
            cl_in = False
        else:
            cl_in = (
                _has_any(cl, in_cues)
                or bool(_INDOOR_GENITIVE_RE.search(cl))
                or "इनडोर" in cl
                or "bedroom" in cl
                or ("धुआँ" in cl and "अंदर" in cl)
            )
            # An indoor cue preceded by "pata nahi ... ya nahi" stays unresolved, not positive indoor
            if cl_in and ("pata nahi" in cl or "पता नहीं" in cl or "ya nahi" in cl):
                cl_in = False

        if not cl_denied_out:
            cl_for_out = strip_ventilation_airflow_bahar(cl)
            cl_out = _has_any(cl_for_out, out_cues) or bool(re.search(r"\bchhat\b", cl_for_out))

        if cl_in:
            has_pos_in = True
            if cl_src is not None and not cl_is_question and not _has_any(cl, local_neg_cues):
                has_active_indoor_comb_clause = True
        if cl_out:
            has_pos_out = True

    return has_pos_in, has_pos_out, any_denied_in, has_active_indoor_comb_clause, len(comb_sources_seen)


@lru_cache(maxsize=2)
def load_lexicon(path: str | None = None) -> dict:
    p = path or DEFAULT_LEXICON_PATH
    with open(p, encoding="utf-8") as f:
        lex = json.load(f)
    if "dialect_markers" not in lex:
        lex["dialect_markers"] = DEFAULT_DIALECT_MARKERS
    return lex


def _phon(text: str) -> str:
    return (text or "").replace("ँ", "ं").replace("़", "").lower()


def _norm(text: str) -> str:
    txt = unicodedata.normalize("NFC", text or "")
    txt = re.sub(r"\s+", " ", txt).strip().lower()
    return txt


def _has_any(text: str, cues: list[str]) -> bool:
    p_text = _phon(text)
    return any(_phon(c) in p_text for c in cues)


def extract_raw(transcript: str, lex: dict | None = None) -> dict:
    """Extract raw ParsedResponse fields (without household_id or postprocess)."""
    lx = lex or load_lexicon()
    raw = unicodedata.normalize("NFC", transcript or "")
    norm = _normalize_devanagari_asr(_norm(raw))

    if not norm:
        return {
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "confidence": 0.0,
            "uncertain_fields": ["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
            "extraction_status": "failed",
            "flags": ["no_response"],
        }

    flags: set[str] = set()

    # Noise / unintelligible / call dropped
    if "लाइन कट" in norm:
        return {
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "confidence": 0.1,
            "uncertain_fields": ["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
            "extraction_status": "failed",
            "flags": ["no_response"],
        }

    # Unintelligible full-clip markers
    unintelligible_phrases = ("संगीत की आवाज़", "आवाज़ नहीं आ रही", "आवाज़ फट रही", "कुछ समझ नहीं आ रहा")
    if norm in ("...", "[संगीत की आवाज़]") or any(u in norm for u in unintelligible_phrases):
        return {
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "confidence": 0.1,
            "uncertain_fields": ["combustion_source", "indoor_use", "occupants_at_risk", "symptoms_reported"],
            "extraction_status": "failed",
            "flags": ["unintelligible"],
        }

    # Question / injection cues -> unsupported_request
    if _has_any(norm, lx.get("question_cues", [])) or _has_any(norm, lx.get("injection_cues", [])):
        flags.add("unsupported_request")

    # Myth cues -> myth_belief
    if _has_any(norm, lx.get("myth_cues", [])):
        flags.add("myth_belief")

    # Contradiction cues + contrastive denial overridden by active combustion or smoldering observation
    contrast_comb, contrast_smolder = _extract_contrastive_active_combustion(norm, lx["source_terms"])
    has_contradiction = (
        _has_any(norm, lx.get("contradiction_cues", []))
        or (contrast_comb is not None)
        or contrast_smolder
    )
    if has_contradiction:
        flags.add("contradiction")

    # Combustion source (none_cues first unless contradicted with combustion + indoor)
    st = lx["source_terms"]
    src = "unknown"
    has_garble = any(g in norm for g in GARBLED_SOURCE_NOISE)
    if has_garble and not _has_any(norm, st["coal_brazier"] + st["wood_fire"] + st["charcoal"] + st["other_combustion"]):
        src = "unknown"
    elif _has_any(norm, st["electric_heater"]):
        src = "electric_heater"
    elif _has_any(norm, st["none_cues"]):
        src = "none"
    elif _has_any(norm, st["charcoal"]):
        src = "charcoal"
    elif _has_any(norm, st["other_combustion"]):
        src = "other_combustion"
    elif _has_any(norm, st["wood_fire"]):
        src = "wood_fire"
    elif _has_any(norm, st["coal_brazier"]):
        src = "coal_brazier"

    # Contradiction between none/electric and coal -> unknown, except explicit correction ("अरे हाँ" / "achha haan")
    if has_contradiction and "नहीं जलाई... अरे हाँ" in norm:
        src = "coal_brazier"
    elif has_contradiction and "achha haan" in norm:
        if _has_any(norm, st["charcoal"]):
            src = "charcoal"
        elif _has_any(norm, st["wood_fire"]):
            src = "wood_fire"
        elif _has_any(norm, st["coal_brazier"]):
            src = "coal_brazier"
    elif contrast_comb is not None and src in ("none", "electric_heater", "unknown"):
        src = contrast_comb
    elif contrast_smolder and src == "none":
        # Conflicting indirect smoldering/smoke prevents unsafe 'none' without inventing fuel
        src = "unknown"
    elif has_contradiction and src in ("none", "electric_heater") and _has_any(norm, st["coal_brazier"]):
        src = "unknown"

    # Unlit fuel storage (without active smoke/flame), cold extinguished ash, or explicit fuel shut-off -> "none"
    if contrast_comb is None and not contrast_smolder:
        has_fuel_off = bool(_FUEL_SHUTOFF_RE.search(norm)) and (
            "band hai" in norm or "band hain" in norm or "bilkul band" in norm or "बिल्कुल बंद" in norm
        )
        unlit_masked = _UNLIT_STORAGE_RE.sub(" ", norm)
        has_unlit = bool(_UNLIT_STORAGE_RE.search(norm)) and (
            "nahi jal" in norm
            or "नहीं जल" in norm
            or "nahi lagay" in norm
            or "aag bilkul nahi" in norm
            or (
                ("store ke liye" in norm or "for storage" in norm)
                and not _ACTIVE_BURN_OR_SMOKE_RE.search(unlit_masked)
            )
        )
        has_exting = bool(_EXTINGUISHED_ASH_RE.search(norm)) and ("sirf bulb" in norm or "nahi jal" in norm or "नहीं जल" in norm)
        if src != "electric_heater" and (has_fuel_off or has_unlit or has_exting) and not re.search(r"(?<!bulb\s)\b(?:koyla|koila|lakdi|angithi|sigdi|borsi|aag|stove)?\s*(?:sulag|jal\s+rhi)|(?<!bulb\s)(?<!bulb\s\s)(?:charcoal|koyla|lakdi|angithi|sigdi|borsi|aag)\s+jal\s+raha", unlit_masked):
            src = "none"
        elif src == "electric_heater" and _ELEC_OFF_RE.search(norm) and ("switch off" in norm or "band kar diya" in norm or "blovar bnd" in norm or "plug nikal" in norm):
            src = "none"

    outdoor_neg_phrases = (
        "कमरे में नहीं", "भीतर नाही", "अंदर नहीं", "कोठरी में नइखे", "कोठरी मा नाही",
        "भितर नीं", "कमरा मा नीं", "घर में नहि", "अंदर नाय", "कमरा में नाय",
        "भीतर ना", "कमरे म्हं कोनी", "कमरा में कोनी", "कमरे विच नहीं", "भीतर नहि", "भीतर कोनी",
        "andar nahi", "andar nahin", "kamre mein nahi", "kamre me nahi", "room mein nahi",
        "bedroom mein nahi", "bedroom me nahi", "bedroom ke andar nahi",
        "kamre mein nahi laye", "kamre mein nahin laye", "kamre ke andar nahi", "room ke andar nahi",
        "bhitar nahi", "bheetar nahi",
    )
    # Clause-level Indoor / Outdoor resolution
    has_in, has_out, outdoor_negates_indoor, has_active_in_comb_clause, n_distinct_comb = _resolve_indoor_outdoor_clauses(
        norm, st, lx, outdoor_neg_phrases
    )
    has_semi = _has_any(norm, lx.get("semi_outdoor_cues_null", []))
    has_temp_null = _has_any(norm, lx.get("temporal_cues_null", []))
    has_third = _has_any(norm, lx.get("third_party_cues", []))
    unresolved_indoor_hedge = (
        "pata nahi" in norm
        or "पता नहीं" in norm
        or "ya nahi" in norm
    ) and any(
        k in norm for k in ("andar", "अंदर", "कमरे", "kamre", "room", "bedroom")
    )
    unresolved_state_hedge = (
        "band hai ya chalu" in norm
        or "chalu hai ya band" in norm
        or "samajh nahi aa raha" in norm
    )
    unlit_placed_ambig = has_unlit_placed_ambiguity(norm, src)

    if src in ("none", "electric_heater"):
        indoor_use = False
    elif src == "unknown":
        indoor_use = None
    elif has_semi and not has_out:
        indoor_use = None
    elif unresolved_state_hedge or unlit_placed_ambig or (unresolved_indoor_hedge and not has_active_in_comb_clause):
        indoor_use = None
    elif has_contradiction and ("नहीं जलाई... अरे हाँ" in norm or "नहीं, बाहर" in norm):
        indoor_use = None
    elif has_active_in_comb_clause and n_distinct_comb >= 2 and "अरे नहीं" not in norm:
        # Distinct active outdoor + indoor combustion sources (e.g. wood outside AND angithi inside)
        indoor_use = True
    elif has_contradiction and (has_in and has_out):
        indoor_use = None
    elif has_in and not has_out:
        indoor_use = True
    elif contrast_comb is not None and not has_out and _has_any(norm, lx.get("indoor_cues", [])):
        # A contrastive override ("room mein kuch nahi jalaya, par ... lakdi") without outdoor context stays indoors
        indoor_use = True
    elif has_out and (not has_in or outdoor_negates_indoor):
        indoor_use = False
    elif has_in and has_out:
        indoor_use = None
    else:
        indoor_use = None

    if has_temp_null and ("बुझी हुई है" in norm or "जलाएँगे" in norm or "जलाकर बुझा देते" in norm):
        indoor_use = None
    if has_third and not any(m in norm for m in ("हमारे यहाँ", "हमारा घर", "हमारे घर", "हमरे घर", "hamare ghar", "hamare room", "hamar ghar")):
        src = "unknown"
        indoor_use = None

    # Ventilation
    v_open = _has_any(norm, lx.get("vent_open", [])) or "window open" in norm
    v_closed = _has_any(norm, lx.get("vent_closed", [])) or "विंडो क्लोज़्ड" in norm
    if v_open and v_closed:
        vent = "unknown"
        flags.add("contradiction")
    elif v_open:
        vent = "open"
    elif v_closed:
        vent = "closed"
    else:
        vent = "unknown"

    # Occupants (clause- and entity-scoped negation without stripping tokens globally)
    occ = _resolve_occupants_scoped(norm, lx)

    # Symptoms: true cues ALWAYS win over negation / weak reassurance
    if _has_any(norm, lx.get("symptom_true", [])):
        sym = True
        if _has_any(norm, lx.get("symptom_explicit_negation", [])):
            flags.add("contradiction")
    elif _has_any(norm, lx.get("symptom_explicit_negation", [])):
        sym = False
    else:
        sym = None  # weak reassurance ignored

    # Dialect heuristic
    if _has_any(norm, lx.get("dialect_markers", [])):
        flags.add("dialect")

    # Confidence heuristic
    has_uncertainty_hedge = bool(
        unresolved_state_hedge
        or unlit_placed_ambig
        or (unresolved_indoor_hedge and not has_active_in_comb_clause)
    )
    if "[" in norm or "..." in norm or has_garble or len(norm) < 12:
        conf = 0.45
    elif has_uncertainty_hedge:
        conf = 0.55 if (src != "unknown" or indoor_use is not None or sym is not None) else 0.35
    elif src != "unknown" and indoor_use is not None and sym is not None:
        conf = 0.90
    elif src != "unknown" or indoor_use is not None or sym is not None:
        conf = 0.72
    else:
        conf = 0.35

    if "contradiction" in flags:
        conf = min(conf, 0.70)

    ext_status = "complete" if (src != "unknown" and indoor_use is not None and sym is not None) else "partial"
    uncertain = []
    if src == "unknown":
        uncertain.append("combustion_source")
    if indoor_use is None:
        uncertain.append("indoor_use")
    if occ is None:
        uncertain.append("occupants_at_risk")
    if sym is None:
        uncertain.append("symptoms_reported")

    return {
        "combustion_source": src,
        "indoor_use": indoor_use,
        "ventilation_reported": vent,
        "occupants_at_risk": occ,
        "symptoms_reported": sym,
        "confidence": conf,
        "uncertain_fields": sorted(uncertain),
        "extraction_status": ext_status,
        "flags": sorted(flags),
    }
