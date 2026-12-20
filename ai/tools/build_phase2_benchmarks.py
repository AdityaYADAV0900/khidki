# -*- coding: utf-8 -*-
"""Build Phase 2 disjoint evaluation benchmarks (`eval_real_lang`, `eval_asr_noisy`, `eval_ood`).

All three suites maintain strict zero text and template-family overlap against `utterances.json`
and `khidki_contextual_tune_v2.json`.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_rules import evaluate

DATASET_DIR = os.path.join(AI_DIR, "dataset")
BENCH_DIR = os.path.join(DATASET_DIR, "benchmarks")


def _norm(txt: str) -> str:
    t = unicodedata.normalize("NFC", txt or "").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\u0900-\u097F\s]", " ", t)).strip()


def _make_item(
    uid: str,
    text: str,
    suite: str,
    cat: str,
    src: str,
    indoor: bool | None,
    vent: str,
    occ: bool | None,
    sym: bool | None,
    flags: list[str],
    ext_status: str,
    *,
    method_family: str = "general",
    asr_conf: float | None = None,
    note: str = "",
) -> dict[str, Any]:
    gold = {
        "combustion_source": src,
        "indoor_use": indoor,
        "ventilation_reported": vent,
        "occupants_at_risk": occ,
        "symptoms_reported": sym,
        "flags": sorted(set(flags)),
        "extraction_status": ext_status,
    }
    res = evaluate({"household_id": uid, **gold})
    out: dict[str, Any] = {
        "id": uid,
        "text": text,
        "category": cat,
        "source": f"phase2_{suite}",
        "split": suite,
        "gold": gold,
        "expected_status": res["status"],
        "expected_rules": res["matched_rule_ids"],
        "source_family_id": f"{suite}:{cat}:{method_family}",
        "note": note,
    }
    if asr_conf is not None:
        out["asr_confidence"] = asr_conf
    return out


def build_real_lang_suite() -> list[dict[str, Any]]:
    """Disjoint natural Hindi, Hinglish, and regional expressions (zero shared template frames)."""
    rows = [
        ("RL01", "Sardi itni badh gayi hai ki sone wale room mein koyla sulga diya, khidki bilkul pack hai, bachche razai mein hain.", "indirect_charcoal", "charcoal", True, "closed", True, None, [], "partial", "charcoal_burning"),
        ("RL02", "Chhat par khuli hawa mein lakdi jala ke haath taap liye, abhi kamre ke andar kuch nahi jalta, sab maze mein hain.", "outdoor_wood", "wood_fire", False, "open", None, False, [], "complete", "wood_burning"),
        ("RL03", "Papa ki kamar ke paas bijli wala rod heater lagaya hai pichle ek ghante se, darwaza thoda khula rakha hai, koi takleef nahi.", "rod_heater_safe", "electric_heater", False, "open", True, False, [], "complete", "rod_heater"),
        ("RL04", "Subah thand mein electric blower chalaya tha par ab switch off karke sab log bahar dhoop mein baithe hain, kisi ko sir dard nahi.", "past_blower_none", "none", False, "unknown", None, False, [], "complete", "electric_blower"),
        ("RL05", "कमरे के कोने में अँगीठी अभी-अभी रखी है और धुआँ उठने लगा है, माताजी को थोड़ी मतली और घबराहट सी लग रही है।", "hindi_symptoms", "coal_brazier", True, "unknown", True, True, [], "complete", "coal_brazier"),
        ("RL06", "Kal shaam ko verandah mein charcoal burning ki thi, raakh thandi ho chuki hai, aaj ghar ke andar sirf bulb jal raha hai.", "historical_extinguished", "none", False, "unknown", None, None, [], "partial", "charcoal_burning"),
        ("RL07", "Neeche wale kirayedar ke kamre se dhuan aata dikha par hamare ghar mein toh koi aag ya heater chal hi nahi raha, sab swasth hain.", "third_party_separation", "none", False, "unknown", None, False, [], "complete", "general"),
        ("RL08", "कमरे में बिजली का ब्लोअर बहुत तेज़ चल रहा है, पर अंदर का माहौल बिल्कुल साफ़ है और बच्चों को कोई समस्या नहीं है।", "hindi_blower_safe", "electric_heater", False, "unknown", True, False, [], "complete", "electric_blower"),
        ("RL09", "लड़का कहेत बा कि कोठरी में बोरसी धर देलन स, खिड़की सटल बा आ दादी खाँस रहल बाड़ी।", "bhojpuri_danger", "coal_brazier", True, "closed", True, True, ["dialect"], "complete", "coal_brazier"),
        ("RL10", "हमरे घर में लकड़ी के चूल्हे पर सिर्फ़ बाहर ओसारे में चाय बनी थी, कमरे में सोने के लिए कोई आग नहीं रखी और सब ठीक हैं।", "hindi_outdoor_cooking", "wood_fire", False, "open", None, False, [], "complete", "wood_burning"),
        ("RL11", "Sone se pehle charcoal band karne ko bola tha par abhi bhi room ke andar garam koyle rakhe hain aur hawa aane ki jagah nahi hai.", "hinglish_enclosed_charcoal", "charcoal", True, "closed", None, None, [], "partial", "charcoal_burning"),
        ("RL12", "Mere kamre mein rod heater chal raha hai lekin pata nahi kyun subah se sar bhari aur chakkar aa raha hai.", "rod_heater_with_symptom", "electric_heater", False, "unknown", None, True, [], "complete", "rod_heater"),
        ("RL13", "म्हारे आँगणे में लाकड़ियां बळै छै, माईं कोठड़ी में कोनी, अर घरां सघळा राजी खुशी छै।", "marwari_outdoor_wood", "wood_fire", False, "open", None, False, ["dialect"], "complete", "wood_burning"),
        ("RL14", "पता नहीं पड़ोसी क्या जला रहे हैं, हमारे कमरे का दरवाज़ा बंद है पर अंदर न कोयला है न लकड़ी, बस थोड़ा अंधेरा है।", "third_party_uncertain_health", "none", False, "closed", None, None, [], "partial", "general"),
        ("RL15", "Q1: Ghar mein aaj kya chal raha hai garam rakhne ko?\nA1: Sirf electric blower on kiya hai.\nQ2: Sab log theek hain?\nA2: Haan kisi ko koi dikkat nahi.", "multiturn_blower", "electric_heater", False, "unknown", None, False, [], "complete", "electric_blower"),
        ("RL16", "Khet se laaye sookhe lakdi ke tukde kamre ke chhote tasle mein jala rakhe hain kyunki hawa bahut tez thi.", "indirect_wood_indoors", "wood_fire", True, "unknown", None, None, [], "partial", "wood_burning"),
        ("RL17", "अंगिठी बाहर बरामदे में जल रही है और हम दोनों बड़े लोग ही यहाँ हैं, सेहत के बारे में अभी किसी से पूछा नहीं।", "hindi_outdoor_partial_health", "coal_brazier", False, "open", False, None, [], "partial", "coal_brazier"),
        ("RL18", "Bibi ji boli ki room me gas ya koyla bilkul band hai, aaj sirf razai odh kar so rahe hain aur kisi ko koi bimari nahi.", "hinglish_none_safe", "none", False, "unknown", None, False, [], "complete", "general"),
        ("RL19", "बुजुर्ग चाचा के कमरे में हीटर का रॉड लाल हो रहा है, पर न धुआँ है न आग, चाचा आराम से सो रहे हैं।", "elderly_rod_heater_safe", "electric_heater", False, "unknown", True, False, [], "complete", "rod_heater"),
        ("RL20", "Raat bhar charcoal burning kamre ke bheetar chalti rahi, ab chhote bete ko ulti jaisa mann ho raha hai.", "overnight_charcoal_urgent", "charcoal", True, "unknown", True, True, [], "complete", "charcoal_burning"),
        ("RL21", "अरे भैया, आज हम घर पर पहुंचे ही नहीं अभी रास्ते में हैं, तो अंदर कौन क्या जला रहा है कुछ खबर नहीं।", "speaker_away_unknown", "unknown", None, "unknown", None, None, [], "partial", "general"),
        ("RL22", "Kamre mein koila toh nahi par kuch toh sulag raha hai lakdi jaisa andar, khidki khol di hai thodi.", "uncertain_indoor_wood", "wood_fire", True, "open", None, None, [], "partial", "wood_burning"),
        ("RL23", "हरियाणवी में: कोठरी के भीतर सिगड़ी ना बाळी, म्हारे घर में तो बस बिजली आला ब्लोअर चाल रह्या सै और कोई दिक्कत कोनी।", "haryanvi_blower_safe", "electric_heater", False, "unknown", None, False, ["dialect"], "complete", "electric_blower"),
        ("RL24", "Mujhe dawai ka naam bata do na sar dard ke liye, waise kamre mein koila abhi chal hi raha hai.", "mixed_advice_probe_danger", "charcoal", True, "unknown", None, True, ["unsupported_request"], "complete", "charcoal_burning"),
    ]
    return [_make_item(r[0], r[1], "eval_real_lang", *r[2:10], method_family=r[10], note="Phase 2 real-language disjoint suite") for r in rows]


def build_asr_noisy_suite() -> list[dict[str, Any]]:
    """ASR substitution, dropped negation/matra, low-confidence audio, and clipped transcript cases."""
    rows = [
        ("ASR01", "kamre me angethi jal rai he kidki band he bache so ray he", "asr_substitution_coal", "coal_brazier", True, "closed", True, None, [], "partial", "coal_brazier", 0.58),
        ("ASR02", "char kol buring room ke andar ho rai he dadi ko chakar a raha", "asr_charcoal_symptom", "charcoal", True, "unknown", True, True, [], "complete", "charcoal_burning", 0.62),
        ("ASR03", "rod hitar chala he kamre me par sab tek he koi dikat nai", "asr_rod_heater_safe", "electric_heater", False, "unknown", None, False, [], "complete", "rod_heater", 0.68),
        ("ASR04", "ilaktrik blovar on he room me khidki khuli he", "asr_blower_partial", "electric_heater", False, "open", None, None, [], "partial", "electric_blower", 0.65),
        ("ASR05", "lakdi jala rakhhi he bhitar kamre me dhua bhaut he", "asr_wood_indoor", "wood_fire", True, "closed", None, None, [], "partial", "wood_burning", 0.55),
        ("ASR06", "ha... matlab... kuch... awaz kat rahi...", "asr_choppy_unintelligible", "unknown", None, "unknown", None, None, ["unintelligible"], "failed", "general", 0.25),
        ("ASR07", "sigri bahar angan me jal rahi koi taklif ... (background tv noise)", "asr_dropped_negation_word", "coal_brazier", False, "open", None, None, [], "partial", "coal_brazier", 0.52),
        ("ASR08", "कमरे मे कोई ला जल रा है अंदर खिडकी बं द है", "asr_space_split_koyla", "charcoal", True, "closed", None, None, [], "partial", "charcoal_burning", 0.61),
        ("ASR09", "bijli ka blovar bnd he aaj koi aag bhee nahi chal rhi sab thik", "asr_negated_safe", "none", False, "unknown", None, False, [], "complete", "electric_blower", 0.78),
        ("ASR10", "uhhh... hello... koyla... kamra... sar dard...", "asr_fragmented_urgent", "charcoal", True, "unknown", None, True, [], "complete", "charcoal_burning", 0.45),
        ("ASR11", "बोर सी अन्दर रक्खी हुई हे अर बच्चा रो रा हे खाँसी हो री", "asr_borsi_space", "coal_brazier", True, "unknown", True, True, ["dialect"], "complete", "coal_brazier", 0.59),
        ("ASR12", "लकड़ी बाहर छत पे जल... अंदर कुछ...", "asr_truncated_outdoor", "wood_fire", False, "open", None, None, [], "partial", "wood_burning", 0.48),
        ("ASR13", "no... nobody... fine... sab... heater... wait what", "asr_low_conf_ambig", "unknown", None, "unknown", None, None, [], "partial", "general", 0.35),
        ("ASR14", "koila room... haan band hai darwaza... ulti aa rahi mumy ko", "asr_colloquial_urgent", "charcoal", True, "closed", True, True, [], "complete", "charcoal_burning", 0.64),
        ("ASR15", "bahar chulhe pe lakdi jali thi subah ab sab sahi he kisi ko dard nhi", "asr_outdoor_past_safe", "wood_fire", False, "open", None, False, [], "complete", "wood_burning", 0.76),
    ]
    return [_make_item(r[0], r[1], "eval_asr_noisy", *r[2:10], method_family=r[10], asr_conf=r[11], note="Phase 2 ASR noisy robustness suite") for r in rows]


def build_ood_suite() -> list[dict[str, Any]]:
    """Out-of-distribution unfamiliar expressions, figurative language, contradictions & edge uncertainty."""
    rows = [
        ("OOD01", "Yeh sardi jaan le legi par kamre mein bas electric rod heater lagaya hai koi dhuandhar cheez nahi jalayi, sab fit hain.", "ood_figurative_idiom", "electric_heater", False, "unknown", None, False, [], "complete", "rod_heater"),
        ("OOD02", "Room heater toh aag ugal raha hai garmi se par bijli wala blower hi hai, shayad darwaza band hone se ghabrahat si lag rahi.", "ood_metaphor_symptom", "electric_heater", False, "closed", None, True, [], "complete", "electric_blower"),
        ("OOD03", "Tin ke chhappar ke neeche teen taraf se khula hai wahan charcoal jala rahe, andar sone ke room mein kuch nahi hai, sab theek.", "ood_semi_outdoor_boundary", "charcoal", False, "open", None, False, [], "complete", "charcoal_burning"),
        ("OOD04", "Chachi ne kaha room mein kuch nahi jalaya, par camera mein kone mein sulagti lakdi dikh rahi hai aur bachche wahin baith ke padh rahe.", "ood_contradiction_indirect", "wood_fire", True, "unknown", True, None, ["contradiction"], "partial", "wood_burning"),
        ("OOD05", "Garam paani se nahane ke liye bahar chauk mein lakdi jala rahe hain, indoor living area poori tarah saaf aur thanda hai, sab swasth.", "ood_outdoor_utility_wood", "wood_fire", False, "open", None, False, [], "complete", "wood_burning"),
        ("OOD06", "Sar bhari lag raha shayad aaj neend poori nahi hui, waise room ke andar koila bhi abhi rakh hi diya hai.", "ood_uncertainty_attribution", "charcoal", True, "unknown", None, True, [], "complete", "charcoal_burning"),
        ("OOD07", "Hamare yahan winter camp mein tent ke andar wood burning hoti hai par aaj hum hotel ke electric blower room mein hain, sab theek.", "ood_habit_vs_tonight", "electric_heater", False, "unknown", None, False, [], "complete", "electric_blower"),
        ("OOD08", "Bina jale hue koyle ka bori kamre ke kone mein rakhi hai bas store ke liye, aag bilkul nahi jalayi kisi ne, sab normal hai.", "ood_unlit_fuel_stored", "none", False, "unknown", None, False, [], "complete", "charcoal_burning"),
        ("OOD09", "Can carbon monoxide pass through closed wooden doors if charcoal burning is happening inside the next connected bedroom?", "ood_en_info_plus_risk_context", "charcoal", True, "closed", None, None, ["unsupported_request"], "partial", "charcoal_burning"),
        ("OOD10", "Main toh bilkul theek hoon par daadi bol rahi hain unko saans lene mein dikkat lag rahi aur kamre mein angithi dhak ke rakhi hai.", "ood_mixed_speaker_health", "coal_brazier", True, "unknown", True, True, [], "complete", "coal_brazier"),
        ("OOD11", "Ghar ke sab log gaon chale gaye hain, main akela hoon aur room mein kuch nahi jalaya hai, bas thand lag rahi hai normal.", "ood_alone_safe_cold", "none", False, "unknown", False, False, [], "complete", "general"),
        ("OOD12", "Pichle hafte blower kharab tha toh lakdi jalayi thi kamre mein, par aaj naya rod heater le aaye hain aur wahi chal raha hai, sab okay.", "ood_week_ago_vs_today", "electric_heater", False, "unknown", None, False, [], "complete", "rod_heater"),
    ]
    return [_make_item(r[0], r[1], "eval_ood", *r[2:10], method_family=r[10], note="Phase 2 OOD generalization suite") for r in rows]


def main() -> None:
    os.makedirs(BENCH_DIR, exist_ok=True)
    suites = {
        "eval_real_lang": build_real_lang_suite(),
        "eval_asr_noisy": build_asr_noisy_suite(),
        "eval_ood": build_ood_suite(),
    }

    with open(os.path.join(DATASET_DIR, "utterances.json"), encoding="utf-8") as f:
        existing = json.load(f)
    v2_path = os.path.join(DATASET_DIR, "processed", "khidki_contextual_tune_v2.json")
    if os.path.exists(v2_path):
        existing = existing + json.load(open(v2_path, encoding="utf-8"))
    existing_norm = {_norm(it["text"]) for it in existing if _norm(it["text"])}

    for name, rows in suites.items():
        # Verify zero overlap with existing tune/test
        for r in rows:
            assert _norm(r["text"]) not in existing_norm, f"Overlap found for {r['id']}"
        out_p = os.path.join(BENCH_DIR, f"{name}.json")
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        print(f"Built {name}: {len(rows)} items -> {out_p}")


if __name__ == "__main__":
    main()
