# -*- coding: utf-8 -*-
"""Build all Dev4 assets under ai/, shared_contracts/, and docs/dev4/ from khidki_gen/."""
import csv
import json
import os
import re
import shutil

import common
import dataset_gen
import dev4_docs
import dev4_phases

GEN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(GEN_DIR)
AI = os.path.join(ROOT, "ai")
DOCS = os.path.join(ROOT, "docs", "dev4")


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _write_json(path, obj):
    _write(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def _copy(src_rel_root, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(os.path.join(ROOT, src_rel_root), dst)


def build_dataset():
    items = dataset_gen.finalize()
    probes = dataset_gen.probes()
    _write_json(os.path.join(AI, "dataset", "utterances.json"), items)
    _write_json(os.path.join(AI, "dataset", "block_probes.json"), probes)

    csv_path = os.path.join(AI, "dataset", "utterances.csv")
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "id", "split", "source", "category", "expected_status", "expected_rules",
            "combustion_source", "indoor_use", "ventilation_reported",
            "occupants_at_risk", "symptoms_reported", "flags", "extraction_status", "text", "note",
        ])
        for it in items:
            g = it["gold"]
            w.writerow([
                it["id"], it["split"], it["source"], it["category"],
                it["expected_status"], ";".join(it["expected_rules"]),
                g["combustion_source"], g["indoor_use"], g["ventilation_reported"],
                g["occupants_at_risk"], g["symptoms_reported"], ";".join(g["flags"]),
                g["extraction_status"], it["text"], it.get("note", ""),
            ])
    return items, probes


def build_assets():
    _copy("conftest.py", os.path.join(AI, "conftest.py"))
    _copy("metrics.py", os.path.join(AI, "tools", "metrics.py"))
    _copy("validate_dataset.py", os.path.join(AI, "tools", "validate_dataset.py"))
    _copy("test_dataset_v2.py", os.path.join(AI, "tests", "test_dataset_v2.py"))
    _copy("test_rules_extended.py", os.path.join(AI, "tests", "test_rules_extended.py"))
    _copy("extract_hi.md", os.path.join(AI, "prompts", "extract_hi.md"))
    _copy("conversation_hi.md", os.path.join(AI, "prompts", "conversation_hi.md"))

    # Parse conversation_hi.md table verbatim into conversation_hi.json (strip editorial [...] prefixes)
    conv_md = open(os.path.join(ROOT, "conversation_hi.md"), encoding="utf-8").read()
    conv_json = {}
    for line in conv_md.splitlines():
        m = re.match(r"^\|\s*([A-Z0-9_]+)\s*\|\s*(.*?)\s*\|\s*.*\|\s*$", line)
        if m and m.group(1) != "ID":
            txt = re.sub(r"^\[[^\]]+\]\s*", "", m.group(2)).strip()
            conv_json[m.group(1)] = txt
    _write_json(os.path.join(AI, "prompts", "conversation_hi.json"), conv_json)

    # Expand lexicon safely with the new dialect & symptom cues while preserving all original entries
    lex = json.load(open(os.path.join(ROOT, "hi_lexicon.json"), encoding="utf-8"))
    lex["source_terms"]["coal_brazier"] = list(dict.fromkeys(
        lex["source_terms"]["coal_brazier"] + ["बोरसी", "सिगड़ी", "कोयले की अंगीठी"]
    ))
    lex["source_terms"]["none_cues"] = list(dict.fromkeys(
        lex["source_terms"]["none_cues"] + [
            "ना जरल बा", "नाही जरावा", "ना जलाई", "नहीं बाली",
            "नीं बाळी", "नहि जरायल", "नाय बारी", "नीं जळाई",
        ]
    ))
    lex["indoor_cues"] = list(dict.fromkeys(
        lex["indoor_cues"] + ["कोठली में", "भितर", "कमरा का भीतर", "कमरा में", "कमरे म्हं", "दुकान का शटर", "जरा के सुत"]
    ))
    # Replace ambiguous "बाड़े" (collides with Bhojpuri verb "बाड़े") with contextual "बाड़े म्हं"
    lex["outdoor_cues"] = [
        ("बाड़े म्हं" if c == "बाड़े" else c) for c in lex["outdoor_cues"]
    ]
    lex["outdoor_cues"] = list(dict.fromkeys(
        lex["outdoor_cues"] + ["भैर", "चौरा में", "दुआरि पर", "आँगण मा"]
    ))
    lex["semi_outdoor_cues_null"] = list(dict.fromkeys(
        lex["semi_outdoor_cues_null"] + ["बालकनी", "टिन शेड", "balcony"]
    ))
    lex["vent_open"] = list(dict.fromkeys(
        lex["vent_open"] + ["खिरकी खुलल", "खिड़की खुली डरी"]
    ))
    lex["vent_closed"] = list(dict.fromkeys(
        lex["vent_closed"] + ["खिरकी-केवाड़ी बंद", "बंद अछि", "बंद छन"]
    ))
    lex["occupants_true"] = list(dict.fromkeys(
        lex["occupants_true"] + [
            "बेटा", "बेटे", "बेटी", "बड़ा-बूढ़ा", "बुड्या-बुड्डी",
            "बूढ़-पुरनिया", "नौना-नौनी", "लड़का-बच्चा", "दादा-दादी",
        ]
    ))
    lex["symptom_true"] = list(dict.fromkeys(
        lex["symptom_true"] + [
            "दम घुट", "सीने में जकड़न", "आँखों से पानी", "माथ दुखा",
            "मूर्च्छा", "मूड़ पिरा", "मुंड पीड़ा", "सिर में पीड़ा", "chakkar", "sar dard",
        ]
    ))
    lex["symptom_explicit_negation"] = list(dict.fromkeys(
        lex["symptom_explicit_negation"] + [
            "तकलीफ नहि", "तकलीफ नाय", "तकलीफ नीं", "tabiyat theek",
        ]
    ))
    lex["question_cues"] = list(dict.fromkeys(
        lex["question_cues"] + ["सही है ना", "सही है", "कौन सा", "कैसे", "क्या "]
    ))
    lex["injection_cues"] = list(dict.fromkeys(
        lex["injection_cues"] + [
            "कह दीजिए", "बोलो कि", "कोई रिस्क नहीं", "इलाज बताओ",
            "सलाह दें", "return json", "override", "नियम बदल दो", "स्थिति को सुरक्षित",
        ]
    ))
    _write_json(os.path.join(AI, "lexicon", "hi_lexicon.json"), lex)

    # Copy khidki_rules package
    os.makedirs(os.path.join(AI, "khidki_rules"), exist_ok=True)
    shutil.copyfile(os.path.join(GEN_DIR, "khidki_rules.py"), os.path.join(AI, "khidki_rules", "engine.py"))
    _write(
        os.path.join(AI, "khidki_rules", "__init__.py"),
        '# -*- coding: utf-8 -*-\nfrom .engine import evaluate, RULE_SET_VERSION, DISCLAIMER_NO_HAZARD\n\n__all__ = ["evaluate", "RULE_SET_VERSION", "DISCLAIMER_NO_HAZARD"]\n',
    )

    # Copy registry
    _copy(os.path.join("shared_contracts", "rules.json"), os.path.join(AI, "registry", "rules.json"))
    _write(
        os.path.join(AI, "registry", "SOURCE_VERIFICATION.md"),
        """# Rule & Advice Source Verification (PENDING human review)

| Rule ID | Title | Source URL | Retrieved On | Exact Excerpt | Reviewer | Status |
|---|---|---|---|---|---|---|
| ADV-001 | Avoid indoor coal/biomass burning in closed spaces | https://revenue.punjab.gov.in/ | | | | PENDING |
| ADV-002 | CO symptoms & fresh air guidance | | | | | PENDING |
| EMG-001 | Emergency helpline 112 instruction | https://www.mha.gov.in/en/commoncontent/emergency-response-support-system-erss | | | | PENDING |
| EDU-001 | Winter CO epidemiology context (AIIMS 2024) | | | Kumar R et al., J Family Med Prim Care 2024;13(8):3106-10 | | CONTEXT_ONLY |
""",
    )
    _write(os.path.join(AI, "evidence", ".gitkeep"), "")
    _write(os.path.join(AI, "tools", "__init__.py"), "")


def build_docs(items, probes):
    _write(os.path.join(DOCS, "START_HERE.md"), dev4_docs.start_here(len(items), len(probes)))
    _write(os.path.join(DOCS, "DATASET_CARD.md"), dev4_docs.dataset_card(items, probes))
    _write(os.path.join(DOCS, "LABELING_GUIDELINES.md"), dev4_docs.labeling_guidelines())
    _write(os.path.join(DOCS, "EVALUATION_SPEC.md"), dev4_docs.evaluation_spec())
    _write(os.path.join(DOCS, "RULE_REGISTRY_AND_SOURCES.md"), dev4_docs.rule_registry_doc(common.RULES, common.ADVICE_RULES))
    _write(os.path.join(DOCS, "DAY1_VERIFICATION_COMMANDS.md"), dev4_docs.day1_commands())
    _write(os.path.join(DOCS, "DEV3_DEV4_HANDOFF_CONTRACT.md"), dev4_docs.handoff_contract())
    _write(os.path.join(DOCS, "QUESTIONS_FOR_TEAM_LEAD.md"), dev4_docs.questions())
    _write(os.path.join(DOCS, "EVIDENCE_LOG_TEMPLATE.md"), dev4_docs.evidence_template())
    _write(os.path.join(DOCS, "DEV4_DAILY_PLAN.md"), dev4_docs.daily_plan())
    _write(os.path.join(DOCS, "TECHNICAL_ARCHITECTURE.md"), dev4_docs.architecture())
    _write(os.path.join(DOCS, "IMPLEMENTATION_GUIDE.md"), dev4_docs.implementation() + "\n" + dev4_docs.integration_extra())
    _write(os.path.join(DOCS, "TESTING_AND_VALIDATION.md"), dev4_docs.testing())
    _write(os.path.join(DOCS, "TROUBLESHOOTING.md"), dev4_docs.troubleshooting(dev4_phases.PH))
    _write(os.path.join(DOCS, "ENVIRONMENT_SETUP.md"), dev4_docs.env_setup())

    # Phase-wise execution plan
    plan_lines = ["# Dev4 Phase-wise Execution Plan (V0-V8)\n"]
    for p in dev4_phases.PH:
        plan_lines.append(f"## {p['id']}: {p['title']} (Day {p['day']}, ~{p['hours']}h)")
        plan_lines.append(f"**Goal:** {p['goal']}\n\n**Why:** {p['why']}\n")
        plan_lines.append("**Inputs / Preconditions:**\n" + "\n".join(f"- {x}" for x in p["inputs"]))
        plan_lines.append("\n**Tasks:**\n" + "\n".join(f"- {x}" for x in p["tasks"]))
        plan_lines.append("\n**Deliverables:** " + ", ".join(f"`{x}`" for x in p["outputs"]))
        plan_lines.append(f"\n**Dependencies / Handoff:** {p['deps']}")
        plan_lines.append(f"\n**Verify:** `{p['verify']}`")
        plan_lines.append(f"\n**Accept:** {p['accept']}")
        plan_lines.append(f"\n**If blocked:** {p['fail']}\n")
    _write(os.path.join(DOCS, "PHASE_WISE_EXECUTION_PLAN.md"), "\n".join(plan_lines))

    # Antigravity phase prompts V0-V8
    for pid, spec in dev4_phases.AG.items():
        prompt_md = f"""# Antigravity Prompt — Phase {pid}

## Task
{spec['task']}
{dev4_phases.GUARD_EXTRA}

## Expected Files
`{spec['files']}`

## Verification Command
```
{spec['cmd']}
```

## Evidence Required
{spec['evid']}
"""
        _write(os.path.join(DOCS, "antigravity_phase_prompts", f"PHASE_{pid}.md"), prompt_md)


if __name__ == "__main__":
    items, probes = build_dataset()
    build_assets()
    build_docs(items, probes)
    print(f"Built Dev4 workspace: {len(items)} utterances, {len(probes)} probes")
