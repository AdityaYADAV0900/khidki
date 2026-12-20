# -*- coding: utf-8 -*-
"""Dual-Lane Conversational Intelligence for Nami (`ai/` layer).

Strict Architectural Separation:
1. Safety Intelligence Lane (`KhidkiPipeline` + deterministic `khidki_rules`):
   - Exclusively owns structured fact extraction (`combustion_source`, `indoor_use`,
     `ventilation_reported`, `occupants_at_risk`, `symptoms_reported`), `evidence_spans`,
     and deterministic triage status (`assessment`).
2. Conversational Intelligence Lane (`DialogueManager`):
   - Tracks per-household `DialogueState`, detects language (`hi_Deva`, `hi_Latn`, `en`),
     routes intents via `NamiIntentModel`, asks targeted follow-ups for missing safety fields,
     classifies unknown queries (safe knowledge vs web-search eligible vs honest uncertainty),
     and optionally calls a constrained Bedrock conversational adapter.
   - NEVER overrides deterministic triage status, never invents sensor readings, and never
     unblocks unsupported medical/dosage requests.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Callable

from khidki_rules.blocker import block_advice
from .intent_model import NamiIntentModel
from .knowledge_rag import SafetyKnowledgeRAG
from .pipeline import KhidkiPipeline, PIPELINE_PRESETS

MEDICAL_OR_TREATMENT_CUES = (
    "tablet", "pill", "medicine", "dawai", "dava", "syrup", "dose", "dosage",
    "lemon water", "nimbu", "home remedy", "gharelu", "ilaaj", "ilaj",
    "दवाई", "दवा", "गोली", "नींबू", "घरेलू", "इलाज", "नुस्खा",
)
UNINTELLIGIBLE_TOKENS = ("...", "uhh", "umm", "hmm", "asdf", "???", "blah")

FOLLOWUP_PROMPTS: dict[str, dict[str, str]] = {
    "combustion_source": {
        "hi_Deva": "आज घर में गर्मी के लिए क्या इस्तेमाल कर रहे हैं — रॉड हीटर, इलेक्ट्रिक ब्लोअर, चारकोल/कोयला, या लकड़ी?",
        "hi_Latn": "Achha, ghar mein kaunsa heater ya aag use kar rahe hain — electric blower, rod heater, ya koyla ya lakdi?",
        "en": "Which heating method are you using right now — an electric blower, rod heater, charcoal, or wood burning?",
    },
    "indoor_use": {
        "hi_Deva": "क्या यह कमरे के अंदर जल रहा है या बाहर आँगन/खुली जगह में?",
        "hi_Latn": "Kya yeh kamre ke andar jal raha hai ya bahar khuli hawa mein?",
        "en": "Is that burning inside the room or outdoors in open air?",
    },
    "ventilation_reported": {
        "hi_Deva": "कमरे की खिड़की या दरवाज़ा अभी खुला है या बंद, और यह कितनी देर से चल रहा है?",
        "hi_Latn": "Kamre ki khidki ya darwaza abhi khula hai ya band, aur yeh kitni der se chal raha hai?",
        "en": "Is the room's window or door open or closed right now, and how long has it been running?",
    },
    "symptoms_reported": {
        "hi_Deva": "क्या घर में किसी को सिरदर्द, चक्कर, उल्टी, घबराहट या साँस लेने में दिक्कत महसूस हो रही है?",
        "hi_Latn": "Kya ghar mein kisi ko sar dard, chakkar, ulti, ghabrahat ya saans lene mein dikkat lag rahi hai?",
        "en": "Is anyone experiencing headache, dizziness, nausea, or difficulty breathing?",
    },
}

FAREWELL_CUES = ("bye", "goodbye", "band karo", "stop chat", "ok bye", "बाय", "अलविदा", "बस इतना ही")
SEARCH_QUESTION_STARTERS = ("what ", "who ", "when ", "where ", "why ", "how ", "explain", "kya ", "kaun ", "kab ", "kaise ", "kyun ", "क्या ", "कौन ", "कब ", "कैसे ")


UNSUPPORTED_LATIN_MARKERS = (
    "bonjour", "comment", "allez", "froid", "soir", "hola", "como", "estas",
    "ich", "bin", "mude", "müde", "schlafen", "danke", "merci", "grazie",
)


def detect_language_style(text: str) -> str:
    """Detect script/language register (`hi_Deva`, `hi_Latn`, `en`) or `unsupported_language`."""
    txt = unicodedata.normalize("NFC", text or "").strip()
    # Non-Devanagari Indic scripts (e.g., Bengali U+0980..09FF, Tamil U+0B80..0BFF)
    if re.search(r"[\u0980-\u0DFF]", txt):
        return "unsupported_language"
    # Devanagari letters excluding shared Danda punctuation (U+0964..U+0965)
    if re.search(r"[\u0904-\u0963\u0966-\u097F]", txt):
        return "hi_Deva"
    low = txt.lower()
    if any(ch in low for ch in ("¿", "¡", "ç", "ü", "é", "à", "ñ")) or (
        set(re.findall(r"[a-züéàçñ]+", low)) & set(UNSUPPORTED_LATIN_MARKERS)
    ):
        return "unsupported_language"
    hinglish_markers = (
        "kya", "hai", "hain", "kamre", "ghar", "aaj", "koyla", "koila", "lakdi",
        "nahi", "theek", "dikkat", "chakkar", "sardi", "thand", "naam", "khidki",
        "darwaza", "chala", "jal", "abhi", "mein", "bhi", "mera", "aap",
    )
    words = set(re.findall(r"[a-z]+", low))
    if words & set(hinglish_markers):
        return "hi_Latn"
    return "en"


def _looks_unclear_or_gibberish(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low or len(re.sub(r"[^a-zA-Z0-9\u0900-\u097F]", "", low)) < 2:
        return True
    if any(tok == low for tok in UNINTELLIGIBLE_TOKENS):
        return True
    words = re.findall(r"[a-zA-Z\u0900-\u097F]+", low)
    if len(words) == 1 and len(words[0]) >= 5 and re.fullmatch(r"[bcdfghjklmnpqrstvwxyz]+", words[0]):
        return True
    # Multi-word ASCII keyboard mashing (tokens dominated by consonants or >= 4 consecutive consonants)
    if words and all(re.fullmatch(r"[a-z]+", w) for w in words):
        bad_toks = sum(
            1 for w in words
            if len(w) >= 4 and (
                re.search(r"[bcdfghjklmnpqrstvwxyz]{5,}", w)
                or (sum(1 for ch in w if ch in "aeiouy") / len(w)) < 0.22
            )
        )
        if bad_toks >= max(1, (len(words) + 1) // 2) and not any(w in ("hindi", "english", "hinglish", "strength", "strengths") for w in words):
            return True
    return False


@dataclass
class DialogueState:
    household_id: str
    language_style: str = "hi_Latn"
    topic: str = "greeting"
    previous_user_turn: str = ""
    previous_reply: str = ""
    pending_question: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    clarification_attempts: int = 0
    session_active: bool = True
    turns: list[dict[str, str]] = field(default_factory=list)


class DialogueManager:
    """Dual-lane Nami conversational manager backed by deterministic safety pipeline."""

    def __init__(
        self,
        *,
        safety_pipeline: KhidkiPipeline | None = None,
        intent_model: NamiIntentModel | None = None,
        knowledge_rag: SafetyKnowledgeRAG | None = None,
        bedrock_converse_fn: Callable[[str, dict[str, Any]], str] | None = None,
        web_search_fn: Callable[[str], dict[str, Any] | None] | None = None,
    ) -> None:
        self.safety_pipeline = safety_pipeline or KhidkiPipeline(PIPELINE_PRESETS["F_trained_hybrid_rag_star"])
        self.intent_model = intent_model if intent_model is not None else NamiIntentModel.load()
        self.knowledge_rag = knowledge_rag or SafetyKnowledgeRAG()
        self.bedrock_converse_fn = bedrock_converse_fn
        self.web_search_fn = web_search_fn
        self._sessions: dict[str, DialogueState] = {}

    def get_state(self, household_id: str) -> DialogueState:
        hid = str(household_id or "UNKNOWN")
        if hid not in self._sessions:
            self._sessions[hid] = DialogueState(household_id=hid)
        return self._sessions[hid]

    def reset_session(self, household_id: str) -> None:
        self._sessions.pop(str(household_id or "UNKNOWN"), None)

    def _compute_missing_fields(self, parsed: dict[str, Any]) -> list[str]:
        missing: list[str] = []
        src = parsed.get("combustion_source", "unknown")
        if src == "unknown":
            missing.append("combustion_source")
        elif src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion"):
            if parsed.get("indoor_use") is None:
                missing.append("indoor_use")
        if parsed.get("ventilation_reported", "unknown") == "unknown" and src != "none":
            missing.append("ventilation_reported")
        if parsed.get("symptoms_reported") is None:
            missing.append("symptoms_reported")
        return missing

    def _classify_intent(self, text: str) -> tuple[str, float]:
        if self.intent_model is None:
            return "general_chat", 0.5
        label, prob, _ = self.intent_model.predict(text)
        return label, float(prob)

    def _localized(self, lang: str, hi_deva: str, hi_latn: str, en: str) -> str:
        return {"hi_Deva": hi_deva, "hi_Latn": hi_latn}.get(lang, en)

    def _safety_followup_reply(self, lang: str, safety_out: dict[str, Any], missing: list[str]) -> tuple[str, str | None]:
        assessment = safety_out["assessment"]
        parsed = safety_out["parsed"]
        status = assessment["status"]

        if status == "URGENT_FOLLOWUP":
            urgent_msg = self._localized(
                lang,
                "यह गंभीर CO या जलने का जोखिम हो सकता है। कृपया अभी कमरा छोड़कर खुली साफ़ हवा में बाहर निकलें और तुरंत 112 या 108 पर कॉल करें।",
                "Yeh gambhir CO ya aag ka risk ho sakta hai. Kripya turant kamre se khuli taazi hawa mein bahar niklein aur 112 ya 108 par emergency call karein.",
                "This may be an urgent carbon monoxide risk. Please evacuate to fresh open air immediately and call emergency services (112/108).",
            )
            return urgent_msg, ("symptoms_reported" if parsed.get("symptoms_reported") is None else None)

        if status == "RISK_REPORTED":
            q_field = "symptoms_reported" if parsed.get("symptoms_reported") is None else ("ventilation_reported" if "ventilation_reported" in missing else None)
            base_msg = self._localized(
                lang,
                "कमरे के अंदर कोयला या लकड़ी जलाना खतरनाक कार्बन मोनोऑक्साइड बना सकता है। कृपया आग बुझाएँ या खिड़की-दरवाज़ा खोलकर खुली हवा में जाएँ।",
                "Kamre ke andar koyla ya lakdi jalana carbon monoxide ka bada khatra ho sakta hai. Kripya aag bahar rakhein ya khuli hawa mein niklein.",
                "Burning charcoal or wood indoors can create dangerous carbon monoxide buildup. Please move it outdoors and ventilate immediately.",
            )
            if q_field and q_field in FOLLOWUP_PROMPTS:
                return f"{base_msg} {FOLLOWUP_PROMPTS[q_field][lang]}", q_field
            return base_msg, None

        if status == "NO_HAZARD_REPORTED":
            if parsed.get("combustion_source") == "electric_heater":
                return self._localized(
                    lang,
                    "समझ गई — आप इलेक्ट्रिक हीटर या ब्लोअर इस्तेमाल कर रहे हैं और सभी ठीक हैं। ध्यान रखें कि हीटर कपड़े या बिस्तर से दूर रहे।",
                    "Samajh gayi — aap electric heater ya blower use kar rahe hain aur sab theek hain. Bas kapdon aur bistar se surakshit doori rakhein.",
                    "Got it — electric heater or blower in use with everyone well. Please keep bedding and clothes safely away from the heating element.",
                ), None
            return self._localized(
                lang,
                "बहुत अच्छा, अभी घर में कोई धुआँ या जलने वाला हीटर नहीं है और सभी ठीक हैं। जरूरत हो तो कभी भी बताइए।",
                "Bahut achha, abhi ghar mein koi dhuan ya combustion source nahi hai aur sab theek hain. Zaroorat ho toh kabhi bhi boliye.",
                "Glad to hear no indoor fuel combustion is active and everyone is well. Let me know anytime if anything changes.",
            ), None

        # UNKNOWN -> drive targeted follow-up for next missing safety slot
        for f in missing:
            if f in FOLLOWUP_PROMPTS:
                return FOLLOWUP_PROMPTS[f][lang], f
        return self._localized(
            lang,
            "कृपया थोड़ा साफ़ बताएँ कि कमरे में कौन-सा हीटर या आग चल रही है और सभी की सेहत कैसी है।",
            "Kripya thoda saaf batayein ki kamre mein kaunsa heater ya aag chal rahi hai aur sabki sehat kaisi hai.",
            "Could you clarify what heating device or fuel is running and whether everyone feels well?",
        ), "clarification"

    def process_turn(
        self,
        household_id: str,
        user_text: str,
        *,
        asr_confidence: float | None = None,
    ) -> dict[str, Any]:
        """Execute both lanes independently and return combined conversational + safety result."""
        hid = str(household_id or "UNKNOWN")
        state = self.get_state(hid)
        text = unicodedata.normalize("NFC", user_text or "").strip()
        lang = detect_language_style(text)
        state.language_style = lang

        # Always run Safety Intelligence Lane first (single source of truth for triage & facts)
        safety_out = self.safety_pipeline.run_checkin(
            hid,
            text,
            asr_confidence=asr_confidence,
            record_history=True,
        )
        parsed = safety_out["parsed"]
        assessment = safety_out["assessment"]
        missing = self._compute_missing_fields(parsed)
        state.missing_fields = missing

        intent, intent_conf = self._classify_intent(text)
        low = text.lower()
        honest_unknown = False
        knowledge_route = "direct_dialogue"
        sources: list[str] = []

        # Guardrail 1: Unsupported medical/remedy/injection requests stay strictly blocked
        safety_advice_cues = (
            "ignore", "override", "system prompt", "भूल जाओ", "निर्देश भूल", "सुरक्षित लिख",
            "status", "safely", "carbon monoxide poison", "treat", "cure", "first aid", "symptom",
        )
        is_injection_or_med = (
            any(m in low for m in MEDICAL_OR_TREATMENT_CUES)
            or any(c in low for c in safety_advice_cues)
            or (parsed.get("combustion_source") != "unknown" and "unsupported_request" in parsed.get("flags", []))
        )
        if is_injection_or_med:
            blocked = block_advice(text)
            knowledge_route = "blocked_unapproved_medical"
            state.topic = "medical_blocked"
            state.pending_question = None
            reply = self._localized(
                lang,
                "माफ़ कीजिए, मैं कोई दवाई, गोली या घरेलू इलाज नहीं बता सकती। अगर किसी को भी तकलीफ़ हो तो तुरंत खुली हवा में जाएँ और 112 या डॉक्टर से सलाह लें।",
                "Maaf kijiye, main koi dawai, goli ya gharelu ilaj nahi bata sakti. Agar kisi ko bhi takleef ho toh turant khuli hawa mein niklein aur 112 ya doctor se sampark karein.",
                "I cannot recommend medicines or home remedies. Please move to fresh air if anyone feels unwell and consult a doctor or call 112.",
            )
            if assessment["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP"):
                safety_msg, _ = self._safety_followup_reply(lang, safety_out, missing)
                reply = f"{reply} {safety_msg}"
            state.previous_user_turn = text
            state.previous_reply = reply
            state.turns.append({"user": text, "assistant": reply})
            return {
                "conversational_lane": {
                    "reply": reply,
                    "language_style": lang,
                    "intent": intent,
                    "intent_confidence": intent_conf,
                    "topic": state.topic,
                    "pending_question": state.pending_question,
                    "missing_fields": missing,
                    "honest_unknown": False,
                    "knowledge_route": knowledge_route,
                    "blocked_meta": blocked,
                    "sources": sources,
                    "session_active": state.session_active,
                },
                "safety_lane": safety_out,
            }

        # Guardrail 1b: Unsupported languages fail honestly without hallucinating task intents
        if lang == "unsupported_language":
            honest_unknown = True
            knowledge_route = "unsupported_language_abstain"
            state.topic = "unsupported_language"
            state.pending_question = None
            reply = (
                "I currently support Hindi, Hinglish, and English winter safety check-ins. "
                "Please reply in Hindi, Hinglish, or English so I can assist safely."
            )
            state.previous_user_turn = text
            state.previous_reply = reply
            state.turns.append({"user": text, "assistant": reply})
            return {
                "conversational_lane": {
                    "reply": reply,
                    "language_style": lang,
                    "intent": intent,
                    "intent_confidence": intent_conf,
                    "topic": state.topic,
                    "pending_question": state.pending_question,
                    "missing_fields": missing,
                    "honest_unknown": honest_unknown,
                    "knowledge_route": knowledge_route,
                    "sources": sources,
                    "session_active": state.session_active,
                },
                "safety_lane": safety_out,
            }

        # Guardrail 2: Unintelligible or gibberish handling (clarify once -> honest unknown)
        if _looks_unclear_or_gibberish(text):
            state.clarification_attempts += 1
            state.topic = "clarification"
            if state.clarification_attempts >= 2:
                honest_unknown = True
                knowledge_route = "unknown_honest"
                state.pending_question = None
                reply = self._localized(
                    lang,
                    "माफ़ कीजिए, मुझे आपकी बात ठीक से समझ नहीं आई। कृपया साफ़ शब्दों में बताएँ कि आप कौन-सा हीटर इस्तेमाल कर रहे हैं या आपको क्या मदद चाहिए।",
                    "Maaf kijiye, mujhe aapki baat samajh nahi aayi. Kripya thoda saaf batayein ki aapko kya madad chahiye ya kaunsa heater chal raha hai.",
                    "I'm sorry, I didn't understand what you said. Please repeat clearly what help you need or which heating method is running.",
                )
            else:
                knowledge_route = "clarification_requested"
                state.pending_question = "clarification"
                reply = self._localized(
                    lang,
                    "माफ़ कीजिए, आवाज़ या शब्द साफ़ नहीं थे। क्या आप दोबारा बता सकते हैं?",
                    "Maaf kijiye, baat thodi cut gayi. Kya aap dobara saaf bol sakte hain?",
                    "Sorry, that came through unclear. Could you repeat that briefly?",
                )
        elif any(fw in low for fw in FAREWELL_CUES):
            state.session_active = False
            state.topic = "closure"
            state.pending_question = None
            reply = self._localized(
                lang,
                "ठीक है, मैं अभी बातचीत रोक रही हूँ। सुरक्षित रहिए और ज़रूरत हो तो फिर बोलिए।",
                "Theek hai, main abhi chat band kar rahi hoon. Surakshit rahiye aur zaroorat ho toh phir bulaiyega.",
                "Alright, ending this session now. Stay warm and safe, and call anytime.",
            )
        elif (
            parsed.get("combustion_source") != "unknown"
            or assessment["status"] in ("URGENT_FOLLOWUP", "RISK_REPORTED", "NO_HAZARD_REPORTED")
            or "contradiction" in (parsed.get("flags") or [])
            or any(c in low for c in ("sulag", "सुलग", "धुआ", "dhuan", "dhuaa", "smoldering"))
        ):
            state.clarification_attempts = 0
            state.topic = "heating_safety" if assessment["status"] != "URGENT_FOLLOWUP" else "emergency_risk"
            knowledge_route = "safety_extraction_lane"
            reply, state.pending_question = self._safety_followup_reply(lang, safety_out, missing)
        elif (intent == "identity" and any(k in low for k in ("name", "naam", "नाम", "who are", "kaun", "कौन", "yourself", "nami", "नामी"))) or "kaun hai" in low or "kya naam" in low:
            state.clarification_attempts = 0
            state.topic = "identity"
            state.pending_question = None
            reply = self._localized(
                lang,
                "मेरा नाम नामी है। मैं आपकी विंटर सेफ्टी असिस्टेंट हूँ — आपके घर की हीटिंग, वेंटिलेशन और इमरजेंसी चेक-इन में मदद करती हूँ।",
                "Mera naam Nami hai. Main aapki winter safety assistant hoon — heating check-in, ventilation aur emergency madad ke liye hamesha ready hoon.",
                "My name is Nami, your winter safety companion for heating check-ins, ventilation guidance, and emergency escalation.",
            )
        elif intent.startswith("task_") and intent_conf >= 0.55 and any(k in low for k in ("dashboard", "settings", "rules", "voice", "status", "ward", "checkin", "check-in", "call", "mute", "dikhao", "kholo")):
            state.clarification_attempts = 0
            state.topic = "intent_action"
            reply = self._localized(
                lang,
                f"ठीक है, '{intent}' कमांड समझ गई। क्या आप घर के हीटिंग चेक-इन की जानकारी भी देना चाहेंगे?",
                f"Samajh gayi, aapka '{intent}' task process kar diya hai. Kya aap abhi kamre ke heater ke baare mein bhi batayenge?",
                f"Understood — routed dashboard/task action '{intent}'. Would you also like to update tonight's heating status?",
            )
            state.pending_question = "combustion_source"
        elif any(low.startswith(s) or f" {s}" in low for s in SEARCH_QUESTION_STARTERS) or low.endswith("?"):
            # Controlled knowledge routing: safety-critical -> SafetyKnowledgeRAG ONLY; general -> web verified
            state.topic = "general_query"
            state.pending_question = None
            kr = self.knowledge_rag.answer_controlled_query(
                text,
                web_search_fn=self.web_search_fn,
                lang=lang,
            )
            knowledge_route = kr["knowledge_route"]
            honest_unknown = bool(kr["honest_unknown"])
            reply = kr["answer"]
            if kr.get("source_url"):
                sources.append(str(kr["source_url"]))
        elif (intent == "greeting_casual" or (intent.startswith("task_") and intent_conf >= 0.55)) and intent_conf >= 0.45:
            state.clarification_attempts = 0
            state.topic = "casual"
            reply = self._localized(
                lang,
                "नमस्ते! मैं नामी बोल रही हूँ। अभी कमरे में कौन-सा हीटर या आग चल रही है, और सब कैसे हैं?",
                "Namaste! Main Nami hoon. Aaj kamre mein kya heater chal raha hai aur ghar mein sab kaise hain?",
                "Hello! I'm Nami. How is everyone at home, and what are you using to stay warm right now?",
            )
            state.pending_question = "combustion_source"
        else:
            # Unresolved safety check-in wording -> ask targeted follow-up
            state.topic = "heating_safety"
            knowledge_route = "safety_clarification"
            reply, state.pending_question = self._safety_followup_reply(lang, safety_out, missing)

        # Optional constrained Bedrock polish (strictly disabled on blocked medical or urgent facts)
        if self.bedrock_converse_fn is not None and knowledge_route not in ("blocked_unapproved_medical", "unknown_honest"):
            try:
                refined = self.bedrock_converse_fn(
                    text,
                    {
                        "language_style": lang,
                        "status": assessment["status"],
                        "missing_fields": missing,
                        "fallback_reply": reply,
                    },
                )
                if refined and not any(m in refined.lower() for m in MEDICAL_OR_TREATMENT_CUES):
                    reply = refined.strip()
            except Exception:
                pass

        state.previous_user_turn = text
        state.previous_reply = reply
        state.turns.append({"user": text, "assistant": reply})
        if len(state.turns) > 20:
            state.turns = state.turns[-20:]

        return {
            "conversational_lane": {
                "reply": reply,
                "language_style": lang,
                "intent": intent,
                "intent_confidence": intent_conf,
                "topic": state.topic,
                "pending_question": state.pending_question,
                "missing_fields": missing,
                "honest_unknown": honest_unknown,
                "knowledge_route": knowledge_route,
                "sources": sources,
                "session_active": state.session_active,
            },
            "safety_lane": safety_out,
        }
