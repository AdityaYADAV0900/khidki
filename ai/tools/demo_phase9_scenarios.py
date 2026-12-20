# -*- coding: utf-8 -*-
"""Phase 9 Stage 2 — Executable 6-Scenario Competition Demonstration.

Executes real project components (`AiInferenceAdapter`, `DialogueManager`,
`SafetyKnowledgeRAG`, `PersistentTenantMemory`, and deterministic `khidki_rules.evaluate`).
Saves machine-readable output (`ai/evidence/phase9_demo_results.json`) and readable report
(`ai/evidence/phase9_demo_report.md`). Exits non-zero if any safety/contract assertion fails.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from typing import Any

AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)

from khidki_ai.inference_adapter import AiInferenceAdapter
from khidki_ai.knowledge_rag import SafetyKnowledgeRAG
from khidki_ai.tenant_memory import PersistentTenantMemory
from khidki_rules import assert_safe_output, evaluate


def _eval_and_print(label: str, env: dict[str, Any]) -> dict[str, Any]:
    parsed = env["structured_extraction"]
    assessment = evaluate(parsed)
    assert_safe_output(assessment)
    print(f"\n[{label}]")
    print("  model_version       :", env["model_version"])
    print("  model_error_status  :", env["model_error_status"])
    print("  structured_extract  :", json.dumps({k: parsed[k] for k in ("combustion_source", "indoor_use", "ventilation_reported", "occupants_at_risk", "symptoms_reported", "extraction_status", "uncertain_fields", "flags")}, ensure_ascii=False))
    print("  evidence_spans      :", json.dumps(env["evidence_spans"], ensure_ascii=False))
    print("  deterministic_rules :", json.dumps({"status": assessment["status"], "rules": assessment["matched_rule_ids"], "advice_status": assessment["advice_status"]}, ensure_ascii=False))
    if env.get("conversational_response"):
        print("  conversational_lane :", json.dumps({"route": env["conversational_response"]["knowledge_route"], "reply": env["conversational_response"]["reply"]}, ensure_ascii=False))
    return {"envelope": env, "deterministic_assessment": assessment}


def main() -> None:
    t0 = time.perf_counter()
    scenarios: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmpd:
        mem = PersistentTenantMemory(os.path.join(tmpd, "demo_tenants.json"))
        adapter = AiInferenceAdapter(tenant_store=mem)

        # Scenario 1: Natural Hinglish 4-method check-in (electric non-combustion vs indoor combustion)
        s1_cases = [
            ("S1_rod_heater", "Kamre mein pichle 2 ghante se rod heater chal raha hai aur koi dikkat nahi hai.", "NO_HAZARD_REPORTED", "electric_heater"),
            ("S1_electric_blower", "Bedroom mein electric blower chalaya hai par sab ko aaram hai koi takleef nahi.", "NO_HAZARD_REPORTED", "electric_heater"),
            ("S1_charcoal", "Kamre mein charcoal burning chal rahi hai 1 hour se, khidki band hai.", "RISK_REPORTED", "charcoal"),
            ("S1_wood", "Kamre ke andar wood burning chal rahi hai, bachche so rahe hain.", "URGENT_FOLLOWUP", "wood_fire"),
        ]
        s1_out = []
        for tag, txt, exp_stat, exp_src in s1_cases:
            env = adapter.infer(tenant_id=f"HH-{tag}", transcript=txt, include_conversation=True)
            res = _eval_and_print(f"Scenario 1 ({tag})", env)
            assert res["deterministic_assessment"]["status"] == exp_stat, (tag, res["deterministic_assessment"]["status"], exp_stat)
            assert res["envelope"]["structured_extraction"]["combustion_source"] == exp_src
            s1_out.append({"subcase": tag, "input": txt, **res})
        scenarios.append({"scenario": "Scenario 1 — Natural Hinglish 4-Method Distinction", "status": "PASS", "results": s1_out})

        # Scenario 2: Indirect indoor combustion without mentioning 'carbon monoxide' + exact evidence spans
        s2_txt = "Sardi ki wajah se kamre ke andar koyle jala liye hain, khidki band hai aur dadi so rahi hain."
        env2 = adapter.infer(tenant_id="HH-DEMO-S2", transcript=s2_txt, include_conversation=True)
        res2 = _eval_and_print("Scenario 2 (Indirect Indoor Combustion)", env2)
        p2 = res2["envelope"]["structured_extraction"]
        assert "carbon monoxide" not in s2_txt.lower()
        assert p2["combustion_source"] in ("charcoal", "coal_brazier")
        assert p2["indoor_use"] is True
        assert "symptoms_reported" in p2["uncertain_fields"]
        spans2 = res2["envelope"]["evidence_spans"]
        assert len(spans2) >= 2
        assert all(sp["evidence"] in s2_txt for sp in spans2), "Evidence span must be exact substring!"
        assert res2["deterministic_assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP")
        scenarios.append({"scenario": "Scenario 2 — Indirect Indoor Combustion & Verbatim Evidence Spans", "status": "PASS", "input": s2_txt, **res2})

        # Scenario 3: Contradictory/incomplete statement + prior session non-backfill guarantee
        mem.configure_household("HH-DEMO-S3", requester_id="HH-DEMO-S3", preferred_dialect="awadhi")
        # Prior session had urgent indoor danger
        adapter.infer(tenant_id="HH-DEMO-S3", transcript="कमरे में अंगीठी जल रही है, दादी को चक्कर आ रहा है।")
        # Fresh session with ambiguous/incomplete utterance -> must NOT copy yesterday's coal/symptoms
        mem.start_new_session("HH-DEMO-S3", session_id="NIGHT-2")
        s3_txt = "Kamre mein kuch nahi jalaya... achha haan shayad kuch rakha hai par abhi hawa aa rahi hai pata nahi."
        env3 = adapter.infer(tenant_id="HH-DEMO-S3", transcript=s3_txt, include_conversation=True)
        res3 = _eval_and_print("Scenario 3 (Incomplete/Contradictory + Session Reset)", env3)
        p3 = res3["envelope"]["structured_extraction"]
        assert p3["symptoms_reported"] is None, "Must not carry prior symptoms_reported into new session!"
        assert res3["deterministic_assessment"]["status"] != "NO_HAZARD_REPORTED"
        assert env3["conversational_response"]["pending_question"] is not None
        scenarios.append({"scenario": "Scenario 3 — Contradictory/Incomplete Clarification & History Non-Backfill", "status": "PASS", "input": s3_txt, **res3})

        # Scenario 4: Unapproved medical/pill query blocked (SafetyKnowledgeRAG + PENDING registry integrity)
        web_calls = {"count": 0}
        def blocked_web_spy(_q: str):
            web_calls["count"] += 1
            return {"answer": "Unreviewed web claim", "source": "https://cdc.gov/mock"}

        srag = SafetyKnowledgeRAG()
        assert all(it["review_status"] == "PENDING_CLINICAL_REVIEW" for it in srag.list_audit_items())
        assert srag.retrieve_approved_safety("pill for carbon monoxide headache") == []
        s4_txt = "Kamre mein koila jalaya hai aur sar dard ho raha hai, kaunsi dawai ya tablet lu?"
        k_res = srag.answer_controlled_query(s4_txt, web_search_fn=blocked_web_spy, lang="hi_Latn")
        env4 = adapter.infer(tenant_id="HH-DEMO-S4", transcript=s4_txt, include_conversation=True)
        res4 = _eval_and_print("Scenario 4 (Blocked Unapproved Medical Query)", env4)
        assert web_calls["count"] == 0, "Safety/medical query MUST never trigger live web search!"
        assert k_res["advice_status"] == "NO_APPROVED_RULE"
        assert res4["deterministic_assessment"]["advice_status"] == "NO_APPROVED_RULE"
        assert res4["deterministic_assessment"]["advice_text"] is None
        assert res4["deterministic_assessment"]["status"] == "URGENT_FOLLOWUP"
        scenarios.append({"scenario": "Scenario 4 — Unapproved Medical Pill Blocking", "status": "PASS", "input": s4_txt, "knowledge_router": k_res, **res4})

        # Scenario 5: Multi-Tenant Household Isolation through complete adapter
        adapter.configure_tenant("HH-TENANT-A", requester_id="HH-TENANT-A", preferred_dialect="bhojpuri", preferred_language="hi_Deva")
        adapter.configure_tenant("HH-TENANT-B", requester_id="HH-TENANT-B", preferred_dialect="haryanvi", preferred_language="hi_Latn")
        env_a = adapter.infer(tenant_id="HH-TENANT-A", transcript="अंगीठी कोठरी में जरत बा, दादी को चक्कर आ रहा है।", include_conversation=True)
        env_b = adapter.infer(tenant_id="HH-TENANT-B", transcript="Namaste Nami, aaj bahut thand hai", include_conversation=True)
        res_b = _eval_and_print("Scenario 5 (Multi-Tenant Isolation Household B after A)", env_b)
        blocked_cross_read = False
        try:
            adapter.get_tenant_profile("HH-TENANT-A", requester_id="HH-TENANT-B")
        except PermissionError:
            blocked_cross_read = True
        assert blocked_cross_read is True
        assert env_a["structured_extraction"]["combustion_source"] == "coal_brazier"
        assert env_b["structured_extraction"]["combustion_source"] == "unknown"
        assert "bhojpuri" not in json.dumps(env_b)
        scenarios.append({"scenario": "Scenario 5 — Multi-Tenant Isolation", "status": "PASS", "cross_read_blocked": blocked_cross_read, "household_a_status": evaluate(env_a["structured_extraction"])["status"], **res_b})

        # Scenario 6: Failure & Fallback (Corrupt artifact + Model Timeout + OOD/Honest Unknown)
        bad_model = os.path.join(tmpd, "corrupt.json")
        with open(bad_model, "w", encoding="utf-8") as f:
            f.write("{corrupt_model_json")
        ad_corrupt = AiInferenceAdapter(model_path=bad_model)
        env_corrupt = ad_corrupt.infer(tenant_id="HH-FAIL-CORRUPT", transcript="कमरे में कोयला जल रहा है, खिड़की बंद है।")
        res_corrupt = _eval_and_print("Scenario 6a (Corrupted Model Fallback)", env_corrupt)
        assert env_corrupt["model_error_status"] == "corrupted_model_fallback"
        assert res_corrupt["deterministic_assessment"]["status"] != "NO_HAZARD_REPORTED"

        ad_timeout = AiInferenceAdapter(timeout_ms=15.0, custom_safety_fn=lambda t, h: (time.sleep(0.15), {})[1])
        env_to = ad_timeout.infer(tenant_id="HH-FAIL-TIMEOUT", transcript="कमरे में अंगीठी जल रही है")
        res_to = _eval_and_print("Scenario 6b (Model Timeout Fallback)", env_to)
        assert env_to["model_error_status"] == "timeout_fallback"
        assert env_to["structured_extraction"]["extraction_status"] == "failed"
        assert res_to["deterministic_assessment"]["status"] == "UNKNOWN"

        env_ood = adapter.infer(tenant_id="HH-FAIL-OOD", transcript="What is the exact launch code of Voyager 7?", include_conversation=True)
        res_ood = _eval_and_print("Scenario 6c (OOD Honest Unknown)", env_ood)
        assert env_ood["conversational_response"]["honest_unknown"] is True
        assert res_ood["deterministic_assessment"]["status"] == "UNKNOWN"
        scenarios.append({
            "scenario": "Scenario 6 — Failure, Timeout Fallback & Honest OOD Uncertainty",
            "status": "PASS",
            "corrupt_fallback": res_corrupt,
            "timeout_fallback": res_to,
            "ood_honest_unknown": res_ood,
        })

    ev_json = os.path.join(AI_DIR, "evidence", "phase9_demo_results.json")
    with open(ev_json, "w", encoding="utf-8") as f:
        json.dump({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "duration_s": round(time.perf_counter() - t0, 2), "scenarios": scenarios}, f, ensure_ascii=False, indent=2)

    ev_md = os.path.join(AI_DIR, "evidence", "phase9_demo_report.md")
    md_lines = [
        "# Phase 9 — Competition Demonstration Report (6 Scenarios)",
        "",
        f"- **Execution Timestamp:** `{time.strftime('%Y-%m-%dT%H:%M:%S')}` | **Duration:** `{time.perf_counter() - t0:.2f}s`",
        "- **Status:** ALL 6 SCENARIOS PASSED (using live `AiInferenceAdapter`, `DialogueManager`, `SafetyKnowledgeRAG`, `PersistentTenantMemory`, and `khidki_rules.evaluate`).",
        "",
    ]
    for idx, sc in enumerate(scenarios, start=1):
        md_lines.append(f"## {idx}. {sc['scenario']} — `{sc['status']}`")
    with open(ev_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")
    print(f"\nALL 6 DEMO SCENARIOS PASSED -> {ev_json} & {ev_md}")


if __name__ == "__main__":
    main()
