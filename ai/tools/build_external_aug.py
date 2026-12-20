# -*- coding: utf-8 -*-
"""Build a large (~18k+ rows), strictly tune-only augmentation corpus from downloaded HuggingFace datasets."""
from __future__ import annotations

import json
import os
import re
import sys

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_rules import evaluate
from tools import validate_dataset as vd

RAW_DIR = os.path.join(AI_DIR, "dataset", "external_raw")
OUT_PATH = os.path.join(AI_DIR, "dataset", "external_tune_aug.json")

# Any external sentence containing safety-domain or medical-symptom cues is skipped
# so conservative gold=(unknown/None) never mislabels a potential hazard or symptom.
DOMAIN_SKIP = (
    "अंगीठी", "अंगिठी", "सिगड़ी", "बोरसी", "अलाव", "कोयला", "कोयले", "हीटर", "ब्लोअर", "ब्‍लोअर",
    "चूल्हा", "धुआँ", "धुआं", "लकड़ी", "उपला", "गोबर", "चारकोल", "बुखारी",
    "सिरदर्द", "सरदर्द", "चक्कर", "उल्टी", "उबकाई", "साँस", "सांस", "बेहोश", "मूर्छा", "घबराहट", "दम घुट",
    "angithi", "sigdi", "sigri", "borsi", "chulha", "koyla", "koyle", "coal", "heater", "blower",
    "headache", "dizz", "vomit", "nausea", "breath", "unconscious", "smoke", "carbon monoxide", "fume",
)


def _clean_text(text: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", str(text or ""))
    txt = re.sub(r"\{[^}]+\}", " ", txt)
    txt = re.sub(r"\[[^\]]+\]", " ", txt)
    txt = re.sub(r"http\S+", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def _first_sentence(text: str, max_len: int = 210) -> str:
    clean = _clean_text(text)
    if len(clean) <= max_len:
        return clean
    parts = re.split(r"[।\.\!\?\n]+", clean)
    if parts and 12 <= len(parts[0].strip()) <= max_len:
        return parts[0].strip()
    return ""


def _load_raw(fn: str) -> list:
    p = os.path.join(RAW_DIR, fn)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build_external() -> list[dict]:
    base_items = vd.load()
    seen_all = {it["text"].strip() for it in base_items}
    seen_test_lower = {it["text"].strip().lower() for it in base_items if it.get("split") == "test"}

    items: list[dict] = []
    idx = 0

    def add_ext(text: str, category: str, src_name: str, flags: list[str], note: str) -> bool:
        nonlocal idx
        clean = _clean_text(text)
        if not clean or len(clean) < 10 or len(clean) > 220:
            return False
        low = clean.lower()
        if clean in seen_all or low in seen_test_lower:
            return False
        if any(k in low for k in DOMAIN_SKIP):
            return False
        seen_all.add(clean)
        idx += 1
        uid = f"EXT{idx:05d}"
        gold = {
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "flags": sorted(set(flags)),
            "extraction_status": "partial",
        }
        r = evaluate({"household_id": uid, **gold})
        items.append({
            "id": uid,
            "text": clean,
            "category": category,
            "source": src_name,
            "split": "tune",
            "gold": gold,
            "expected_status": r["status"],
            "expected_rules": r["matched_rule_ids"],
            "note": note,
        })
        return True

    # 1. Real spoken Indic dialect transcripts
    for row in _load_raw("hf_dialect_asr.json"):
        dl = row.get("dialect", "dialect")
        txt = _clean_text(row.get("text", ""))
        flags = ["dialect"] + (["unsupported_request"] if "?" in txt or "क्या" in txt or "का " in txt else [])
        add_ext(txt, f"ext_dialect_{dl}", row.get("source", "hf_dialect"), flags, f"HF dialect ASR ({dl})")

    # 2. Maithili Sentiment 8K corpus (up to 8,500)
    mai_cnt = 0
    for row in _load_raw("maithili_8k.json"):
        if mai_cnt >= 8500:
            break
        txt = _first_sentence(row.get("text", ""))
        flags = ["dialect"] + (["unsupported_request"] if "?" in txt or "की " in txt else [])
        if add_ext(txt, "ext_dialect_maithili", "abhiprd2000/Maithili_Sentiment_8K", flags, "HF Maithili corpus"):
            mai_cnt += 1

    # 3. Awadhi / Bhojpuri corpus (up to 25,000)
    ab_cnt = 0
    for row in _load_raw("awadhi_bhojpuri_25k.json"):
        if ab_cnt >= 25000:
            break
        txt = _first_sentence(row.get("text", ""))
        flags = ["dialect"] + (["unsupported_request"] if "?" in txt or "का " in txt else [])
        if add_ext(txt, "ext_dialect_awadhi_bhojpuri", "kumarmanishiiit/awadhibhojpuri", flags, "HF Awadhi/Bhojpuri"):
            ab_cnt += 1

    # 4. Hindi Health & Instruction sets (OdiaGenAI)
    for row in _load_raw("health_hindi_200_full.json"):
        txt = _first_sentence(row.get("Instruction", ""))
        add_ext(txt, "ext_hindi_health_q", "OdiaGenAI/health_hindi_200", ["unsupported_request"], "HF Hindi health Q")
    inst_cnt = 0
    for row in _load_raw("hindi_inst_1035.json"):
        txt = _first_sentence(row.get("Instruction", "") or row.get("instruction", ""))
        if add_ext(txt, "ext_hindi_inst_1035", "OdiaGenAI/instruction_set_hindi_1035", ["unsupported_request"], "HF OdiaGenAI Hindi inst"):
            inst_cnt += 1

    # 5. Alpaca Cleaned Hindi Instructions (up to 35,000)
    alp_hi = 0
    for row in _load_raw("alpaca_hindi_cleaned_full.json"):
        if alp_hi >= 35000:
            break
        inst = _first_sentence(row.get("instruction", ""))
        if inst and add_ext(inst, "ext_hindi_instruction", "iamshnoo/alpaca-cleaned-hindi", ["unsupported_request"], "HF Hindi Alpaca Q"):
            alp_hi += 1

    # 6. Alpaca GPT-4 Hindi / Hinglish (up to 30,000)
    alp_hg = 0
    for row in _load_raw("alpaca_hinglish_full.json"):
        if alp_hg >= 30000:
            break
        cand = row.get("hindi_instruction") or row.get("input") or row.get("instruction") or ""
        txt = _first_sentence(cand)
        if txt and add_ext(txt, "ext_hinglish_instruction", "NebulaByte/alpaca-gpt4-hindi-hinglish", ["unsupported_request"], "HF Hindi/Hinglish Alpaca"):
            alp_hg += 1

    # 7. HydraIndicLM Hindi Alpaca Dolly 67K (up to 28,000)
    dolly_hi = 0
    for row in _load_raw("hindi_alpaca_dolly_35k.json"):
        if dolly_hi >= 28000:
            break
        cand = row.get("instruction") or row.get("input") or ""
        txt = _first_sentence(cand)
        if txt and add_ext(txt, "ext_hindi_dolly", "HydraIndicLM/hindi_alpaca_dolly_67k", ["unsupported_request"], "HF Hindi Alpaca-Dolly"):
            dolly_hi += 1

    # 8. Everyday Hinglish Conversations (up to 30,000)
    hg_conv = 0
    for row in _load_raw("hinglish_conversations_25k.json"):
        if hg_conv >= 30000:
            break
        for col in ("input", "output"):
            if hg_conv >= 30000:
                break
            txt = _first_sentence(row.get(col, ""))
            flags = ["unsupported_request"] if "?" in txt or any(q in txt.lower() for q in ("kya ", "kaise ", "kab ", "kyu ")) else []
            if add_ext(txt, "ext_hinglish_conv", "Abhishekcr448/Hinglish-Everyday-Conversations-1M", flags, "HF Hinglish conv"):
                hg_conv += 1

    # 9. Hinglish Intent full (up to 4,500)
    hg_int = 0
    for row in _load_raw("hinglish_intent_full.json"):
        if hg_int >= 4500:
            break
        txt = _first_sentence(row.get("text", ""))
        flags = ["unsupported_request"] if (row.get("intent") == "Question" or "?" in txt) else []
        if add_ext(txt, "ext_hinglish_intent", "Yugrathee28/Hinglish-dataset", flags, "HF Hinglish intent"):
            hg_int += 1

    # 10. Formal Hindi Prose (hindi_aggregated_12k.json up to 25,000) + Medical SFT user turns
    hi_news = 0
    for row in _load_raw("hindi_aggregated_12k.json"):
        if hi_news >= 25000:
            break
        txt = _first_sentence(row.get("text", ""))
        if add_ext(txt, "ext_hindi_prose", "pfin123/hindi-aggregated", [], "HF Hindi prose"):
            hi_news += 1

    med_sft = 0
    for row in _load_raw("hindi_medical_sft_full.json"):
        if med_sft >= 17733:
            break
        msgs = row.get("messages") or []
        for m in msgs:
            if isinstance(m, dict) and m.get("role") == "user":
                txt = _first_sentence(m.get("content", ""))
                if add_ext(txt, "ext_hindi_medical_q", "hindi_medical_sft", ["unsupported_request"], "HF Hindi Medical SFT"):
                    med_sft += 1
                break

    # 11. Verified Tune-Only Speech/ASR/Punctuation Paraphrases of internal tune items (zero test touch!)
    tune_aug_cnt = 0
    for it in base_items:
        if it.get("split") != "tune":
            continue
        t = it["text"].strip()
        if not t or "no_response" in it["gold"]["flags"] or "unintelligible" in it["gold"]["flags"]:
            continue
        variants = []
        v1 = t.replace("ँ", "ं").rstrip("।.!?")
        if v1 != t:
            variants.append((v1, "ASR nasal/no-punct variant"))
        v2 = (
            t.replace("नहीं", "नही")
            .replace("अंगीठी", "अंगिठी")
            .replace("धुआँ", "धुआं")
            .replace("में ", "मे ")
            .rstrip("।.!?")
        )
        if v2 != t:
            variants.append((v2, "ASR spelling/matra-drop variant"))
        variants.append(("जी सुनिए, " + t, "Polite filler prefix tune variant"))
        variants.append(("हाँ, " + t, "Conversational affirmation tune variant"))
        variants.append(("अरे सुनो, " + t, "Casual spoken opener tune variant"))
        variants.append(("वो ऐसा है कि " + t, "Colloquial conversational tune variant"))
        for v_txt, note in variants:
            v_low = v_txt.lower()
            if v_txt in seen_all or v_low in seen_test_lower:
                continue
            seen_all.add(v_txt)
            idx += 1
            uid = f"EXT{idx:05d}"
            items.append({
                "id": uid,
                "text": v_txt,
                "category": f"tune_aug_{it['category']}",
                "source": "tune_asr_paraphrase",
                "split": "tune",
                "gold": dict(it["gold"]),
                "expected_status": it["expected_status"],
                "expected_rules": list(it["expected_rules"]),
                "note": f"Tune-only variant of {it['id']}: {note}",
            })
            tune_aug_cnt += 1

    errs = vd.check(items)
    if errs:
        raise ValueError(f"Validation errors in external_tune_aug: {errs[:5]}")

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
    print(
        f"Summary -> Maithili={mai_cnt}, Awadhi/Bhojpuri={ab_cnt}, Inst1035={inst_cnt}, AlpacaHi={alp_hi}, "
        f"AlpacaHg={alp_hg}, DollyHi={dolly_hi}, HinglishConv={hg_conv}, HinglishInt={hg_int}, "
        f"HindiProse={hi_news}, TuneASRVariants={tune_aug_cnt}, Total={len(items)}"
    )
    return items


if __name__ == "__main__":
    its = build_external()
    mb = round(os.path.getsize(OUT_PATH) / (1024 * 1024), 2)
    print(f"Saved {len(its)} validated external tune augmentation items ({mb} MB) -> {OUT_PATH}")
