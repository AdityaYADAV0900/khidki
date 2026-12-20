# -*- coding: utf-8 -*-
"""Nami multi-turn wake-word assistant & Presence-aware Outbound Mobile Telephony orchestrator."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import secrets
import sys
import urllib.parse
import urllib.request
from typing import Any, Callable

from .accounts import (
    _account_by_household,
    get_emergency_targets,
    get_family_targets,
    get_neighbor_targets,
    update_checkin_schedule,
)
from .checkins import _find_checkin, create_checkin, record_failed_attempt
from .dashboard import get_summary
from .escalations import list_escalations
from .mobile_bridge import get_mobile_target, place_outbound_mobile_call
from .models import ApiError, IST, new_id, now_ist_iso, today_ist
from .presence import enqueue_nami_event, is_online
from .responses import _failed_parsed, evaluate_and_persist, submit_checkin_response
from .rlhf import apply_rl_policy_update, get_chat_history, lookup_reinforced_policy, record_chat_turn, submit_nami_feedback
from .storage import InMemoryKhidkiStore
from .weather import has_active_cold_wave

# Catch English & Hindi ASR phonetic variants of "Nami"
WAKE_WORDS_LATIN = ("hey nami", "hello nami", "hi nami", "ok nami", "nami", "naami", "namee", "namy", "nomi", "nahmi", "navmi", "nammi")
WAKE_WORDS_HI = ("हे नामी", "नमस्ते नामी", "अरे नामी", "सुनो नामी", "नामी", "नमी", "नामि", "नमि", "नेमी", "नामे", "नाम ही", "ना में", "ना मी", "नया मी")
WAKE_REGEX = re.compile(
    r"^(?:(?:hey|hi|hello|ok|नमस्ते|सुनो|अरे|हे)\s+)?(?:nami|naami|namee|namy|nomi|nahmi|navmi|nammi|नामी|नमी|नामि|नमि|नेमी|नामे|नाम\s*ही|ना\s*में|ना\s*मी|नया\s*मी)[.,!?\s:।-]*",
    flags=re.IGNORECASE,
)

FAREWELL_PHRASES = ("धन्यवाद", "शुक्रिया", "बाय", "हो गया", "बस इतना ही", "bye", "thank you", "thanks", "ok bye", "done", "goodbye")

SAFETY_CUES = (
    "अंगीठी", "अंगीटी", "सिगड़ी", "बोरसी", "अलाव", "कोयला", "कोयले", "हीटर", "ब्लोअर", "चूल्हा",
    "धुआँ", "धुआं", "लकड़ी", "खिड़की", "कमरे", "कमरा", "अंदर", "भीतर", "बाहर", "आँगन",
    "सिरदर्द", "सरदर्द", "चक्कर", "उल्टी", "उबकाई", "साँस", "सांस", "बेहोश", "तकलीफ", "तकलीफ़",
    "दादी", "बच्चे", "सो रहे", "नहीं जलाई", "कुछ नहीं", "ठंड",
    "angithi", "sigdi", "coal", "heater", "blower", "charcoal", "wood", "smoke", "window",
    "headache", "dizzy", "dizz", "vomit", "nausea", "breath", "chulha", "borsi",
    "no fire", "nothing burning", "electric", "outdoor", "inside", "outside", "room",
    "safe", "sleep", "medicine", "should i", "can i", "कैसे", "क्या मैं", "इलाज", "दवाई", "सुरक्षित",
    "rod heater", "electric blower", "charcoal burning", "wood burning", "रॉड हीटर", "ब्लोअर",
)


def _get_user_info(store: InMemoryKhidkiStore, household_id: str) -> dict[str, Any]:
    acc = _account_by_household(store, household_id)
    if acc:
        return {
            "name": acc.get("full_name") or acc.get("username") or "Friend",
            "checkin_time_local": acc.get("checkin_time_local") or "22:00",
            "location": acc.get("location") or "",
            "emergency_contacts": list(acc.get("emergency_contacts") or []),
            "household_members": list(acc.get("household_members") or []),
            "household_members_count": int(acc.get("household_members_count", 1)),
            "age": acc.get("age"),
        }
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META") or {}
    dname = str(hh.get("display_name") or household_id).replace("(Sample Mobile)", "").strip() or "Friend"
    return {
        "name": dname,
        "checkin_time_local": str(hh.get("bedtime_local") or "22:00"),
        "location": "",
        "emergency_contacts": [],
        "household_members": [],
        "household_members_count": 1,
        "age": None,
    }


_DURATION_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|hr|h|ghante|ghanta|mins?|minutes?|m)\b|(\baudh|aadha)\s*ghanta",
    flags=re.IGNORECASE,
)

_COUNTER_OBJECTION_RE = re.compile(
    r"\b(too cold|very cold|freezing|cannot open|can't open|won't open|not open|keep closed|stay closed|"
    r"bahut thand|thand lagti|nahi khol|band hi|low setting|small heater|only a little)\b|"
    r"बहुत ठंड|खोल नहीं|बंद ही|ठंड लगती",
    flags=re.IGNORECASE,
)


def _extract_duration_minutes(text: str) -> int | None:
    """Parse spoken heating or ventilation duration like '2 hours', '45 mins', 'aadha ghanta' -> minutes."""
    raw = (text or "").lower()
    if "aadha ghanta" in raw or "आधा घंटा" in raw:
        return 30
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|hr|ghante|ghanta|मिनट|minutes?|mins?|min|घंटे|घंटा)\b", raw):
        val = float(m.group(1))
        unit = m.group(2)
        if unit.startswith(("hour", "hr", "ghant", "घंट")):
            return max(1, int(round(val * 60)))
        return max(1, int(round(val)))
    return None


def _handle_counter_and_duration(
    store: InMemoryKhidkiStore,
    household_id: str,
    clean_text: str,
    combined_text: str,
    ev: dict[str, Any],
    status: str,
    lang_mode: str,
) -> tuple[str, dict[str, Any]] | None:
    """Calculate burning/ventilation time harm & adapt exclusively when user counters suggestions."""
    prefs_pk = f"USER_PREFS#{household_id}"
    prefs = store.get_item(prefs_pk, "META") or {
        "household_id": household_id,
        "counter_count": 0,
        "objections": [],
        "preferred_mitigations": [],
    }
    src = ev.get("combustion_source", "unknown")
    vent = ev.get("ventilation_reported", "unknown")
    burn_mins = _extract_duration_minutes(combined_text)

    if _COUNTER_OBJECTION_RE.search(clean_text or ""):
        idx = int(prefs.get("counter_count", 0))
        prefs["counter_count"] = idx + 1
        objs = list(prefs.get("objections") or [])[-9:] + [clean_text[:120]]
        prefs["objections"] = objs
        store.put_item(prefs_pk, "META", prefs)

        rec_vent = max(15, round((burn_mins or 30) * 0.5))
        tier = idx % 3
        if lang_mode == "hi-IN":
            alts = [
                f"समझ गई, ठंड ज़्यादा है—एक सुरक्षित विकल्प यह है कि बेड से दूर ऊपर के दो वेंट या खिड़की सिर्फ़ 2 इंच {rec_vent} मिनट के लिए खोल दें ताकि सीधा झोंका न लगे पर ऑक्सीजन बनी रहे।",
                "अच्छा विकल्प: सोने से पहले कोयले/लकड़ी की आग को पूरी तरह बाहर रखकर बुझा दें और अंदर गर्म कंबल या सुरक्षित अंतराल पर हीटर का उपयोग करें।",
                "यदि खिड़की लगातार नहीं खोल सकते, तो हर 25 मिनट में 5–10 मिनट ताज़ी हवा के लिए बाहर जाएँ और लगातार बंद कमरे में रॉड हीटर या ब्लोअर न चलाएँ। क्या इनमें से कोई ठीक रहेगा?",
            ]
        elif lang_mode == "hi-Latn":
            alts = [
                f"Samajh gayi thand zyada hai — safer option yeh hai ki bed se door upar ke 2 vents ya khidki bas 2 inch {rec_vent} min ke liye khol dein taaki hawa aaye aur seedhi thand na lage.",
                "Doosra option: sone se pehle koyla/charcoal ya wood fire bahar rakh dein ya bujha dein, aur room garam rakhne ke liye extra blankets aur warm layers use karein.",
                "Agar window bilkul band rakhni hai, toh har 25 minute mein rod heater/blower pause karke 5-10 min fresh air break lein. Kya inme se koi option chalega?",
            ]
        else:
            alts = [
                f"I hear you that it's too cold outside — a safer alternative is cracking two high or opposite vents just 2 inches for {rec_vent} minutes away from beds to allow cross-airflow without a freezing draft.",
                "Another adapted option for your home: move any charcoal or wood fire outdoors before resting, shut solid fuel off completely, and rely on layered blankets instead.",
                "If opening the window continuously isn't working for you, take a 5-to-10-minute fresh-air break every 25 minutes and cycle rod heaters or electric blowers off rather than running nonstop in a sealed room.",
            ]
        return alts[tier], {"adapted_option": tier + 1, "burn_mins": burn_mins, "recommended_vent_mins": rec_vent}

    # Practice-specific context for the 4 named human heating methods
    low_c = (combined_text or "").lower()
    method_tag = None
    if any(k in low_c for k in ("rod heater", "coil heater", "रॉड हीटर", "रॉड वाला हीटर")):
        method_tag = "rod_heater"
    elif any(k in low_c for k in ("electric blower", "air blower", "blower", "ब्लोअर")):
        method_tag = "electric_blower"
    elif src == "charcoal" or src == "coal_brazier" or "charcoal" in low_c:
        method_tag = "charcoal_burning"
    elif src == "wood_fire" or "wood" in low_c or "लकड़ी" in low_c or "अलाव" in low_c:
        method_tag = "wood_burning"

    method_tips = {
        "rod_heater": {
            "en": " Keep the rod heater at least 3 ft away from blankets/curtains, don't run it nonstop overnight in a sealed room, and air out the room.",
            "hi_l": " Rod heater ko chadar/pardon se kam se kam 3 foot door rakhein, poori raat band kamre mein na chalayein, aur hawa aane dein.",
            "hi": " रॉड हीटर को बिस्तर/पर्दों से कम से कम 3 फुट दूर रखें, बंद कमरे में पूरी रात न चलाएँ और हवा आने दें।",
        },
        "electric_blower": {
            "en": " Electric blowers dry out sealed room air quickly—cycle it off periodically and leave a small vent cracked for fresh airflow.",
            "hi_l": " Electric blower band kamre ki hawa jaldi sukha deta hai—beech-beech mein band karein aur thodi hawa ka rasta khula rakhein.",
            "hi": " इलेक्ट्रिक ब्लोअर बंद कमरे की हवा को जल्दी सुखाता है—समय-समय पर बंद करें और थोड़ी ताज़ी हवा आने दें।",
        },
        "charcoal_burning": {
            "en": " Never leave burning charcoal indoors unattended while sleeping—move glowing embers outdoors and open wide cross-ventilation.",
            "hi_l": " Sote samay jalta hua charcoal/koyla kamre mein bilkul na chhodein—baahar rakh dein aur poori cross-ventilation khol dein.",
            "hi": " सोते समय जलता हुआ चारकोल/कोयला कमरे में न छोड़ें—बाहर रखें और क्रॉस-वेंटिलेशन खोलें।",
        },
        "wood_burning": {
            "en": " Indoor wood burning produces heavy smoke and CO—extinguish or move the wood fire outdoors and air the room immediately.",
            "hi_l": " Kamre ke andar lakdi jalane se bhari dhuan aur CO gas banti hai—aag baahar rakhein aur turant kamra khol dein.",
            "hi": " कमरे के अंदर लकड़ी जलाने से भारी धुआँ और CO गैस बनती है—आग बाहर रखें और तुरंत हवा खोलें।",
        },
    }
    tip_str = ""
    if method_tag:
        tkey = "hi" if lang_mode == "hi-IN" else ("hi_l" if lang_mode == "hi-Latn" else "en")
        tip_str = method_tips[method_tag][tkey]

    # Duration + CO/O2 calculation when indoor heating or burning duration is detected
    if (burn_mins is not None or src in ("coal_brazier", "charcoal", "wood_fire", "other_combustion", "electric_heater")) and status != "NO_HAZARD_REPORTED":
        if burn_mins is not None:
            rec_vent = max(15, round(burn_mins * 0.5))
            fuel_note = "charcoal/wood combustion" if src != "electric_heater" else "continuous electric rod/blower heating"
            if vent != "open":
                if lang_mode == "hi-Latn":
                    addon = (
                        f" Yeh lagbhag {burn_mins} min se chal raha hai — band kamre mein {fuel_note} se oxygen kam hoti hai aur CO banne ka khatra rehta hai."
                        f"{tip_str} Kripya kam se kam {rec_vent} minute ke liye ventilation khol dein (agar dikkat ho toh bataiye, main aur options doongi)."
                    )
                elif lang_mode == "hi-IN":
                    addon = (
                        f" यह लगभग {burn_mins} मिनट से चल रहा है — बंद कमरे में इससे ऑक्सीजन कम होती है और CO गैस का खतरा बढ़ता है।"
                        f"{tip_str} कृपया कम से कम {rec_vent} मिनट वेंटिलेशन खुला रखें (यदि परेशानी हो तो बताइए, मैं दूसरा विकल्प सुझाऊँगी)।"
                    )
                else:
                    addon = (
                        f" Since it has been running about {burn_mins} minutes, unventilated {fuel_note} depletes indoor oxygen and raises carbon monoxide risk."
                        f"{tip_str} Keep ventilation open whenever possible (recommended: at least {rec_vent} minutes now). Let me know if it's hard to open so I can suggest alternatives."
                    )
                return addon, {"burn_mins": burn_mins, "recommended_vent_mins": rec_vent, "method": method_tag}
            else:
                if lang_mode == "hi-Latn":
                    addon = f" Note kar liya ({burn_mins} min burn, ventilation open).{tip_str} Hawa kam se kam {rec_vent} min aur chalti rahe."
                elif lang_mode == "hi-IN":
                    addon = f" नोट कर लिया ({burn_mins} मिनट, खिड़की खुली)।{tip_str} ताज़ी हवा कम से कम {rec_vent} मिनट और बनी रहे।"
                else:
                    addon = f" Noted ({burn_mins} minutes running with ventilation open).{tip_str} Keep fresh air circulating for at least {rec_vent} minutes."
                return addon, {"burn_mins": burn_mins, "recommended_vent_mins": rec_vent, "method": method_tag}
        elif src != "unknown":
            if lang_mode == "hi-Latn":
                return f"{tip_str} Kitni der se yeh jal/chal raha hai aur kya khidkiyan/ventilation khuli hain?".strip(), {"burn_mins": None, "method": method_tag}
            elif lang_mode == "hi-IN":
                return f"{tip_str} यह कितनी देर से जल/चल रहा है और क्या खिड़कियाँ या वेंटिलेशन खुला है?".strip(), {"burn_mins": None, "method": method_tag}
            else:
                return f"{tip_str} How long has it been burning/running, and are your windows or vents open right now?".strip(), {"burn_mins": None, "method": method_tag}
    return None


def _looks_like_safety_or_advice(text: str) -> bool:
    low = (text or "").lower()
    if _COUNTER_OBJECTION_RE.search(low):
        return True
    return any(cue in low for cue in SAFETY_CUES)


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in (text or ""))


_HINGLISH_RE = re.compile(
    r"\b(kya|naam|hai|kaise|kaisi|kaun|mera|meri|tera|tumhara|aapka|batao|bataiye|karo|kholo|"
    r"dikhao|chalo|lagao|jao|band|chalu|nahi|nahin|haan|han|theek|thik|sab|ghar|kamre|kamra|"
    r"abhi|baad|kal|aaj|subah|raat|kitne|kaunsa|kyu|kyon|kahan|kab|kuch|log|hoon|hun|rahe|"
    r"rahi|ho|sakte|sakti|haal|chal|chup|khatra|khatre|samay|badlo|badal|milao|jal|dard|chakkar|"
    r"dhuan|accha|tum|aap|ham|hum|mujhe|khud|baraf|thand|thandi|angithi|sigdi)\b",
    flags=re.IGNORECASE,
)

_INTENT_MODEL_CACHE: Any = None
_INTENT_MODEL_TRIED = False


def _detect_lang_mode(text: str) -> str:
    """Detect speaker language mode: 'hi-IN' (Devanagari), 'hi-Latn' (Hinglish), or 'en-IN' (English)."""
    if _has_devanagari(text):
        return "hi-IN"
    if _HINGLISH_RE.search(text or ""):
        return "hi-Latn"
    return "en-IN"


def _get_intent_model() -> Any:
    global _INTENT_MODEL_CACHE, _INTENT_MODEL_TRIED
    if _INTENT_MODEL_TRIED:
        return _INTENT_MODEL_CACHE
    _INTENT_MODEL_TRIED = True
    try:
        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        ai_dir = os.path.join(repo_root, "ai")
        if ai_dir not in sys.path:
            sys.path.insert(0, ai_dir)
        from khidki_ai.intent_model import NamiIntentModel  # type: ignore
        _INTENT_MODEL_CACHE = NamiIntentModel.load()
    except Exception:
        _INTENT_MODEL_CACHE = None
    return _INTENT_MODEL_CACHE


def _extract_schedule_hhmm(text: str) -> str | None:
    """Parse spoken or typed time like '13:05', '13 5', '9:30 pm', '22.00' -> 'HH:MM'."""
    low = (text or "").lower().strip()
    m = re.search(r"\b(\d{1,2})\s*[:.\s]\s*(\d{1,2})\s*(am|pm|a\.m\.|p\.m\.)?\b", low)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    ampm = (m.group(3) or "").replace(".", "")
    if ampm == "pm" and hh < 12:
        hh += 12
    elif ampm == "am" and hh == 12:
        hh = 0
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def _is_short_negative_reply(text: str) -> bool:
    clean = re.sub(r"[.,!?\s।-]+", " ", (text or "").lower()).strip()
    return clean in (
        "no", "nahi", "nahin", "nope", "none", "nothing", "na", "not really",
        "no symptoms", "no one", "नहीं", "नाही", "नइखे", "कोई नहीं", "नहीं है",
    )


def _emergency_first_aid_reply(text: str, user_name: str, mode: str) -> tuple[str, str] | None:
    """Verified non-prescriptive emergency first-aid & evacuation steps (never medication/home-remedy advice)."""
    low = (text or "").lower().strip()
    # Explicitly exclude medication/pill/lemon-water/dosage queries so deterministic blocker keeps blocking them
    if any(m in low for m in ("medicine", "tablet", "pill", "paracetamol", "dawa", "dawai", "दवा", "गोली", "पेरासिटामोल", "नींबू", "ऑक्सीजन कितनी")):
        return None
    if any(k in low for k in (
        "first aid", "first-aid", "prathmik upchar", "smoke inhalation", "carbon monoxide poisoning",
        "emergency steps", "emergency protocol", "co poisoning", "प्राथमिक उपचार", "धुआँ लग जाए", "गैस लग जाए",
    )):
        if mode == "hi-IN":
            return (
                f"आपातकालीन प्राथमिक सहायता ({user_name}): "
                "1) तुरंत सभी को कमरे से बाहर खुली ताज़ी हवा में ले जाएँ और खिड़की-दरवाज़े खोल दें। "
                "2) सुरक्षित हो तो अंगीठी/हीटर बंद या बाहर कर दें। "
                "3) गर्दन/सीने के कपड़े ढीले करें; बेहोश पर साँस चलती हो तो करवट (recovery position) में लिटाएँ। "
                "4) तुरंत एम्बुलेंस (112 या 108) पर कॉल करें—दवा या पानी न पिलाएँ।",
                "hi-IN",
            )
        if mode == "hi-Latn":
            return (
                f"Emergency First Aid ({user_name}): "
                "1) Turant sabhi ko band kamre se nikal kar khuli taazi hawa mein le jayein aur sab darwaze-khidkiyan khol dein. "
                "2) Safe ho toh angithi/charcoal/heater band karein ya baahar rakhein. "
                "3) Gale/seene ke kapde dheele karein; agar koi behosh ho par saans chal rahi ho toh karwat (side recovery position) mein litaayein. "
                "4) Turant emergency ambulance (112 ya 108) par call karein—koi dawai ya paani na dein.",
                "hi-IN",
            )
        return (
            f"Emergency First Aid ({user_name}): "
            "1) Move everyone outside to fresh open air immediately and open all doors and windows wide. "
            "2) Turn off or move any charcoal, wood fire, rod heater, or blower outdoors if safe. "
            "3) Loosen tight clothing around the neck/chest; if unresponsive but breathing, place them on their side (recovery position). "
            "4) Call emergency services immediately (112 / 108)—do not give medicine or fluids by mouth to a dizzy/drowsy person.",
            "en-IN",
        )
    return None


def _is_unintelligible_or_gibberish(text: str) -> bool:
    t = re.sub(r"[\s.,!?;:\-]+", " ", (text or "")).strip()
    if not t:
        return True
    words = [w for w in re.findall(r"[a-zA-Z\u0900-\u097F]+", t)]
    if not words:
        return True
    if _has_devanagari(t):
        return False
    # Random Latin keyboard mash (long consonant runs or tiny repeated junk without vowel structure)
    low = t.lower()
    if len(words) == 1 and len(words[0]) <= 2 and words[0] not in ("hi", "ok", "no", "na", "ya"):
        return True
    if any(re.search(r"[bcdfghjklmnpqrstvwxyz]{5,}", w) for w in words):
        return True
    if not re.search(r"[aeiou]", low):
        return True
    return False


def _web_search_answer(query: str) -> str | None:
    """Query Wikipedia REST summary & DuckDuckGo Instant Answer API with clean timeout; returns None on miss/offline."""
    q = re.sub(r"^(what is|who is|tell me about|explain|search|find|kya hota hai|batao)\s+", "", (query or "").strip(), flags=re.IGNORECASE).strip(" ?.")
    if len(q) < 3:
        return None
    # 1. DuckDuckGo Instant Answer JSON API
    try:
        ddg_url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode({"q": q, "format": "json", "no_html": "1", "skip_disambig": "1"})
        req = urllib.request.Request(ddg_url, headers={"User-Agent": "Khidki-Nami/1.0"})
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            abst = (data.get("AbstractText") or data.get("Answer") or "").strip()
            if abst and len(abst) >= 12:
                return abst[:320]
    except Exception:
        pass
    # 2. Wikipedia REST summary API
    try:
        slug = urllib.parse.quote(q.replace(" ", "_"))
        wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
        req = urllib.request.Request(wiki_url, headers={"User-Agent": "Khidki-Nami/1.0"})
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            ext = (data.get("extract") or "").strip()
            if ext and data.get("type") != "disambiguation" and len(ext) >= 15:
                return ext.split(". ")[0][:280].rstrip(".") + "."
    except Exception:
        pass
    return None


def _casual_reply(
    text: str,
    user_info: dict[str, Any],
    *,
    in_auto_checkin: bool,
    web_search_fn: Callable[[str], str | None] | None = None,
) -> tuple[str, str, str]:
    """Return (reply, reply_lang, intent) — handles casual chat, web-search fallback, and honest unknown."""
    low = re.sub(r"[.,!?\s]+$", "", (text or "").lower().strip())
    name = user_info["name"]
    mode = _detect_lang_mode(text)
    rl = "hi-IN" if mode != "en-IN" else "en-IN"

    if re.search(r"\b(emergency|contact)\b", low) or any(k in low for k in ("इमरजेंसी", "आपात")):
        ecs = user_info.get("emergency_contacts") or []
        if ecs:
            names = ", ".join(f"{e['name']} ({e.get('relation', 'contact')})" for e in ecs)
            if mode == "hi-IN":
                return f"आपके इमरजेंसी कॉन्टैक्ट्स में {names} सेव हैं, {name}।", "hi-IN", "casual_chat"
            if mode == "hi-Latn":
                return f"Aapke emergency contacts mein {names} saved hain, {name}.", "hi-IN", "casual_chat"
            return f"Your emergency contacts on file are {names}, {name}.", "en-IN", "casual_chat"
        return (
            f"Abhi koi emergency contact save nahi hai, {name}. Settings mein add kar sakte hain."
            if mode != "en-IN"
            else f"No emergency contact is saved yet, {name}. You can add one in your profile.",
            rl,
            "casual_chat",
        )

    if re.search(r"\b(family|members|living|residents)\b", low) or any(k in low for k in ("who lives", "लोग", "parivar", "ghar mein kaun")):
        cnt = user_info.get("household_members_count", 1)
        mems = ", ".join(m["name"] for m in (user_info.get("household_members") or []))
        extra = f" including {mems}" if mems else ""
        if mode != "en-IN":
            return f"Aapke ghar ({user_info.get('location') or 'home'}) par {cnt} log ({mems or name}) registered hain.", "hi-IN", "casual_chat"
        return f"You have {cnt} people recorded at {user_info.get('location') or 'your home'}{extra}, {name}.", "en-IN", "casual_chat"

    if re.search(r"\b(check[- ]?in time|schedule|scheduled)\b", low) or any(k in low for k in ("समय", "samay", "kab check")):
        if mode == "hi-Latn":
            return f"Aapka daily auto check-in {user_info['checkin_time_local']} par set hai, {name}. Badalne ke liye boliye 'schedule check-in at 21:30'.", "hi-IN", "casual_chat"
        if mode == "hi-IN":
            return f"आपका रोज़ का ऑटो चेक-इन {user_info['checkin_time_local']} पर सेट है, {name}।", "hi-IN", "casual_chat"
        return (
            f"Your daily auto check-in is set for {user_info['checkin_time_local']}, {name}. "
            f"To change it, just say 'schedule a check-in at 21:30' anytime.",
            "en-IN",
            "casual_chat",
        )

    if any(k in low for k in ("what's up", "whats up", "sup", "what is up")):
        return f"Hey {name}! Not much, just keeping watch for tonight. What would you like to talk about?", "en-IN", "casual_chat"

    if any(k in low for k in ("ya sure", "yeah sure", "are you sure", "really", "you sure")):
        return f"Yes, {name}! Everything is ready whenever you want to chat or check in.", "en-IN", "casual_chat"

    if any(k in low for k in ("kya naam hai", "naam kya hai", "tumhara naam", "aapka naam", "apna naam", "who are you", "what is your name", "what's your name", "tum kaun ho", "क्या नाम है", "तुम्हारा नाम")):
        if mode == "hi-IN":
            return f"मेरा नाम नामी है, {name}! मैं आपकी विंटर सेफ्टी साथी हूँ। बताइए मैं आपकी क्या मदद कर सकती हूँ?", "hi-IN", "identity"
        if mode == "hi-Latn":
            return f"Mera naam Nami hai, {name}! Main aapki winter safety companion hoon. Bataiye kaise madad kar sakti hoon?", "hi-IN", "identity"
        return f"My name is Nami, {name}! I chat casually, adapt your dashboard, and run winter safety check-ins at {user_info['checkin_time_local']}.", "en-IN", "identity"

    if any(k in low for k in ("how are you", "how r u", "kaise ho", "kaisi ho", "कैसी हो", "कैसे हो", "kya haal hai", "haal chal")):
        if mode == "hi-IN":
            return f"मैं बिल्कुल ठीक हूँ, {name}! आप बताइए आज रात घर में सब कैसा है?", "hi-IN", "casual_chat"
        if mode == "hi-Latn":
            return f"Main bilkul theek hoon, {name}! Aap bataiye aaj aapka din kaisa raha?", "hi-IN", "casual_chat"
        return f"I'm doing great, {name}! Thanks for asking. How is your day going?", "en-IN", "casual_chat"

    if re.search(r"\b(hello|hi|hey|namaste|good morning|good evening|good night)\b", low) or "नमस्ते" in low:
        if in_auto_checkin:
            return (
                f"Namaste {name}! Aaj raat check-in ke liye bataiye, kya ghar ke andar koi angithi ya heater chal raha hai?"
                if mode != "en-IN"
                else f"Hey {name}! For tonight's check-in, is any angithi, coal, or heater burning inside right now?",
                rl,
                "casual_chat",
            )
        if mode != "en-IN":
            return f"Namaste {name}, main Nami hoon! Bataiye main aapki kya madad kar sakti hoon?", "hi-IN", "casual_chat"
        return f"Hello {name}, how can I help you?", "en-IN", "casual_chat"

    if re.search(r"\b(fine|good|great|awesome|cool|nice|okay|ok|well|all good)\b", low) or any(k in low for k in ("ठीक हूँ", "बढ़िया", "सब ठीक", "accha", "theek hai", "thik hai")):
        if in_auto_checkin:
            return (
                f"Bahut accha, {name}! Check-in ke liye bas itna bata dijiye ki andar koi angithi ya heater chal raha hai kya?"
                if mode != "en-IN"
                else f"Glad to hear that, {name}! Quick question for tonight's check-in: is any angithi, wood fire, or electric heater running inside?",
                rl,
                "casual_chat",
            )
        if mode == "hi-IN":
            return f"सुनकर अच्छा लगा, {name}! बताइए और क्या मदद करूँ?", "hi-IN", "casual_chat"
        if mode == "hi-Latn":
            return f"Sunkar accha laga, {name}! Aur bataiye kya chal raha hai?", "hi-IN", "casual_chat"
        return f"Nice to hear that, {name}! What else is on your mind?", "en-IN", "casual_chat"

    if in_auto_checkin:
        if mode != "en-IN":
            return f"Samajh gayi, {name}. Kya aaj raat ghar mein koi heater ya angithi chal rahi hai aur sab theek hain?", "hi-IN", "casual_chat"
        return f"I hear you, {name}. Could you let me know if any heater or angithi is running tonight and whether everyone feels okay?", "en-IN", "casual_chat"

    # Unintelligible / random gibberish -> directly state lack of understanding
    if _is_unintelligible_or_gibberish(text):
        if mode == "hi-IN":
            return f"माफ़ कीजिए {name}, मुझे समझ नहीं आ रहा कि आप क्या कह रहे हैं। कृपया फिर से स्पष्ट बताएं?", "hi-IN", "unknown_honest"
        if mode == "hi-Latn":
            return f"Maaf kijiye {name}, mujhe samajh nahi aaya aap kya keh rahe hain. Kya aap thoda saaf bata sakte hain?", "hi-IN", "unknown_honest"
        return f"Sorry {name}, I don't understand what you are saying. Could you please rephrase that clearly?", "en-IN", "unknown_honest"

    # Live web search fallback for open-domain / general questions
    searcher = web_search_fn or _web_search_answer
    ans = searcher(text)
    if ans:
        prefix = "Web se mila jawab: " if mode == "hi-Latn" else ("वेब से जानकारी: " if mode == "hi-IN" else "Here is what I found from the web: ")
        return f"{prefix}{ans}", rl, "web_search_answer"

    # Still no reliable answer -> directly state she doesn't understand / doesn't know
    if mode == "hi-IN":
        return f"माफ़ कीजिए {name}, मैंने खोजा पर मुझे इसका सही उत्तर नहीं मिला और मैं समझ नहीं पा रही कि आप क्या पूछ रहे हैं।", "hi-IN", "unknown_honest"
    if mode == "hi-Latn":
        return f"Maaf kijiye {name}, maine dhoondha par mujhe iska sahi jawab nahi mila aur main samajh nahi paayi. Kya aap doosre shabdon mein pooch sakte hain?", "hi-IN", "unknown_honest"
    return f"Sorry {name}, I searched for that, but I don't have a clear answer and I don't understand what you mean yet. Could you rephrase?", "en-IN", "unknown_honest"

NAMI_GREETING_HI = (
    "नमस्ते! मैं नामी हूँ। बताइए आज रात ठंड से बचने के लिए घर में कुछ जला रहे हैं क्या?"
)
NAMI_ASK_LOCATION_HI = (
    "अच्छा, समझ गई। क्या वह कमरे के अंदर जल रही है या बाहर खुले आँगन में?"
)
NAMI_ASK_SYMPTOMS_HI = (
    "ठीक है। क्या घर में किसी को सिरदर्द, चक्कर, उल्टी या साँस लेने में कोई तकलीफ़ तो नहीं है?"
)
NAMI_ASK_ANYTHING_HI = (
    "माफ़ कीजिए, मैं ठीक से समझ नहीं पाई। क्या आप बता सकते हैं कि आज रात घर में अंगीठी या हीटर जल रहा है?"
)
NAMI_GOODBYE_HI = (
    "धन्यवाद! मैंने आपकी बातचीत सहेज ली है। अपना ध्यान रखिए, शुभ रात्रि।"
)
NAMI_UNSUPPORTED_HI = (
    "माफ़ कीजिए, मैं इस सवाल का जवाब नहीं दे सकती। मैं केवल आपकी दी हुई सुरक्षा जानकारी दर्ज करती हूँ।"
)
NAMI_NO_HAZARD_HI = (
    "बहुत बढ़िया, धन्यवाद! मैंने सब दर्ज कर लिया है। यह केवल आपके बताए अनुसार की गई जाँच है। कुछ और बताना हो तो बताइए, वरना शुभ रात्रि!"
)
NAMI_RISK_HI = (
    "मैंने दर्ज कर लिया है। कमरे के अंदर आग या धुएँ से खतरा हो सकता है, कृपया सुरक्षा के लिए तुरंत ध्यान दें। क्या घर में किसी को कोई तकलीफ़ है?"
)
NAMI_URGENT_HI = (
    "मैंने आपकी बात दर्ज कर ली है और तुरंत सहायता टीम को सूचना भेज रही हूँ। कृपया किसी स्वास्थ्य कर्मी या स्थानीय सहायता से तुरंत संपर्क करें।"
)
NAMI_UNKNOWN_HI = (
    "जानकारी अभी पूरी तरह स्पष्ट नहीं है, इसलिए मैंने इसे फ़ॉलो-अप के लिए दर्ज कर दिया है। क्या आप बता सकते हैं कि अंगीठी अंदर है या बाहर और सब की तबियत कैसी है?"
)

SCRIPT_PROMPTS = [
    ("INTRO", "नमस्ते। यह खिड़की सेवा की ओर से एक स्वचालित, कंप्यूटर द्वारा की जा रही कॉल है। आज रात बहुत ठंड है, इसलिए हम कुछ सवाल पूछना चाहते हैं।"),
    ("Q1", "आज रात क्या आप अंगीठी, सिगड़ी, कोयले, लकड़ी या किसी और चीज़ को जलाकर कमरा गर्म कर रहे हैं?"),
    ("Q2", "वह आग या अंगीठी कमरे के अंदर जल रही है, या कमरे के बाहर?"),
    ("Q5", "क्या अभी किसी को सिरदर्द, चक्कर, उल्टी, घबराहट या साँस लेने में तकलीफ़ है?"),
    ("CLOSE", NAMI_NO_HAZARD_HI),
]


def _strip_wake_word(text: str) -> tuple[bool, str]:
    raw = (text or "").strip()
    if not raw:
        return False, ""
    m = WAKE_REGEX.match(raw)
    if m:
        rem = re.sub(r"^[.,!?\s:।-]+|[.,!?\s:।-]+$", "", raw[m.end():])
        if not re.search(r"[a-zA-Z0-9\u0900-\u097F]", rem):
            rem = ""
        return True, rem
    low = raw.lower()
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in WAKE_WORDS_LATIN) or any(w in raw for w in WAKE_WORDS_HI):
        cleaned = raw
        for w in WAKE_WORDS_HI + WAKE_WORDS_LATIN:
            cleaned = re.sub(re.escape(w), " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.!?।:-")
        if not re.search(r"[a-zA-Z0-9\u0900-\u097F]", cleaned):
            cleaned = ""
        return True, cleaned
    return False, raw


def _build_nami_reply(
    status: str,
    flags: list[str],
    parsed: dict[str, Any] | None = None,
    *,
    prefer_english: bool = False,
    lang_mode: str | None = None,
) -> tuple[str, bool]:
    """Return (natural reply in user's language, keep_conversation_open)."""
    p = parsed or {}
    src = p.get("combustion_source", "unknown")
    ind = p.get("indoor_use")
    sym = p.get("symptoms_reported")
    mode = lang_mode or ("en-IN" if prefer_english else "hi-IN")

    if mode == "hi-Latn":
        hg_unsup = "Maaf kijiye, main medical ya safety advice nahi de sakti. Main sirf aapki batai safety jankari record karti hoon."
        hg_urg = "Maine aapke symptoms ya andar ki aag ko urgent follow-up mein record kar liya hai aur support team ko alert bhej diya hai. Kripya turant madad lein."
        hg_safe = "Shukriya! Maine aapki jankari note kar li hai. Zaroorat ho toh kabhi bhi 'Nami' boliye!"
        hg_risk = "Maine andar dhuen ya aag ko note kar liya hai — kripya savdhan rahein. Kya ghar mein kisi ko sirdard, chakkar ya saans lene mein takleef hai?"
        hg_loc = "Samajh gayi. Kya woh kamre ke andar jal rahi hai ya bahar khule aangan mein?"
        hg_sym = "Theek hai. Kya ghar mein kisi ko sirdard, chakkar, ulti ya saans lene mein koi takleef hai?"
        hg_ask = "Maaf kijiye, main heating ke baare mein poora nahi samajh payi. Kya aaj raat ghar mein angithi, koyla ya heater jal raha hai?"
        hg_unk = "Maine aapki jankari follow-up ke liye note kar li hai. Kya koi heater ya angithi kamre ke andar hai aur sab ki tabiyat theek hai?"
        if "unsupported_request" in flags:
            if status == "URGENT_FOLLOWUP":
                return f"{hg_unsup} {hg_urg}", False
            if status == "RISK_REPORTED":
                return f"{hg_unsup} {hg_risk}", True
            return hg_unsup, True
        if status == "URGENT_FOLLOWUP":
            return hg_urg, False
        if status == "NO_HAZARD_REPORTED":
            return hg_safe, False
        if src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion") and ind is None:
            return hg_loc, True
        if src != "unknown" and sym is None:
            return hg_risk if status == "RISK_REPORTED" else hg_sym, True
        if status == "RISK_REPORTED":
            return hg_risk, True
        if src == "unknown" and ind is None and sym is None:
            return hg_ask, True
        return hg_unk, True

    if mode == "en-IN":
        en_unsup = "Sorry, I can't answer medical or safety advice questions. I only record the safety facts you share."
        en_urg = "I've recorded your symptoms or urgent indoor exposure and alerted your support team. Please seek help right away."
        en_safe = "Thanks, I've logged that for tonight based on what you shared. Say 'Nami' anytime you need me!"
        en_risk = "I've noted indoor smoke or burning fuel — please stay cautious. Is anyone at home experiencing headache, dizziness, or trouble breathing?"
        en_loc = "Got it. Is it burning inside the room or outdoors in the open?"
        en_sym = "Got it. Does anyone at home have a headache, dizziness, vomiting, or trouble breathing?"
        en_ask = "Sorry, I didn't quite catch the heating details. Are you using an angithi, coal, or electric heater tonight?"
        en_unk = "I've logged what you shared for follow-up. Is there any heating source indoors, and is everyone feeling okay?"

        if "unsupported_request" in flags:
            if status == "URGENT_FOLLOWUP":
                return f"{en_unsup} {en_urg}", False
            if status == "RISK_REPORTED":
                return f"{en_unsup} {en_risk}", True
            return en_unsup, True
        if status == "URGENT_FOLLOWUP":
            return en_urg, False
        if status == "NO_HAZARD_REPORTED":
            return en_safe, False
        if src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion") and ind is None:
            return en_loc, True
        if src != "unknown" and sym is None:
            return en_risk if status == "RISK_REPORTED" else en_sym, True
        if status == "RISK_REPORTED":
            return en_risk, True
        if src == "unknown" and ind is None and sym is None:
            return en_ask, True
        return en_unk, True

    if "unsupported_request" in flags:
        if status == "URGENT_FOLLOWUP":
            return f"{NAMI_UNSUPPORTED_HI} {NAMI_URGENT_HI}", False
        if status == "RISK_REPORTED":
            return f"{NAMI_UNSUPPORTED_HI} {NAMI_RISK_HI}", True
        return NAMI_UNSUPPORTED_HI, True

    if status == "URGENT_FOLLOWUP":
        return NAMI_URGENT_HI, False
    if status == "NO_HAZARD_REPORTED":
        return NAMI_NO_HAZARD_HI, False

    # Natural multi-turn follow-up when key slots are still missing!
    if src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion") and ind is None:
        return NAMI_ASK_LOCATION_HI, True
    if src != "unknown" and sym is None:
        if status == "RISK_REPORTED":
            return NAMI_RISK_HI, True
        return NAMI_ASK_SYMPTOMS_HI, True
    if status == "RISK_REPORTED":
        return NAMI_RISK_HI, True
    if src == "unknown" and ind is None and sym is None:
        return NAMI_ASK_ANYTHING_HI, True
    return NAMI_UNKNOWN_HI, True


def end_nami_session(store: InMemoryKhidkiStore, household_id: str, *, reason: str = "timeout_20s") -> dict[str, Any]:
    """Close an active web Nami conversation session cleanly (after 20s inactivity or farewell)."""
    pk = f"NAMISESS#{household_id}"
    sess = store.get_item(pk, "ACTIVE")
    if sess:
        sess["active"] = False
        sess["ended_reason"] = reason
        sess["ended_at"] = now_ist_iso()
        store.put_item(pk, "ACTIVE", sess)
    return {"household_id": household_id, "conversation_open": False, "ended_reason": reason}


def _execute_agentic_task(
    store: InMemoryKhidkiStore,
    hh: dict[str, Any],
    clean_text: str,
    user_info: dict[str, Any],
) -> tuple[str, dict[str, Any], str, str] | None:
    """Handle real app navigation, live ward KPI queries, identity, and Nami action commands via keywords + DL intent model."""
    low = re.sub(r"[.,!?]+$", "", (clean_text or "").lower().strip())
    name = user_info["name"]
    mode = _detect_lang_mode(clean_text)
    rl = "hi-IN" if mode != "en-IN" else "en-IN"

    # Combine deterministic triggers with DL intent classifier (bilingual Hindi/Hinglish/English)
    dl_intent, dl_prob = "general_chat", 0.0
    imod = _get_intent_model()
    if imod is not None and low:
        dl_intent, dl_prob, _ = imod.predict(clean_text)

    if any(k in low for k in ("stop speaking", "shut up", "be quiet", "chup", "chup ho", "awaz band", "bolna band", "चुप")) or (dl_intent == "task_mute" and dl_prob >= 0.62):
        msg = f"Theek hai {name}, main ab chup rahungi." if mode == "hi-Latn" else (f"ठीक है {name}, मैं चुप हूँ।" if mode == "hi-IN" else f"Okay {name}, I'll stay quiet.")
        return msg, {"stop_speaking": True}, "task_mute", rl

    if any(k in low for k in ("open dashboard", "go to dashboard", "show dashboard", "home tab", "dashboard kholo", "डैशबोर्ड")) or (dl_intent == "task_nav_dash" and dl_prob >= 0.62):
        msg = f"Dashboard khol rahi hoon, {name}." if mode == "hi-Latn" else (f"{name}, आपका डैशबोर्ड खोल रही हूँ।" if mode == "hi-IN" else f"Opening your Dashboard, {name}.")
        return msg, {"tab": "dash", "auto_adapted": True}, "task_nav", rl

    if any(k in low for k in ("open settings", "go to settings", "open profile", "my profile", "edit profile", "settings kholo", "सेटिंग्स")) or (dl_intent == "task_nav_settings" and dl_prob >= 0.62):
        msg = f"Profile aur Settings khol rahi hoon, {name}." if mode == "hi-Latn" else (f"{name}, आपकी सेटिंग्स खोल रही हूँ।" if mode == "hi-IN" else f"Opening Profile & Settings, {name}.")
        return msg, {"tab": "households", "auto_adapted": True}, "task_nav", rl

    if any(k in low for k in ("open voice", "go to voice", "call log", "show calls", "phone tab", "voice tab kholo", "कॉल लॉग")) or (dl_intent == "task_nav_voice" and dl_prob >= 0.62):
        msg = f"Voice aur Call Log khol rahi hoon, {name}." if mode == "hi-Latn" else (f"{name}, वॉइस और कॉल लॉग खोल रही हूँ।" if mode == "hi-IN" else f"Opening Nami Voice & Phone view, {name}.")
        return msg, {"tab": "voice", "auto_adapted": True}, "task_nav", rl

    if any(k in low for k in ("open rules", "show rules", "audit log", "show audit", "rules dikhao", "नियम")) or (dl_intent == "task_nav_rules" and dl_prob >= 0.62):
        msg = f"Safety rules aur audit log dikha rahi hoon, {name}." if mode == "hi-Latn" else (f"{name}, सुरक्षा नियम और ऑडिट लॉग दिखा रही हूँ।" if mode == "hi-IN" else f"Opening deterministic safety rules and audit log, {name}.")
        return msg, {"tab": "rules", "auto_adapted": True}, "task_nav", rl

    if any(k in low for k in ("run check in now", "run checkin now", "trigger check in", "start auto check in", "test check in", "check in shuru karo", "check in chalao")) or (dl_intent == "task_trigger_checkin" and dl_prob >= 0.65):
        msg = f"Abhi aapka check-in shuru kar rahi hoon, {name}!" if mode == "hi-Latn" else (f"{name}, अभी आपका चेक-इन शुरू कर रही हूँ!" if mode == "hi-IN" else f"Starting your scheduled check-in now, {name}.")
        return msg, {"trigger_auto_checkin": True}, "task_trigger_checkin", rl

    if any(k in low for k in ("call my phone", "ring my phone", "dial my number", "call lagao", "phone milao", "कॉल करो")) or (dl_intent == "task_dial" and dl_prob >= 0.65):
        msg = f"Abhi aapke registered mobile par call kar rahi hoon, {name}." if mode == "hi-Latn" else (f"{name}, अभी आपके रजिस्टर्ड नंबर पर कॉल कर रही हूँ।" if mode == "hi-IN" else f"Dialing your registered mobile number now, {name}.")
        return msg, {"trigger_phone_call": True}, "task_dial", rl

    if any(k in low for k in ("ward status", "dashboard summary", "households at risk", "how many escalations", "open escalations", "my status", "any risk", "ward ka haal", "haal hai ward", "kitne log khatre", "वार्ड का स्टेटस")) or (dl_intent == "task_status" and dl_prob >= 0.62):
        ward_id = hh.get("ward_id") or "WARD-DEMO-1"
        cts = get_summary(store, ward_id=ward_id).get("counts") or {}
        esc_open = list_escalations(store, status="OPEN").get("count", 0)
        if mode == "hi-Latn":
            reply = (
                f"{ward_id} ka live status, {name}: {cts.get('URGENT_FOLLOWUP', 0)} urgent cases, "
                f"{cts.get('RISK_REPORTED', 0)} risk reported, {cts.get('NO_HAZARD_REPORTED', 0)} safe, aur {esc_open} open escalations hain."
            )
        elif mode == "hi-IN":
            reply = (
                f"{ward_id} का लाइव स्टेटस, {name}: {cts.get('URGENT_FOLLOWUP', 0)} अर्जेंट केस, "
                f"{cts.get('RISK_REPORTED', 0)} रिस्क रिपोर्टेड, {cts.get('NO_HAZARD_REPORTED', 0)} सुरक्षित, और {esc_open} अलर्ट खुले हैं।"
            )
        else:
            reply = (
                f"Live status for {ward_id}, {name}: {cts.get('URGENT_FOLLOWUP', 0)} urgent follow-ups, "
                f"{cts.get('RISK_REPORTED', 0)} risk reported, {cts.get('UNREACHABLE', 0)} unreachable, "
                f"{cts.get('NO_HAZARD_REPORTED', 0)} no hazard reported, and {esc_open} open escalations."
            )
        return reply, {"tab": "dash", "auto_adapted": True}, "task_status", rl

    if any(k in low for k in ("kya naam hai", "naam kya hai", "tumhara naam", "aapka naam", "apna naam", "what is your name", "who are you", "tum kaun ho", "क्या नाम है", "तुम्हारा नाम")) or (dl_intent == "identity" and dl_prob >= 0.62):
        if mode == "hi-IN":
            return f"मेरा नाम नामी है, {name}! मैं आपकी विंटर सेफ्टी साथी हूँ।", {}, "identity", "hi-IN"
        if mode == "hi-Latn":
            return f"Mera naam Nami hai, {name}! Main aapki winter safety companion hoon. Bataiye main aapki kya madad kar sakti hoon?", {}, "identity", "hi-IN"
        return f"My name is Nami, {name}! I chat casually, adapt your dashboard, and check on your home automatically.", {}, "identity", "en-IN"
    return None


def _finalize_turn(
    store: InMemoryKhidkiStore,
    household_id: str,
    user_utterance: str,
    payload: dict[str, Any],
    *,
    intent: str = "conversation",
) -> dict[str, Any]:
    """Persist chat turn in SQLite CHATLOG and attach msg_id cleanly."""
    rec = record_chat_turn(
        store,
        household_id,
        user_utterance=user_utterance,
        nami_reply=str(payload.get("reply_hindi") or ""),
        reply_lang=str(payload.get("reply_lang") or "en-IN"),
        checkin_id=payload.get("checkin_id"),
        intent=intent,
        assessment=payload.get("assessment"),
    )
    payload["msg_id"] = rec["msg_id"]
    payload["intent"] = intent
    return payload


def nami_converse(
    store: InMemoryKhidkiStore,
    household_id: str,
    utterance: str,
    *,
    checkin_id: str | None = None,
    reset_session: bool = False,
    parser_fn: Callable[..., dict[str, Any]] | None = None,
    web_search_fn: Callable[[str], str | None] | None = None,
) -> dict[str, Any]:
    """Natural multi-turn wake-word 'Nami' + RLHF + agentic tasks + DL safety check-in."""
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")

    woke_up, clean_text = _strip_wake_word(utterance)
    pk = f"NAMISESS#{household_id}"
    sess = store.get_item(pk, "ACTIVE")
    user_info = _get_user_info(store, household_id)
    user_name = user_info["name"]

    # Wake word alone -> always reply "Hello <Name>, how can I help you?"
    if woke_up and not clean_text:
        chk = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS"}, actor="nami_web_voice")
        sess = {
            "household_id": household_id,
            "checkin_id": chk["checkin_id"],
            "turns": [],
            "active": True,
            "awaiting_auto_checkin": False,
            "started_at": now_ist_iso(),
        }
        store.put_item(pk, "ACTIVE", sess)
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": chk["checkin_id"],
                "woke_up": True,
                "awaiting_response": True,
                "conversation_open": True,
                "reply_hindi": f"Hello {user_name}, how can I help you?",
                "reply_lang": "en-IN",
                "assessment": None,
                "escalation": None,
            },
            intent="wake_greeting",
        )

    if not clean_text:
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "reply_hindi": f"Hello {user_name}, how can I help you?",
                "reply_lang": "en-IN",
                "assessment": None,
                "escalation": None,
            },
            intent="wake_greeting",
        )

    # Voice-based RLHF teaching ("that was wrong, you should say ...")
    teach_m = re.match(
        r"^(?:(?:you\s+(?:were|are)\s+wrong|wrong\s+answer|that\s+was\s+wrong|teach\s+nami|correction)[,:\s-]*)?(?:you\s+should\s+(?:say|reply)|next\s+time\s+say|reply\s+with)\s+(.+)$",
        clean_text.strip(),
        flags=re.IGNORECASE,
    )
    if teach_m:
        taught = teach_m.group(1).strip(" \"'.,")
        hist = get_chat_history(store, household_id, limit=5)["items"]
        prev_msg = next((m for m in reversed(hist) if m.get("intent") != "rlhf_teach"), None)
        if prev_msg and taught:
            rl_res = submit_nami_feedback(
                store,
                household_id,
                {"msg_id": prev_msg["msg_id"], "reward": -1, "corrected_reply": taught},
            )
            return _finalize_turn(
                store,
                household_id,
                utterance,
                {
                    "channel": "WEB_VOICE_NAMI",
                    "household_id": household_id,
                    "checkin_id": (sess or {}).get("checkin_id"),
                    "woke_up": woke_up,
                    "awaiting_response": True,
                    "conversation_open": True,
                    "cleaned_utterance": clean_text,
                    "rl_stats": rl_res["rl_stats"],
                    "reply_hindi": f"Got it, {user_name}! I stored that correction in my RL memory so next time I'll reply properly.",
                    "reply_lang": "en-IN",
                    "assessment": None,
                    "escalation": None,
                },
                intent="rlhf_teach",
            )

    # Check explicit farewell
    low_clean = clean_text.lower()
    if any(fp in low_clean for fp in FAREWELL_PHRASES) and len(clean_text.split()) <= 5:
        end_nami_session(store, household_id, reason="user_farewell")
        f_mode = _detect_lang_mode(clean_text)
        f_msg = (
            f"ठीक है {user_name}, अपना ध्यान रखिए! कभी भी 'नामी' कहिए।"
            if f_mode == "hi-IN"
            else (f"Theek hai {user_name}, apna dhyan rakhiye! Kabhi bhi 'Nami' bol kar baat kar sakte hain." if f_mode == "hi-Latn" else f"Alright {user_name}, take care! Say 'Nami' anytime you need me.")
        )
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "woke_up": woke_up,
                "awaiting_response": False,
                "conversation_open": False,
                "reply_hindi": f_msg,
                "reply_lang": "hi-IN" if f_mode != "en-IN" else "en-IN",
                "assessment": None,
                "escalation": None,
            },
            intent="farewell",
        )

    # Handle agentic app/status tasks ("open dashboard", "ward status", "kya naam hai", "dashboard kholo", etc.)
    task_out = _execute_agentic_task(store, hh, clean_text, user_info)
    if task_out is not None:
        t_reply, ui_action, t_intent, t_lang = task_out
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": (sess or {}).get("checkin_id"),
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "cleaned_utterance": clean_text,
                "ui_action": ui_action,
                "reply_hindi": t_reply,
                "reply_lang": t_lang,
                "assessment": None,
                "escalation": None,
            },
            intent=t_intent,
        )

    # Handle voice scheduling intent ("Schedule a check in at 13:05" or "13 5" right after asking)
    awaiting_sched = bool(sess and sess.get("awaiting_schedule_time"))
    wants_sched = any(k in low_clean for k in ("schedule", "set check", "set a check", "change time", "check in at", "check-in at"))
    parsed_hhmm = _extract_schedule_hhmm(clean_text)
    if parsed_hhmm and (wants_sched or awaiting_sched or len(clean_text.split()) <= 3):
        update_checkin_schedule(store, household_id, parsed_hhmm)
        store.put_item(
            pk,
            "ACTIVE",
            {
                "household_id": household_id,
                "checkin_id": (sess or {}).get("checkin_id") or "",
                "turns": list((sess or {}).get("turns") or []),
                "active": True,
                "awaiting_auto_checkin": False,
                "awaiting_schedule_time": False,
                "updated_at": now_ist_iso(),
            },
        )
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": (sess or {}).get("checkin_id"),
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "new_checkin_time": parsed_hhmm,
                "cleaned_utterance": clean_text,
                "reply_hindi": f"Done, {user_name}! I've scheduled your daily auto check-in for {parsed_hhmm}.",
                "reply_lang": "en-IN",
                "assessment": None,
                "escalation": None,
            },
            intent="schedule_update",
        )
    if wants_sched and not parsed_hhmm:
        cid = checkin_id or (sess["checkin_id"] if sess and sess.get("checkin_id") else new_id("CHK"))
        store.put_item(
            pk,
            "ACTIVE",
            {
                "household_id": household_id,
                "checkin_id": cid,
                "turns": list((sess or {}).get("turns") or []),
                "active": True,
                "awaiting_auto_checkin": False,
                "awaiting_schedule_time": True,
                "updated_at": now_ist_iso(),
            },
        )
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": cid,
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "cleaned_utterance": clean_text,
                "reply_hindi": f"Sure, {user_name}! What time would you like me to schedule your daily check-in? For example, 13:05 or 22:00.",
                "reply_lang": "en-IN",
                "assessment": None,
                "escalation": None,
            },
            intent="schedule_prompt",
        )

    # Emergency First Aid guidance (verified non-prescriptive evacuation & ambulance protocol; drug queries stay blocked)
    fa_out = _emergency_first_aid_reply(clean_text, user_name, _detect_lang_mode(clean_text))
    if fa_out is not None:
        fa_msg, fa_lang = fa_out
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": (sess or {}).get("checkin_id"),
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "cleaned_utterance": clean_text,
                "reply_hindi": fa_msg,
                "reply_lang": fa_lang,
                "assessment": None,
                "escalation": None,
            },
            intent="emergency_first_aid",
        )

    # Check if continuing an active check-in session with a direct short answer ("Nahi", "No", etc.)
    in_auto = bool(sess and sess.get("awaiting_auto_checkin"))
    has_active_turns = bool(sess and sess.get("active") and sess.get("turns"))
    short_neg_answer = has_active_turns and _is_short_negative_reply(clean_text)

    # Strict per-user RLHF policy recall (non-safety / non-advice turns)
    if not _looks_like_safety_or_advice(clean_text) and not short_neg_answer:
        rl_hit = lookup_reinforced_policy(store, household_id, clean_text)
        if rl_hit is not None:
            return _finalize_turn(
                store,
                household_id,
                utterance,
                {
                    "channel": "WEB_VOICE_NAMI",
                    "household_id": household_id,
                    "checkin_id": (sess or {}).get("checkin_id"),
                    "woke_up": woke_up,
                    "awaiting_response": True,
                    "conversation_open": True,
                    "cleaned_utterance": clean_text,
                    "rlhf_applied": True,
                    "rlhf_lesson_id": rl_hit["lesson_id"],
                    "reply_hindi": rl_hit["taught_reply"],
                    "reply_lang": "hi-IN" if _has_devanagari(rl_hit["taught_reply"]) else "en-IN",
                    "assessment": None,
                    "escalation": None,
                },
                intent="rlhf_recalled",
            )

        casual_msg, casual_lang, casual_intent = _casual_reply(
            clean_text, user_info, in_auto_checkin=in_auto, web_search_fn=web_search_fn
        )
        cid = checkin_id or (sess["checkin_id"] if sess and sess.get("checkin_id") else None)
        if not cid:
            cid = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS"}, actor="nami_web_voice")["checkin_id"]
        store.put_item(
            pk,
            "ACTIVE",
            {
                "household_id": household_id,
                "checkin_id": cid,
                "turns": list((sess or {}).get("turns") or []),
                "active": True,
                "awaiting_auto_checkin": in_auto,
                "awaiting_schedule_time": False,
                "updated_at": now_ist_iso(),
            },
        )
        return _finalize_turn(
            store,
            household_id,
            utterance,
            {
                "channel": "WEB_VOICE_NAMI",
                "household_id": household_id,
                "checkin_id": cid,
                "woke_up": woke_up,
                "awaiting_response": True,
                "conversation_open": True,
                "cleaned_utterance": clean_text,
                "reply_hindi": casual_msg,
                "reply_lang": casual_lang,
                "assessment": None,
                "escalation": None,
            },
            intent=casual_intent,
        )

    # Continue active multi-turn session or start a fresh one
    turn_text = "कोई तकलीफ़ नहीं है" if short_neg_answer else clean_text
    if reset_session or woke_up or not sess or not sess.get("active"):
        cid = checkin_id or create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS"}, actor="nami_web_voice")["checkin_id"]
        turns = [turn_text]
    else:
        cid = checkin_id or sess["checkin_id"]
        turns = list(sess.get("turns") or []) + [turn_text]

    combined_text = " । ".join(turns)
    res = submit_checkin_response(
        store,
        cid,
        {"transcript": combined_text},
        parser_fn=parser_fn,
        actor="nami_web_voice",
        allow_multiturn_update=True,
    )
    asm = res["assessment"]
    ev = asm.get("evidence") or {}
    flags = ev.get("flags", [])
    turn_mode = _detect_lang_mode(clean_text)
    if short_neg_answer and sess:
        prior_text = " ".join(sess.get("turns") or [])
        turn_mode = _detect_lang_mode(prior_text) if prior_text else turn_mode
    reply_hi, keep_open = _build_nami_reply(asm["status"], flags, ev, lang_mode=turn_mode)

    # Duration calculator, ventilation check & exclusive adaptive counter-suggestions
    dur_res = _handle_counter_and_duration(store, household_id, clean_text, combined_text, ev, asm["status"], turn_mode)
    dur_meta: dict[str, Any] = {}
    if dur_res is not None:
        addon_msg, dur_meta = dur_res
        if dur_meta.get("adapted_option"):
            reply_hi = addon_msg
            keep_open = True
        elif asm["status"] != "URGENT_FOLLOWUP":
            reply_hi = f"{reply_hi} {addon_msg}".strip()
            keep_open = True

    store.put_item(
        pk,
        "ACTIVE",
        {
            "household_id": household_id,
            "checkin_id": cid,
            "turns": turns if keep_open else [],
            "active": keep_open,
            "awaiting_auto_checkin": False,
            "awaiting_schedule_time": False,
            "updated_at": now_ist_iso(),
        },
    )

    store.write_audit(
        actor="nami_web_voice",
        action="NAMI_CONVERSE",
        entity=cid,
        rule_ids=asm["matched_rule_ids"],
        detail={"household_id": household_id, "woke_up": woke_up, "turns": len(turns), "status": asm["status"]},
    )

    return _finalize_turn(
        store,
        household_id,
        utterance,
        {
            "channel": "WEB_VOICE_NAMI",
            "household_id": household_id,
            "checkin_id": cid,
            "woke_up": woke_up,
            "awaiting_response": keep_open,
            "conversation_open": keep_open,
            "cleaned_utterance": clean_text,
            "reply_hindi": reply_hi,
            "reply_lang": "hi-IN" if turn_mode != "en-IN" else "en-IN",
            "duration_ventilation": dur_meta or None,
            "assessment": asm,
            "escalation": res["escalation"],
        },
        intent="safety_checkin",
    )


def trigger_smart_checkin(
    store: InMemoryKhidkiStore,
    household_id: str,
    *,
    simulated_phone_transcript: str | None = None,
    no_answer: bool = False,
    ring_interactive: bool = False,
    now_epoch: float | None = None,
    parser_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Presence-aware check-in:
    - If user is ON the web app: pushes a live Nami wake-up prompt to the web UI.
    - If user is NOT on the web browser: dials user's registered mobile phone (Twilio/Webhook/Simulated).
    """
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")

    online = is_online(store, household_id, now_epoch=now_epoch)

    if online:
        chk = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS"}, actor="smart_scheduler")
        ev = enqueue_nami_event(
            store,
            household_id,
            prompt_hindi=NAMI_GREETING_HI,
            checkin_id=chk["checkin_id"],
            reason="scheduled_checkin_online",
        )
        store.put_item(
            f"NAMISESS#{household_id}",
            "ACTIVE",
            {"household_id": household_id, "checkin_id": chk["checkin_id"], "turns": [], "active": True, "started_at": now_ist_iso()},
        )
        store.write_audit(
            actor="smart_scheduler",
            action="TRIGGER_NAMI_WEB_CHECKIN",
            entity=chk["checkin_id"],
            detail={"household_id": household_id, "online": True},
        )
        return {
            "mode": "WEB_APP_NAMI",
            "simulated_pstn": False,
            "household_id": household_id,
            "online_in_webapp": True,
            "checkin_id": chk["checkin_id"],
            "nami_event": ev,
        }

    if not hh["consent"].get("call", False):
        store.write_audit(
            actor="smart_scheduler",
            action="OUTBOUND_CALL_SKIPPED_OPTOUT",
            entity=f"HOUSEHOLD#{household_id}",
            detail={"household_id": household_id},
        )
        return {
            "mode": "SKIPPED_OPTOUT",
            "simulated_pstn": True,
            "household_id": household_id,
            "online_in_webapp": False,
        }

    chk = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS"}, actor="outbound_telephony")
    cid = chk["checkin_id"]
    call_id = new_id("CALL")
    to_e164 = get_mobile_target(store, household_id)
    dispatch_info = place_outbound_mobile_call(
        to_e164=to_e164,
        household_id=household_id,
        checkin_id=cid,
        call_id=call_id,
        prompt_hindi=NAMI_GREETING_HI,
    )

    transcript_txt = (simulated_phone_transcript or "").strip()
    assessment = None
    esc = None

    if ring_interactive:
        call_outcome = "RINGING"
    elif no_answer or not transcript_txt:
        for _ in range(3):
            record_failed_attempt(store, cid, actor="outbound_telephony")
        assessment, esc = evaluate_and_persist(
            store,
            household=hh,
            checkin_id=cid,
            raw_parsed=_failed_parsed(household_id, transcript="", flags=["no_response"]),
            actor="outbound_telephony",
        )
        call_outcome = "NO_ANSWER"
    else:
        res = submit_checkin_response(
            store,
            cid,
            {"transcript": transcript_txt},
            parser_fn=parser_fn,
            actor="outbound_telephony",
        )
        assessment = res["assessment"]
        esc = res["escalation"]
        call_outcome = "COMPLETED"

    call_log = {
        "call_id": call_id,
        "household_id": household_id,
        "checkin_id": cid,
        "phone_masked": hh["phone_masked"],
        "provider": dispatch_info.get("provider", "simulated_mobile"),
        "channel": "OUTBOUND_MOBILE_CALL",
        "simulated": bool(dispatch_info.get("simulated", True)),
        "outcome": call_outcome,
        "prompt_hindi": NAMI_GREETING_HI,
        "script_prompts": [pid for pid, _ in SCRIPT_PROMPTS],
        "transcript": transcript_txt,
        "assessment_status": assessment["status"] if assessment else "PENDING_ANSWER",
        "created_at": now_ist_iso(),
    }
    store.put_item(f"CALL#{call_id}", "META", call_log)
    store.write_audit(
        actor="outbound_telephony",
        action="OUTBOUND_MOBILE_CALL",
        entity=call_id,
        rule_ids=assessment["matched_rule_ids"] if assessment else [],
        detail={
            "household_id": household_id,
            "outcome": call_outcome,
            "provider": call_log["provider"],
            "simulated": call_log["simulated"],
        },
    )

    return {
        "mode": "OUTBOUND_CALL",
        "simulated_pstn": call_log["simulated"],
        "household_id": household_id,
        "online_in_webapp": False,
        "checkin_id": cid,
        "call": call_log,
        "assessment": assessment,
        "escalation": esc,
    }


def _send_user_escalation_alert(store: InMemoryKhidkiStore, household_id: str, checkin_id: str, user_name: str, missed_attempts: int) -> dict[str, Any]:
    """Notify user's phone that Nami is contacting family/neighbors/emergency unless user confirms OK via tap/deep link."""
    confirm_tok = secrets.token_urlsafe(12)
    confirm_url = f"/api/v1/checkin-flow/confirm-ok?token={confirm_tok}"
    msg = (
        f"Alert for {user_name}: You missed {missed_attempts} check-in calls, so Nami is now contacting your family members, "
        f"neighbors & emergency contacts. If you think you are okay, tap Confirm ({confirm_url}) to stop all calls."
    )
    store.put_item(
        f"CONFIRMTOK#{confirm_tok}",
        "META",
        {"token": confirm_tok, "household_id": household_id, "checkin_id": checkin_id, "created_at": now_ist_iso()},
    )
    rec = {
        "notification_id": new_id("NTF"),
        "household_id": household_id,
        "checkin_id": checkin_id,
        "recipient_role": "user",
        "channel": "phone_escalation_alert",
        "status": "SENT_USER_CONFIRM_PROMPT",
        "confirmed_ok": False,
        "confirm_token": confirm_tok,
        "confirm_url": confirm_url,
        "message_text": msg,
        "created_at": now_ist_iso(),
    }
    store.put_item(f"NOTIF#USERESC#{checkin_id}", "META", rec)
    enqueue_nami_event(store, household_id, prompt_hindi=msg, checkin_id=checkin_id, reason="user_escalation_alert")
    store.write_audit(actor="outbound_telephony", action="USER_ESCALATION_ALERT", entity=checkin_id, detail={"household_id": household_id, "missed_attempts": missed_attempts})
    return rec


def _build_contact_ladder(store: InMemoryKhidkiStore, household_id: str) -> list[dict[str, Any]]:
    """Build 3-step external contact ladder: Family Members -> Neighbors -> Emergency Contacts."""
    ladder: list[dict[str, Any]] = []
    for fm in get_family_targets(store, household_id):
        ladder.append({**fm, "tier": "FAMILY_MEMBER"})
    for nb in get_neighbor_targets(store, household_id):
        ladder.append({**nb, "tier": "NEIGHBOR"})
    for ec in get_emergency_targets(store, household_id):
        ladder.append({**ec, "tier": "EMERGENCY_CONTACT"})
    return ladder


def _place_ladder_contact_call(
    store: InMemoryKhidkiStore,
    *,
    household_id: str,
    checkin_id: str,
    missed_attempts: int,
    ladder_index: int = 0,
) -> dict[str, Any] | None:
    """Dial next reachable contact in Family -> Neighbor -> Emergency ladder."""
    user_info = _get_user_info(store, household_id)
    ladder = _build_contact_ladder(store, household_id)
    if ladder_index >= len(ladder):
        return None
    target = ladder[ladder_index]
    tier = target["tier"]
    prefix = "ECALL" if tier == "EMERGENCY_CONTACT" else ("NCALL" if tier == "NEIGHBOR" else "FCALL")
    c_id = new_id(prefix)
    loc = user_info.get("location") or "their registered residence"
    prompt = (
        f"{tier.replace('_', ' ').title()} alert from Nami: {user_info['name']} at {loc} did not respond on the web app "
        f"and missed {missed_attempts} check-in phone calls. Please check on {user_info['name']} immediately and confirm if they are okay."
    )
    disp = place_outbound_mobile_call(
        to_e164=target.get("e164", ""),
        household_id=household_id,
        checkin_id=checkin_id,
        call_id=c_id,
        prompt_hindi=prompt,
    )
    c_log = {
        "call_id": c_id,
        "household_id": household_id,
        "checkin_id": checkin_id,
        "call_type": tier,
        "ladder_index": ladder_index,
        "missed_user_attempts": missed_attempts,
        "contact_name": target["name"],
        "contact_relation": target.get("relation", tier.lower()),
        "phone_masked": target["phone_masked"],
        "provider": disp.get("provider", "simulated_mobile"),
        "channel": f"{tier}_CALL",
        "simulated": bool(disp.get("simulated", True)),
        "attempt": 1,
        "max_attempts": 1,
        "outcome": "RINGING",
        "prompt_hindi": prompt,
        "transcript": "",
        "assessment_status": f"{tier}_ALERTED",
        "created_at": now_ist_iso(),
    }
    store.put_item(f"CALL#{c_id}", "META", c_log)
    store.write_audit(
        actor="outbound_telephony",
        action=f"{tier}_CALL",
        entity=c_id,
        detail={"household_id": household_id, "contact_name": target["name"], "ladder_index": ladder_index},
    )
    return c_log


def confirm_user_okay(store: InMemoryKhidkiStore, household_id: str | None = None, *, checkin_id: str | None = None, token: str | None = None) -> dict[str, Any]:
    """User confirms they are safe from escalation alert (via app or deep-link token) -> cancels all ringing calls and rests Nami."""
    if token:
        trec = store.get_item(f"CONFIRMTOK#{token}", "META")
        if trec is None:
            raise ApiError(404, "not_found", "Confirmation link is invalid or expired.")
        household_id = household_id or trec["household_id"]
        checkin_id = checkin_id or trec.get("checkin_id")
    if not household_id:
        raise ApiError(400, "validation_error", "household_id or valid token is required.")
    user_info = _get_user_info(store, household_id)
    cancelled = 0
    for rec in store.query_prefix("CALL#", sk_exact="META"):
        if rec.get("household_id") == household_id and rec.get("outcome") == "RINGING":
            rec["outcome"] = "CANCELLED_USER_CONFIRMED"
            rec["assessment_status"] = "USER_CONFIRMED_OK"
            store.put_item(rec["PK"], "META", rec)
            cancelled += 1

    if checkin_id:
        ntf = store.get_item(f"NOTIF#USERESC#{checkin_id}", "META")
        if ntf:
            ntf["confirmed_ok"] = True
            ntf["status"] = "CONFIRMED_OK"
            store.put_item(ntf["PK"], ntf["SK"], ntf)

    end_nami_session(store, household_id, reason="user_confirmed_ok")
    msg = f"Thank you for confirming you are okay, {user_info['name']}. Nami has stopped calling all other contacts and will rest cleanly."
    store.write_audit(actor="user_confirm_ok", action="USER_CONFIRMED_OK_STOP_CALLS", entity=household_id, detail={"cancelled_calls": cancelled})
    return {"ok": True, "status": "RESTING", "household_id": household_id, "cancelled_calls": cancelled, "message": msg}


def delegate_checkin_to_family(store: InMemoryKhidkiStore, household_id: str, *, member_name: str | None = None) -> dict[str, Any]:
    """Let Nami check in with another household member on behalf of the primary user."""
    user_info = _get_user_info(store, household_id)
    family = get_family_targets(store, household_id)
    if not family:
        raise ApiError(404, "not_found", "No family member phone numbers saved for this household.")
    target = family[0]
    if member_name:
        for fm in family:
            if member_name.lower() in fm["name"].lower():
                target = fm
                break
    cid = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS", "max_attempts": 3}, actor="family_delegate")["checkin_id"]
    call_id = new_id("DCALL")
    cnt = user_info.get("household_members_count", 1)
    prompt = (
        f"Hi {target['name']}, this is Nami checking on behalf of {user_info['name']}. "
        f"Are all {cnt} family members present at home, what is going on, and is any angithi or heater running indoors?"
    )
    disp = place_outbound_mobile_call(to_e164=target.get("e164", ""), household_id=household_id, checkin_id=cid, call_id=call_id, prompt_hindi=prompt)
    c_log = {
        "call_id": call_id,
        "household_id": household_id,
        "checkin_id": cid,
        "call_type": "FAMILY_DELEGATE",
        "contact_name": target["name"],
        "phone_masked": target["phone_masked"],
        "provider": disp.get("provider", "simulated_mobile"),
        "channel": "FAMILY_DELEGATE_CALL",
        "simulated": bool(disp.get("simulated", True)),
        "outcome": "RINGING",
        "prompt_hindi": prompt,
        "created_at": now_ist_iso(),
    }
    store.put_item(f"CALL#{call_id}", "META", c_log)
    return {"ok": True, "checkin_id": cid, "call": c_log}


def trigger_auto_checkin(
    store: InMemoryKhidkiStore,
    household_id: str,
    *,
    max_attempts: int = 3,
    force: bool = True,
    slot_type: str = "night",
    slot_hhmm: str | None = None,
) -> dict[str, Any]:
    """Scheduled auto check-in: Nami greets user & checks headcount/activity, starting 30s web wait."""
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")
    user_info = _get_user_info(store, household_id)
    name = user_info["name"]

    acc = _account_by_household(store, household_id)
    if not force and acc:
        slots_done = dict(acc.get("last_auto_checkin_slots") or {})
        if slot_hhmm and slots_done.get(slot_hhmm) == today_ist():
            return {"triggered": False, "reason": "already_checked_in_slot_today"}

    chk = create_checkin(store, {"household_id": household_id, "state": "IN_PROGRESS", "max_attempts": max_attempts}, actor="auto_scheduler")
    cnt = user_info.get("household_members_count", 1)
    mems = ", ".join(m["name"] for m in (user_info.get("household_members") or [])) or name
    headcount_q = f" Are all {cnt} family members ({mems}) present at home right now?" if slot_type in ("morning", "night") else ""
    prompt = f"Hi {name}, what is going on and what are you doing?{headcount_q} What are you burning/using to heat the room and for how long?"
    ev = enqueue_nami_event(store, household_id, prompt_hindi=prompt, checkin_id=chk["checkin_id"], reason="scheduled_auto_checkin")
    store.put_item(
        f"NAMISESS#{household_id}",
        "ACTIVE",
        {
            "household_id": household_id,
            "checkin_id": chk["checkin_id"],
            "turns": [],
            "active": True,
            "awaiting_auto_checkin": True,
            "slot_type": slot_type,
            "started_at": now_ist_iso(),
        },
    )
    if acc:
        acc["last_auto_checkin_date"] = today_ist()
        if slot_hhmm:
            slots_done = dict(acc.get("last_auto_checkin_slots") or {})
            slots_done[slot_hhmm] = today_ist()
            acc["last_auto_checkin_slots"] = slots_done
        store.put_item(f"ACCOUNT#{acc['username']}", "META", acc)
    store.write_audit(actor="auto_scheduler", action="AUTO_CHECKIN_TRIGGERED", entity=chk["checkin_id"], detail={"household_id": household_id, "slot_type": slot_type})
    return {
        "triggered": True,
        "mode": "AUTO_CHECKIN_WEB",
        "slot_type": slot_type,
        "household_id": household_id,
        "checkin_id": chk["checkin_id"],
        "prompt": prompt,
        "reply_lang": "en-IN",
        "web_timeout_sec": 30,
        "max_phone_attempts": max_attempts,
        "nami_event": ev,
    }


def check_due_auto_checkin(store: InMemoryKhidkiStore, household_id: str, *, now_hhmm: str | None = None) -> dict[str, Any]:
    """Check whether any configured check-in slot (morning/night mandatory + optional extra) is due."""
    acc = _account_by_household(store, household_id)
    if acc is None or not acc.get("onboarding_completed"):
        return {"due": False, "triggered": False}
    cur_hm = now_hhmm or dt.datetime.now(IST).strftime("%H:%M")
    morn = str(acc.get("morning_checkin_time") or "08:00")
    night = str(acc.get("checkin_time_local") or "22:00")
    slots = list(acc.get("checkin_times_local") or [morn, "14:00", night])
    wx = has_active_cold_wave(store)
    if wx.get("severe") and "00:30" not in slots:
        slots = sorted(slots + ["00:30"])
    slots_done = dict(acc.get("last_auto_checkin_slots") or {})
    if cur_hm not in slots or slots_done.get(cur_hm) == today_ist():
        return {"due": False, "triggered": False, "current_hhmm": cur_hm, "scheduled_slots": slots, "cold_wave_active": bool(wx.get("severe"))}
    s_type = "morning" if cur_hm == morn else ("night" if cur_hm == night else "custom")
    res = trigger_auto_checkin(store, household_id, force=False, slot_type=s_type, slot_hhmm=cur_hm)
    res["due"] = True
    res["cold_wave_active"] = bool(wx.get("severe"))
    return res


def escalate_web_timeout_to_phone(
    store: InMemoryKhidkiStore,
    household_id: str,
    checkin_id: str,
    *,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Called when user didn't reply within 30s on web app -> places User Check-in Call Attempt 1 of N."""
    hh = store.get_item(f"HOUSEHOLD#{household_id}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {household_id!r} not found.")
    chk = _find_checkin(store, checkin_id)
    if chk.get("state") in ("COMPLETED", "NO_RESPONSE"):
        return {"escalated": False, "reason": f"Check-in already {chk.get('state')}"}

    user_info = _get_user_info(store, household_id)
    end_nami_session(store, household_id, reason="web_30s_timeout_to_phone")
    call_id = new_id("CALL")
    mems = [m["name"] for m in (user_info.get("household_members") or []) if m.get("name")]
    family_hint = f" Is everyone ({', '.join(mems)}) at {user_info['location']} safe?" if mems and user_info.get("location") else ""
    prompt = (
        f"Hello {user_info['name']}, this is Nami calling because you didn't respond within 30 seconds on the app. "
        f"Are you okay, and are you using any angithi or heater indoors tonight?{family_hint}"
    )
    to_e164 = get_mobile_target(store, household_id)
    disp = place_outbound_mobile_call(
        to_e164=to_e164,
        household_id=household_id,
        checkin_id=checkin_id,
        call_id=call_id,
        prompt_hindi=prompt,
    )
    call_log = {
        "call_id": call_id,
        "household_id": household_id,
        "checkin_id": checkin_id,
        "call_type": "USER_CHECKIN",
        "attempt": 1,
        "max_attempts": max_attempts,
        "phone_masked": hh["phone_masked"],
        "provider": disp.get("provider", "simulated_mobile"),
        "channel": "OUTBOUND_MOBILE_CALL",
        "simulated": bool(disp.get("simulated", True)),
        "outcome": "RINGING",
        "prompt_hindi": prompt,
        "transcript": "",
        "assessment_status": "PENDING_ANSWER",
        "created_at": now_ist_iso(),
    }
    store.put_item(f"CALL#{call_id}", "META", call_log)
    store.write_audit(actor="auto_scheduler", action="WEB_30S_TIMEOUT_PHONE_CALL", entity=call_id, detail={"household_id": household_id, "checkin_id": checkin_id, "attempt": 1})
    return {"escalated": True, "call": call_log}


def answer_mobile_call(
    store: InMemoryKhidkiStore,
    call_id: str,
    *,
    transcript: str = "",
    no_answer: bool = False,
    parser_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Complete a RINGING call; retries user calls up to max_attempts (3-4), then calls Emergency Contact."""
    pk = f"CALL#{call_id}"
    call_log = store.get_item(pk, "META")
    if call_log is None:
        raise ApiError(404, "not_found", f"Call {call_id!r} not found.")
    if call_log.get("outcome") != "RINGING":
        raise ApiError(409, "conflict", f"Call {call_id!r} is already {call_log.get('outcome')}.")

    hid = call_log["household_id"]
    cid = call_log["checkin_id"]
    call_type = call_log.get("call_type", "USER_CHECKIN")
    attempt = int(call_log.get("attempt") or 1)
    max_attempts = int(call_log.get("max_attempts") or 3)

    hh = store.get_item(f"HOUSEHOLD#{hid}", "META")
    if hh is None:
        raise ApiError(404, "not_found", f"Household {hid!r} not found.")

    txt = (transcript or "").strip()

    # Handle Family -> Neighbor -> Emergency Contact Ladder & Delegate calls answering/no-answer
    if call_type in ("FAMILY_MEMBER", "NEIGHBOR", "EMERGENCY_CONTACT", "FAMILY_DELEGATE"):
        call_log["transcript"] = txt or ("No answer" if no_answer else f"Confirmed check on resident by {call_type}")
        call_log["outcome"] = "NO_ANSWER" if no_answer else f"ACKNOWLEDGED_{call_type}"
        store.put_item(pk, "META", call_log)
        store.write_audit(actor=call_type.lower(), action=f"{call_type}_CALL_RESPONSE", entity=call_id, detail={"outcome": call_log["outcome"], "transcript": call_log["transcript"]})

        if no_answer and call_type in ("FAMILY_MEMBER", "NEIGHBOR"):
            next_idx = int(call_log.get("ladder_index", 0)) + 1
            missed_u = int(call_log.get("missed_user_attempts", 3))
            nxt = _place_ladder_contact_call(store, household_id=hid, checkin_id=cid, missed_attempts=missed_u, ladder_index=next_idx)
            return {
                "call": {k: v for k, v in call_log.items() if k not in ("PK", "SK")},
                "reply_hindi": (
                    f"No answer from {call_log.get('contact_name')}. Now calling {nxt['contact_name']} ({nxt['call_type'].lower().replace('_', ' ')})."
                    if nxt
                    else "All family, neighbor, and emergency contacts exhausted."
                ),
                "next_call": nxt,
                "escalation_call": nxt,
                "emergency_call": nxt if (nxt and nxt["call_type"] == "EMERGENCY_CONTACT") else None,
                "assessment": None,
                "escalation": None,
            }

        return {
            "call": {k: v for k, v in call_log.items() if k not in ("PK", "SK")},
            "reply_hindi": f"Thank you for checking on {hh.get('display_name', hid)}. Status updated.",
            "next_call": None,
            "escalation_call": None,
            "emergency_call": None,
            "assessment": None,
            "escalation": None,
        }

    next_call = None
    emergency_call = None
    assessment = None
    esc = None

    if no_answer or not txt:
        # Retry step up to max_attempts (default 3 missed user calls -> then Emergency Contact!)
        if attempt < max_attempts:
            rec_chk = record_failed_attempt(store, cid, actor="outbound_telephony")
            call_log["outcome"] = "MISSED_RETRYING"
            call_log["assessment_status"] = f"ATTEMPT_{rec_chk['attempts']}_MISSED"
            store.put_item(pk, "META", call_log)

            next_id = new_id("CALL")
            user_info = _get_user_info(store, hid)
            next_attempt = attempt + 1
            prompt = (
                f"Hello {user_info['name']}, Nami retry call attempt {next_attempt} of {max_attempts}. "
                f"Please confirm you are okay and tell us about indoor heating."
            )
            to_e164 = get_mobile_target(store, hid)
            disp = place_outbound_mobile_call(
                to_e164=to_e164,
                household_id=hid,
                checkin_id=cid,
                call_id=next_id,
                prompt_hindi=prompt,
            )
            next_call = {
                "call_id": next_id,
                "household_id": hid,
                "checkin_id": cid,
                "call_type": "USER_CHECKIN",
                "attempt": next_attempt,
                "max_attempts": max_attempts,
                "phone_masked": hh["phone_masked"],
                "provider": disp.get("provider", "simulated_mobile"),
                "channel": "OUTBOUND_MOBILE_CALL",
                "simulated": bool(disp.get("simulated", True)),
                "outcome": "RINGING",
                "prompt_hindi": prompt,
                "transcript": "",
                "assessment_status": "PENDING_ANSWER",
                "created_at": now_ist_iso(),
            }
            store.put_item(f"CALL#{next_id}", "META", next_call)
            return {
                "call": {k: v for k, v in call_log.items() if k not in ("PK", "SK")},
                "next_call": next_call,
                "emergency_call": None,
                "reply_hindi": f"Missed attempt {attempt}. Calling again (attempt {next_attempt} of {max_attempts}).",
                "assessment": None,
                "escalation": None,
            }

        # Reached max missed calls (3 or 4 missed)! Transition to NO_RESPONSE/UNREACHABLE + dial Emergency Contact
        chk_cur = _find_checkin(store, cid)
        if chk_cur.get("state") not in ("COMPLETED", "NO_RESPONSE"):
            record_failed_attempt(store, cid, actor="outbound_telephony")
            # Ensure terminal NO_RESPONSE if max_attempts differed from check-in max_attempts
            chk_after = _find_checkin(store, cid)
            if chk_after.get("state") != "NO_RESPONSE":
                chk_after["state"] = "NO_RESPONSE"
                chk_after["ended_at"] = now_ist_iso()
                store.put_item(chk_after["PK"], chk_after["SK"], chk_after)
        assessment, esc = evaluate_and_persist(
            store,
            household=hh,
            checkin_id=cid,
            raw_parsed=_failed_parsed(hid, transcript="", flags=["no_response"]),
            actor="outbound_telephony",
        )
        call_log["outcome"] = "NO_ANSWER"
        call_log["transcript"] = txt
        call_log["assessment_status"] = assessment["status"]
        store.put_item(pk, "META", call_log)
        user_info = _get_user_info(store, hid)
        user_alert = _send_user_escalation_alert(store, hid, cid, user_info["name"], attempt)
        first_ladder = _place_ladder_contact_call(store, household_id=hid, checkin_id=cid, missed_attempts=attempt, ladder_index=0)
        emergency_call = first_ladder if (first_ladder and first_ladder["call_type"] == "EMERGENCY_CONTACT") else None
        reply_hi = (
            f"User missed {attempt} check-in calls. Sent user phone alert & calling {first_ladder['contact_name']} ({first_ladder['call_type'].lower().replace('_', ' ')})."
            if first_ladder
            else f"User missed {attempt} check-in calls; marked UNREACHABLE."
        )
        return {
            "call": {k: v for k, v in call_log.items() if k not in ("PK", "SK")},
            "next_call": first_ladder,
            "escalation_call": first_ladder,
            "emergency_call": emergency_call,
            "user_alert_notification": user_alert,
            "reply_hindi": reply_hi,
            "assessment": assessment,
            "escalation": esc,
        }

    # User answered with spoken/typed transcript -> evaluate cleanly
    res = submit_checkin_response(
        store,
        cid,
        {"transcript": txt},
        parser_fn=parser_fn,
        actor="outbound_telephony",
    )
    assessment = res["assessment"]
    esc = res["escalation"]
    call_log["outcome"] = "COMPLETED"
    call_log["transcript"] = txt
    call_log["assessment_status"] = assessment["status"]
    store.put_item(pk, "META", call_log)
    ev = assessment.get("evidence") or {}
    reply_hi, _ = _build_nami_reply(assessment["status"], ev.get("flags", []), ev)
    return {
        "call": {k: v for k, v in call_log.items() if k not in ("PK", "SK")},
        "next_call": None,
        "emergency_call": None,
        "reply_hindi": reply_hi,
        "assessment": assessment,
        "escalation": esc,
    }


def list_calls(store: InMemoryKhidkiStore, *, outcome: str | None = None) -> dict[str, Any]:
    rows = store.query_prefix("CALL#", sk_exact="META")
    items = [{k: v for k, v in r.items() if k not in ("PK", "SK")} for r in rows]
    if outcome:
        items = [i for i in items if i.get("outcome") == outcome]
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return {"items": items, "count": len(items)}
