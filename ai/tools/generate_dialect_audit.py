# -*- coding: utf-8 -*-
"""Generate a native-speaker dialect audit sheet (ai/evidence/label_review.md) across all 8 dialects."""
import os
import sys

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.dataset import load_items

DIALECT_CUES = {
    "bhojpuri": ["जरत बा", "बाड़े", "नइखे", "बानी", "सुतल"],
    "awadhi": ["लरिका", "दुआरे", "कोठरी मा", "नाही", "मूड़ पिरात"],
    "haryanvi": ["चाल री सै", "म्हारी", "म्हं", "छोरे", "कोनी"],
    "punjabi": ["असी", "विहड़े", "नूं", "बालदे", "रेया ए"],
    "marwari": ["बळ री", "छै", "टाबर", "बाळां", "म्हे", "बारै"],
    "maithili": ["अछि", "दुआरि", "ककरो", "जरि रहल", "कोठली"],
    "bundeli": ["बर रही", "चौरा", "नाय", "रए हैं", "लड़का-बच्चा"],
    "garhwali": ["बळीं च", "भितर", "भैर", "घौर मा", "नौना"],
}


def main() -> None:
    items = load_items()
    lines = [
        "# Native-Speaker Dialect & Label Audit Sheet",
        "",
        "**Status:** `PENDING_NATIVE_REVIEW` (requires human native speakers for each dialect below).",
        "Instructions: Check whether the Hindi/dialect phrasing sounds natural, whether gold fields match `LABELING_GUIDELINES.md`, and note suggested corrections without editing `utterances.json` directly (send confirmed fixes via Dev1).",
        "",
        "| ID | Dialect (Heuristic) | Split | Utterance | Gold (`src / indoor / occ / sym`) | Native Speaker Verdict | Notes |",
        "|---|---|---|---|---|---|---|",
    ]
    per_dl = {k: 0 for k in DIALECT_CUES}
    for it in items:
        if "dialect" not in it["gold"].get("flags", []):
            continue
        txt = it["text"]
        matched_dl = next((dl for dl, cues in DIALECT_CUES.items() if any(c in txt for c in cues)), None)
        if matched_dl and per_dl[matched_dl] < 4:
            per_dl[matched_dl] += 1
            g = it["gold"]
            gs = f"{g['combustion_source']} / {g['indoor_use']} / {g['occupants_at_risk']} / {g['symptoms_reported']}"
            lines.append(f"| `{it['id']}` | {matched_dl} | {it['split']} | {txt} | `{gs}` | `[ ] OK  [ ] Fix` | |")

    out = os.path.join(AI_DIR, "evidence", "label_review.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote native-speaker audit sheet ({sum(per_dl.values())} sampled dialect items) -> {out}")


if __name__ == "__main__":
    main()
