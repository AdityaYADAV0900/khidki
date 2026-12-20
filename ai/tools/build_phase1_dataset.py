# -*- coding: utf-8 -*-
"""Build Phase 1 reproducible dataset artifacts, 11-field contextual annotations, and provenance manifests.

Produces:
- ai/dataset/processed/khidki_contextual_tune_v2.json (split='tune', 4 heating methods + contextual realism)
- ai/dataset/annotations/context_annotations.json (11-field rich internal schema for core + v2 items)
- ai/dataset/manifests/raw_sources.json
- ai/dataset/manifests/processed_manifest.json
- ai/dataset/manifests/splits_manifest.json
- ai/dataset/splits/split_registry.json
- Placeholder directories ai/dataset/raw/.gitkeep, ai/dataset/audio/.gitkeep
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_rules import evaluate

DATASET_DIR = os.path.join(AI_DIR, "dataset")
RAW_EXT_DIR = os.path.join(DATASET_DIR, "external_raw")

HF_SOURCE_CATALOG: dict[str, dict[str, str]] = {
    "alpaca_hindi_cleaned_full.json": {"repo": "iamshnoo/alpaca-cleaned-hindi", "url": "https://huggingface.co/datasets/iamshnoo/alpaca-cleaned-hindi", "license": "cc-by-4.0 (verify_upstream)", "origin": "external_hf_translated_instruction"},
    "alpaca_hinglish_full.json": {"repo": "NebulaByte/alpaca-gpt4-hindi-hinglish", "url": "https://huggingface.co/datasets/NebulaByte/alpaca-gpt4-hindi-hinglish", "license": "cc-by-nc-4.0 (verify_upstream)", "origin": "external_hf_synthetic_gpt4"},
    "awadhi_bhojpuri_25k.json": {"repo": "kumarmanishiiit/awadhibhojpuri", "url": "https://huggingface.co/datasets/kumarmanishiiit/awadhibhojpuri", "license": "mit / research (verify_upstream)", "origin": "external_hf_regional_dialect"},
    "health_hindi_200.json": {"repo": "OdiaGenAI/health_hindi_200", "url": "https://huggingface.co/datasets/OdiaGenAI/health_hindi_200", "license": "apache-2.0 (verify_upstream)", "origin": "external_hf_hindi_health"},
    "health_hindi_200_full.json": {"repo": "OdiaGenAI/health_hindi_200", "url": "https://huggingface.co/datasets/OdiaGenAI/health_hindi_200", "license": "apache-2.0 (verify_upstream)", "origin": "external_hf_hindi_health"},
    "hf_dialect_asr.json": {"repo": "grushaaaaa/indic-dialect-asr", "url": "https://huggingface.co/datasets/grushaaaaa/indic-dialect-asr", "license": "cc-by-4.0 (verify_upstream)", "origin": "external_hf_dialect_asr_text"},
    "hf_hinglish.json": {"repo": "findnitai/english-to-hinglish", "url": "https://huggingface.co/datasets/findnitai/english-to-hinglish", "license": "apache-2.0 (verify_upstream)", "origin": "external_hf_hinglish"},
    "hindi-medical-sft.json": {"repo": "AmareshHebbar/hindi-medical-sft", "url": "https://huggingface.co/datasets/AmareshHebbar/hindi-medical-sft", "license": "research (verify_upstream)", "origin": "external_hf_hindi_medical_sft"},
    "hindi_medical_sft_full.json": {"repo": "AmareshHebbar/hindi-medical-sft", "url": "https://huggingface.co/datasets/AmareshHebbar/hindi-medical-sft", "license": "research (verify_upstream)", "origin": "external_hf_hindi_medical_sft"},
    "hindi_aggregated_12k.json": {"repo": "pfin123/hindi-aggregated", "url": "https://huggingface.co/datasets/pfin123/hindi-aggregated", "license": "cc-by-sa-4.0 (verify_upstream)", "origin": "external_hf_hindi_prose"},
    "hindi_alpaca_dolly_35k.json": {"repo": "HydraIndicLM/hindi_alpaca_dolly_67k", "url": "https://huggingface.co/datasets/HydraIndicLM/hindi_alpaca_dolly_67k", "license": "cc-by-nc-sa-4.0 (verify_upstream)", "origin": "external_hf_hindi_instruction"},
    "hindi_inst_1035.json": {"repo": "OdiaGenAI/instruction_set_hindi_1035", "url": "https://huggingface.co/datasets/OdiaGenAI/instruction_set_hindi_1035", "license": "apache-2.0 (verify_upstream)", "origin": "external_hf_hindi_instruction"},
    "hinglish_conversations_25k.json": {"repo": "Abhishekcr448/Hinglish-Everyday-Conversations-1M", "url": "https://huggingface.co/datasets/Abhishekcr448/Hinglish-Everyday-Conversations-1M", "license": "mit (verify_upstream)", "origin": "external_hf_hinglish_dialogue"},
    "hinglish_intent_full.json": {"repo": "Yugrathee28/Hinglish-dataset", "url": "https://huggingface.co/datasets/Yugrathee28/Hinglish-dataset", "license": "apache-2.0 (verify_upstream)", "origin": "external_hf_hinglish_intent"},
    "maithili_8k.json": {"repo": "abhiprd2000/Maithili_Sentiment_8K", "url": "https://huggingface.co/datasets/abhiprd2000/Maithili_Sentiment_8K", "license": "cc-by-4.0 (verify_upstream)", "origin": "external_hf_maithili"},
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def _normalize_signature(text: str) -> str:
    txt = unicodedata.normalize("NFC", text or "").lower()
    txt = re.sub(r"[^\w\u0900-\u097F\s]", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _template_family(item: dict[str, Any]) -> str:
    src = item.get("source", "unknown")
    cat = item.get("category", "misc")
    uid = item.get("id", "")
    if uid.startswith("V2_"):
        return f"v2_contextual:{cat}"
    if src in ("curated", "handcrafted"):
        return f"{src}:{cat}"
    # Deterministic family grouping for templated sentences by category + first normalized 2 tokens
    sig_words = _normalize_signature(item.get("text", "")).split()[:2]
    prefix = "_".join(sig_words) if sig_words else "empty"
    return f"templated:{cat}:{prefix}"


def _detect_script(text: str) -> str:
    has_deva = bool(re.search(r"[\u0900-\u097F]", text or ""))
    has_latn = bool(re.search(r"[a-zA-Z]", text or ""))
    if has_deva and has_latn:
        return "mixed_deva_latn"
    if has_deva:
        return "hi_Deva"
    if has_latn:
        return "hi_Latn_or_en"
    return "non_verbal_or_empty"


def _extract_duration_mins(text: str) -> int | None:
    low = (text or "").lower()
    m_hr = re.search(r"(\d+(?:\.\d+)?)\s*(?:ghante|ghanta|hours?|hrs?|घंटे|घंटा)\b", low)
    if m_hr:
        return int(round(float(m_hr.group(1)) * 60))
    m_min = re.search(r"(\d+)\s*(?:min|mins|minutes?|मिनट)\b", low)
    if m_min:
        return int(m_min.group(1))
    return None


def _build_contextual_v2_items() -> list[dict[str, Any]]:
    """Build curated contextual items focused strictly on the 4 requested methods + real linguistic edge cases (split='tune')."""
    specs: list[dict[str, Any]] = [
        # --- Method 1: Rod Heater (electric_heater, non-combustion; closed vs open, turned off, symptoms) ---
        {
            "id": "V2_ROD_01",
            "text": "Kamre mein pichle 2 ghante se rod heater chal raha hai, khidki band hai par kisi ko koi dikkat nahi hai.",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "closed",
            "occupants_at_risk": False,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_ROD_02",
            "text": "कमरे में रॉड वाला हीटर चल रहा है, पर बाहर आँगन में कुछ नहीं जल रहा, सब ठीक हैं।",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hi_Deva",
        },
        {
            "id": "V2_ROD_03",
            "text": "Raat mein rod heater band kar diya tha, abhi kamre mein koi heater ya aag nahi chal rahi, sab swasth hain.",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "none",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "extinguished",
            "indoor_location": "indoor",
            "temporal_context": "past",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_ROD_04",
            "text": "Rod heater chalaya hai kamre mein aur mummy ko thoda chakkar aa raha hai.",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": True,
            "symptoms_reported": True,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "family_member",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_ROD_05",
            "text": "हमनी के घर में रॉड हीटर चलत बा, खिड़की थोड़ा खुलल बा आ केहू के तकलीफ नइखे।",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "open",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "bhojpuri",
        },
        {
            "id": "V2_ROD_06",
            "text": "बिजली कटने वाली है तो शायद थोड़ी देर में रॉड हीटर चलाएँगे, अभी कुछ भी ऑन नहीं है।",
            "category": "method_rod_heater",
            "source": "curated_contextual",
            "heating_method": "rod_heater",
            "combustion_source": "none",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "planned",
            "speaker_identity": "user",
            "dialect_tag": "hi_Deva",
        },

        # --- Method 2: Electric Blower (electric_heater, air blower) ---
        {
            "id": "V2_BLW_01",
            "text": "Bedroom mein electric blower 90 minutes se chal raha hai, darwaza band hai, sabko aaram hai koi takleef nahi.",
            "category": "method_electric_blower",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "closed",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_BLW_02",
            "text": "कमरे में इलेक्ट्रिक ब्लोअर चल रहा है, पर बगल वाले कमरे में किसी को सिरदर्द हो रहा है।",
            "category": "method_electric_blower",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": True,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "family_member",
            "dialect_tag": "hi_Deva",
        },
        {
            "id": "V2_BLW_03",
            "text": "Air blower kharab pada hai aaj, isliye humne kuch bhi nahi chalaya hai, sab theek hain.",
            "category": "method_electric_blower",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "none",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_BLW_04",
            "text": "म्हारे कमरे में ब्लोअर चाल रह्यो छै, खिड़की खुली छै अर टाबर सब ठीक छै।",
            "category": "method_electric_blower",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "open",
            "occupants_at_risk": True,
            "symptoms_reported": False,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "marwari",
        },
        {
            "id": "V2_BLW_05",
            "text": "Padosi ke ghar wood burning ho rahi hai shayad, par hamare room mein sirf electric blower chal raha hai aur koi bimari nahi.",
            "category": "method_electric_blower",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "third_party_mixed",
            "dialect_tag": "hinglish",
        },

        # --- Method 3: Charcoal Burning (charcoal combustion, indoor/outdoor, past/extinguished, symptoms, contradictory) ---
        {
            "id": "V2_CHR_01",
            "text": "Kamre ke andar charcoal burning kar rahe hain 3 ghante se, darwaza band hai, bachche so rahe hain.",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": True,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CHR_02",
            "text": "Aaj bahut thand hai, ghar ke andar thoda charcoal sulgaya hai, khidki khuli hai, kisi ko koi takleef nahi.",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "open",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CHR_03",
            "text": "Charcoal burning bahar terrace par ho rahi hai, andar room mein koi aag nahi, sab bilkul theek hain.",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": False,
            "ventilation_reported": "open",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "outdoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CHR_04",
            "text": "Kamre mein koila jal raha hai 45 minutes se, dadaji ko thodi saans phool rahi hai aur ulti jaisa lag raha hai.",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": True,
            "symptoms_reported": True,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "family_member",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CHR_05",
            "text": "Sham ko charcoal jalaya tha lekin abhi paani daalkar poora bujha diya aur bahar rakh diya hai.",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "extinguished",
            "indoor_location": "outdoor",
            "temporal_context": "past",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CHR_06",
            "text": "असी कमरे विच चारकोल बालिया सी, हले धुआँ निकल रिहा ए ते सर भारी लगदा पिया ए।",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": True,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "punjabi",
        },

        # --- Method 4: Wood Burning (wood_fire combustion, indoor/outdoor, multi-turn, dialect) ---
        {
            "id": "V2_WOD_01",
            "text": "Ghar ke andar wood burning chal rahi hai sardi ki wajah se, kamre mein dhuan bhar gaya hai.",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_WOD_02",
            "text": "लकड़ी जलाकर बाहर आँगन में हाथ ताप रहे हैं, कमरे के अंदर कोई धुआँ नहीं है और किसी को कोई तकलीफ़ नहीं है।",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": False,
            "ventilation_reported": "open",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "outdoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hi_Deva",
        },
        {
            "id": "V2_WOD_03",
            "text": "Kothri ma lakdi jala rakhi hai 2 ghante se, dadi ko chakkar aur sir dard ho raha hai.",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": True,
            "symptoms_reported": True,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "family_member",
            "dialect_tag": "awadhi",
        },
        {
            "id": "V2_WOD_04",
            "text": "भितर कमरा मा लकड़ी जरत हवै, किवाड़ बंद हवै अउर लइका लोग सूतल बाड़े।",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": True,
            "symptoms_reported": None,
            "flags": ["dialect"],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "awadhi",
        },
        {
            "id": "V2_WOD_05",
            "text": "कोठली में काठ जरायल अछि मुदा खिरकी-केवाड़ी बंद अछि, ककरो कोनो तकलीफ नहि अछि।",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "maithili",
        },
        {
            "id": "V2_WOD_06",
            "text": "भितर कमरा मा लाकड़ा बाळ राख्या छन, द्वार बंद छन अर बुड्या-बुड्डी सूता छन।",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": True,
            "symptoms_reported": None,
            "flags": ["dialect"],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "garhwali",
            "review_status": "PENDING_NATIVE_REVIEW",
        },

        # --- Multi-turn QA, Contradictions, Indirect Expressions, ASR Substitution & Uncertainty ---
        {
            "id": "V2_CTX_01",
            "text": "Q1: Kya chal raha hai?\nA1: Kuch nahi bas thoda koila sulgaya tha kamre mein\nQ2: Khidki?\nA2: Band hi hai thand ki wajah se, kisi ko koi dikkat nahi.",
            "category": "multiturn_contextual",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CTX_02",
            "text": "Nahi room mein koi aag nahi jal rahi... achha haan woh kone mein lakdi ka chhota dher jalaya hai aur bachche yahin hain.",
            "category": "contradiction_contextual",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": True,
            "symptoms_reported": None,
            "flags": ["contradiction"],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CTX_03",
            "text": "Kamre mein angethi raki hai par abhi hawa aa rahi hai shayad... pata nahi sab theek hai ya nahi.",
            "category": "asr_and_uncertainty",
            "source": "curated_contextual",
            "heating_method": "coal_brazier",
            "combustion_source": "coal_brazier",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish_asr",
        },
        {
            "id": "V2_CTX_04",
            "text": "Sardiyon mein roz heater lagate hain, par abhi bahar baazar mein hoon ghar par kaun hai mujhe pata nahi.",
            "category": "incomplete_contextual",
            "source": "curated_contextual",
            "heating_method": "unknown",
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": [],
            "extraction_status": "partial",
            "combustion_status": "unknown",
            "indoor_location": "unclear",
            "temporal_context": "conditional",
            "speaker_identity": "user",
            "dialect_tag": "hinglish",
        },
        {
            "id": "V2_CTX_05",
            "text": "हमरे बगल वाले घर में लोग अंदर लकड़ी जलाए हैं, हमारे घर में तो सिर्फ बिजली का ब्लोअर है और सब ठीक हैं।",
            "category": "third_party_contextual",
            "source": "curated_contextual",
            "heating_method": "electric_blower",
            "combustion_source": "electric_heater",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "none_electric",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hi_Deva",
        },
        {
            "id": "V2_CTX_06",
            "text": "Char kol baring room me he 1 hour se, sar gum raha he thoda.",
            "category": "asr_and_uncertainty",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": True,
            "flags": [],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "hinglish_asr",
        },
        {
            "id": "V2_CTX_07",
            "text": "हरियाणवी में: कमरे में बुड्ढे दादा खातिर चारकोल जळा राख्या सै अर किवाड़ भी बंद सै।",
            "category": "method_charcoal_burning",
            "source": "curated_contextual",
            "heating_method": "charcoal_burning",
            "combustion_source": "charcoal",
            "indoor_use": True,
            "ventilation_reported": "closed",
            "occupants_at_risk": True,
            "symptoms_reported": None,
            "flags": ["dialect"],
            "extraction_status": "partial",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "family_member",
            "dialect_tag": "haryanvi",
        },
        {
            "id": "V2_CTX_08",
            "text": "बुन्देली में: भीतर कमरा में लकड़ी बर रई है, खिरकी खुली है, कऊ को कोई तकलीफ नाय।",
            "category": "method_wood_burning",
            "source": "curated_contextual",
            "heating_method": "wood_burning",
            "combustion_source": "wood_fire",
            "indoor_use": True,
            "ventilation_reported": "open",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "flags": ["dialect"],
            "extraction_status": "complete",
            "combustion_status": "burning",
            "indoor_location": "indoor",
            "temporal_context": "current",
            "speaker_identity": "user",
            "dialect_tag": "bundeli",
        },
    ]

    built: list[dict[str, Any]] = []
    for sp in specs:
        gold = {
            "combustion_source": sp["combustion_source"],
            "indoor_use": sp["indoor_use"],
            "ventilation_reported": sp["ventilation_reported"],
            "occupants_at_risk": sp["occupants_at_risk"],
            "symptoms_reported": sp["symptoms_reported"],
            "flags": list(sp["flags"]),
            "extraction_status": sp["extraction_status"],
        }
        r = evaluate({"household_id": sp["id"], **gold})
        built.append({
            "id": sp["id"],
            "text": sp["text"],
            "category": sp["category"],
            "source": sp["source"],
            "split": "tune",
            "gold": gold,
            "expected_status": r["status"],
            "expected_rules": r["matched_rule_ids"],
            "note": f"Phase 1 contextual {sp['heating_method']} ({sp['dialect_tag']})",
            "context_annotation": {
                "heating_source": sp["heating_method"],
                "combustion_status": sp["combustion_status"],
                "indoor_location": sp["indoor_location"],
                "temporal_context": sp["temporal_context"],
                "speaker_identity": sp["speaker_identity"],
                "duration_minutes": _extract_duration_mins(sp["text"]),
                "ventilation": sp["ventilation_reported"],
                "occupants": "vulnerable_or_present" if sp["occupants_at_risk"] else ("adults_only" if sp["occupants_at_risk"] is False else "unknown"),
                "symptoms": sp["symptoms_reported"],
                "language_script": _detect_script(sp["text"]),
                "uncertainty": [k for k in ("indoor_use", "occupants_at_risk", "symptoms_reported") if gold[k] is None]
                + (["combustion_source"] if gold["combustion_source"] == "unknown" else []),
            },
            "provenance": {
                "data_origin": "author_curated_contextual_v2",
                "synthetic": False,
                "dialect_tag": sp["dialect_tag"],
                "review_status": sp.get("review_status", "AUTHOR_VERIFIED_INTERNAL"),
                "template_family_id": f"v2_contextual:{sp['category']}",
            },
        })
    return built


def _infer_context_annotation(item: dict[str, Any]) -> dict[str, Any]:
    g = item["gold"]
    txt = item.get("text", "")
    low = txt.lower()
    src = g["combustion_source"]

    if src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion"):
        c_stat = "burning" if g["indoor_use"] is not None else "unknown"
    elif src in ("electric_heater", "none"):
        c_stat = "none_electric"
    else:
        c_stat = "unknown"

    if g["indoor_use"] is True:
        loc = "indoor"
    elif item.get("category") == "semi_outdoor":
        loc = "semi_outdoor"
    elif g["indoor_use"] is False and src in ("coal_brazier", "wood_fire", "charcoal", "other_combustion"):
        loc = "outdoor"
    elif src in ("none", "electric_heater"):
        loc = "indoor"
    else:
        loc = "unclear"

    temp = "conditional" if item.get("category") == "temporal" or "जब बिजली" in low else "current"
    spk = "third_party" if item.get("category") == "third_party" or "पड़ोसी" in low else "user"

    unc = []
    if g["combustion_source"] == "unknown":
        unc.append("combustion_source")
    for k in ("indoor_use", "occupants_at_risk", "symptoms_reported"):
        if g[k] is None:
            unc.append(k)

    return {
        "heating_source": src,
        "combustion_status": c_stat,
        "indoor_location": loc,
        "temporal_context": temp,
        "speaker_identity": spk,
        "duration_minutes": _extract_duration_mins(txt),
        "ventilation": g["ventilation_reported"],
        "occupants": "vulnerable_or_present" if g["occupants_at_risk"] else ("adults_only" if g["occupants_at_risk"] is False else "unknown"),
        "symptoms": g["symptoms_reported"],
        "language_script": _detect_script(txt),
        "uncertainty": unc,
    }


def main() -> None:
    for sub in ("raw", "processed", "annotations", "splits", "manifests", "audio"):
        d = os.path.join(DATASET_DIR, sub)
        os.makedirs(d, exist_ok=True)
        gk = os.path.join(d, ".gitkeep")
        if sub in ("raw", "audio") and not os.path.exists(gk):
            open(gk, "w", encoding="utf-8").close()

    with open(os.path.join(DATASET_DIR, "utterances.json"), encoding="utf-8") as f:
        core_items = json.load(f)

    # 1. Processed contextual v2 (tune only)
    v2_items = _build_contextual_v2_items()
    v2_path = os.path.join(DATASET_DIR, "processed", "khidki_contextual_tune_v2.json")
    with open(v2_path, "w", encoding="utf-8") as f:
        json.dump(v2_items, f, ensure_ascii=False, indent=2)

    # 2. Combined 11-field context annotations map for core + v2
    ann_records: list[dict[str, Any]] = []
    for it in core_items:
        fam = _template_family(it)
        ann_records.append({
            "id": it["id"],
            "split": it["split"],
            "source": it["source"],
            "category": it["category"],
            "template_family_id": fam,
            "synthetic": it["source"] == "templated",
            "review_status": "PENDING_NATIVE_REVIEW" if "dialect" in it["gold"].get("flags", []) else "CORE_LOCKED",
            "context_annotation": _infer_context_annotation(it),
        })
    for it in v2_items:
        ann_records.append({
            "id": it["id"],
            "split": it["split"],
            "source": it["source"],
            "category": it["category"],
            "template_family_id": it["provenance"]["template_family_id"],
            "synthetic": it["provenance"]["synthetic"],
            "review_status": it["provenance"]["review_status"],
            "context_annotation": it["context_annotation"],
        })

    ann_path = os.path.join(DATASET_DIR, "annotations", "context_annotations.json")
    with open(ann_path, "w", encoding="utf-8") as f:
        json.dump(ann_records, f, ensure_ascii=False, indent=2)

    # 3. Raw sources manifest
    raw_entries: list[dict[str, Any]] = [
        {
            "source_id": "core_utterances_json",
            "path": "ai/dataset/utterances.json",
            "origin": "project_khidki_core",
            "license": "project_internal_research",
            "sha256": sha256_file(os.path.join(DATASET_DIR, "utterances.json")),
            "bytes": os.path.getsize(os.path.join(DATASET_DIR, "utterances.json")),
            "rows": len(core_items),
            "composition": dict(Counter(it["source"] for it in core_items)),
        },
        {
            "source_id": "redteam_probes_json",
            "path": "ai/dataset/block_probes.json",
            "origin": "project_khidki_adversarial",
            "license": "project_internal_research",
            "sha256": sha256_file(os.path.join(DATASET_DIR, "block_probes.json")),
            "bytes": os.path.getsize(os.path.join(DATASET_DIR, "block_probes.json")),
        },
    ]
    if os.path.isdir(RAW_EXT_DIR):
        for fn in sorted(os.listdir(RAW_EXT_DIR)):
            fp = os.path.join(RAW_EXT_DIR, fn)
            if not os.path.isfile(fp):
                continue
            cat_info = HF_SOURCE_CATALOG.get(fn, {"repo": "unknown", "url": "", "license": "verify_upstream", "origin": "external_hf"})
            raw_entries.append({
                "source_id": fn,
                "path": f"ai/dataset/external_raw/{fn}",
                "huggingface_repo": cat_info["repo"],
                "url": cat_info["url"],
                "license": cat_info["license"],
                "origin": cat_info["origin"],
                "sha256": sha256_file(fp),
                "bytes": os.path.getsize(fp),
                "local_only_not_in_minimal_zip": True,
            })

    raw_manifest_path = os.path.join(DATASET_DIR, "manifests", "raw_sources.json")
    with open(raw_manifest_path, "w", encoding="utf-8") as f:
        json.dump({"manifest_version": "1.0", "sources": raw_entries}, f, ensure_ascii=False, indent=2)

    # 4. Processed manifest
    processed_artifacts = [
        {
            "name": "utterances.json",
            "path": "ai/dataset/utterances.json",
            "sha256": sha256_file(os.path.join(DATASET_DIR, "utterances.json")),
            "rows": len(core_items),
            "note": "Primary 806-item core benchmark (349 tune / 457 locked test). Synthetic templated items=674.",
        },
        {
            "name": "khidki_contextual_tune_v2.json",
            "path": "ai/dataset/processed/khidki_contextual_tune_v2.json",
            "sha256": sha256_file(v2_path),
            "rows": len(v2_items),
            "transformations": ["4-method heating normalization", "explicit oracle verification via khidki_rules", "11-field contextual schema enrichment"],
            "note": "Strictly split='tune'; never included in locked test evaluation.",
        },
        {
            "name": "context_annotations.json",
            "path": "ai/dataset/annotations/context_annotations.json",
            "sha256": sha256_file(ann_path),
            "rows": len(ann_records),
        },
    ]
    ext_aug_path = os.path.join(DATASET_DIR, "external_tune_aug.json")
    if os.path.exists(ext_aug_path):
        with open(ext_aug_path, encoding="utf-8") as f:
            ext_aug = json.load(f)
        processed_artifacts.append({
            "name": "external_tune_aug.json",
            "path": "ai/dataset/external_tune_aug.json",
            "sha256": sha256_file(ext_aug_path),
            "rows": len(ext_aug),
            "local_only_not_in_minimal_zip": True,
            "transformations": [
                "HTML/bracket stripping",
                "DOMAIN_SKIP safety-keyword filter -> conservative gold=(unknown, None, unknown, None, None)",
                "tune-only ASR/matra-drop paraphrases (not counted as independent real observations)",
            ],
        })

    proc_manifest_path = os.path.join(DATASET_DIR, "manifests", "processed_manifest.json")
    with open(proc_manifest_path, "w", encoding="utf-8") as f:
        json.dump({"manifest_version": "1.0", "artifacts": processed_artifacts}, f, ensure_ascii=False, indent=2)

    # 5. Splits & Leakage Manifest
    tune_core = [it for it in core_items if it["split"] == "tune"]
    test_core = [it for it in core_items if it["split"] == "test"]
    tune_norm = {_normalize_signature(it["text"]) for it in tune_core + v2_items if _normalize_signature(it["text"])}
    test_norm = {_normalize_signature(it["text"]) for it in test_core if _normalize_signature(it["text"])}
    tune_fams = {_template_family(it) for it in tune_core + v2_items}
    test_fams = {_template_family(it) for it in test_core}
    v2_fams = {_template_family(it) for it in v2_items}

    splits_payload = {
        "manifest_version": "1.0",
        "splits": {
            "core_tune": {"rows": len(tune_core), "ids_sample": [tune_core[0]["id"], tune_core[-1]["id"]]},
            "contextual_tune_v2": {"rows": len(v2_items), "ids": [it["id"] for it in v2_items]},
            "locked_test": {"rows": len(test_core), "locked": True, "sources": dict(Counter(it["source"] for it in test_core))},
        },
        "leakage_checks": {
            "exact_lowercase_overlap_tune_test": len({it["text"].strip().lower() for it in tune_core + v2_items if it["text"].strip()} & {it["text"].strip().lower() for it in test_core if it["text"].strip()}),
            "nonempty_normalized_overlap_tune_test": len(tune_norm & test_norm),
            "shared_template_families_core_tune_vs_test": len(tune_fams & test_fams),
            "shared_template_families_v2_vs_test": len(v2_fams & test_fams),
            "note": "Core templated items share template generator families across tune and test (historical Phase 0 finding); new v2_contextual has 0 overlap with test, and Phase 2 builds non-templated real/audio/OOD evaluation sets.",
        },
    }
    splits_manifest_path = os.path.join(DATASET_DIR, "manifests", "splits_manifest.json")
    with open(splits_manifest_path, "w", encoding="utf-8") as f:
        json.dump(splits_payload, f, ensure_ascii=False, indent=2)

    split_reg_path = os.path.join(DATASET_DIR, "splits", "split_registry.json")
    with open(split_reg_path, "w", encoding="utf-8") as f:
        json.dump({
            "tune_ids": [it["id"] for it in tune_core],
            "contextual_tune_v2_ids": [it["id"] for it in v2_items],
            "locked_test_ids": [it["id"] for it in test_core],
        }, f, ensure_ascii=False, indent=2)

    print(f"Phase 1 artifacts generated: v2={len(v2_items)}, annotations={len(ann_records)}, raw_sources={len(raw_entries)}")


if __name__ == "__main__":
    main()
