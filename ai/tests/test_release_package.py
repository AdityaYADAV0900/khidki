# -*- coding: utf-8 -*-
"""Stage 6 (Part 8): Versioned Release Candidate Packaging Validation & Isolated Execution Tests.

Preserves frozen Phase 9 and Phase 10 Step 6 historical archives byte-for-byte,
validates `ai/dist/khidki_ai_layer_v2_1_rc.zip` against the current working tree,
verifies exclusion of locked evaluation splits / dev caches / secrets, and executes
isolated `python -I` E2E inference & safety tests from an extracted temp folder.
"""
import hashlib
import json
import os
import subprocess
import sys
import zipfile

_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DIST_DIR = os.path.join(_AI_DIR, "dist")
_RC_ZIP = os.path.join(_DIST_DIR, "khidki_ai_layer_v2_1_rc.zip")
_RC_MANIFEST = os.path.join(_DIST_DIR, "khidki_ai_layer_v2_1_rc.manifest.json")
_RULES_ZIP = os.path.join(_DIST_DIR, "khidki_rules_layer.zip")
_HIST_AI_ZIP = os.path.join(_DIST_DIR, "khidki_ai_layer.zip")
_HIST_STEP6_ZIP = os.path.join(_DIST_DIR, "khidki_ai_layer_phase10_step6.zip")


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()


def test_historical_archives_preserved_and_v2_1_rc_hashes():
    """Verify frozen Phase 9/10 ZIPs remain untouched and v2.1.0-rc1 ZIP matches current source & exclusions."""
    assert os.path.isfile(_HIST_AI_ZIP)
    assert _sha256_file(_HIST_AI_ZIP) == "7584fd8eb7cbbd2202d484f9aaa5b68a1111dae1ffecd3bdd7c2f1aad9574545"
    assert os.path.isfile(_HIST_STEP6_ZIP)
    assert _sha256_file(_HIST_STEP6_ZIP) == "d3d72efe04742e94091ea630046f9c8c8bb8a38567063563e9671958a79f1bd5"
    assert os.path.isfile(_RULES_ZIP)
    assert _sha256_file(_RULES_ZIP) == "3bbdb00d9040e16e2eaed9447d06355f4e55cae4060bee5fb43ef9cf98d3023a"

    assert os.path.isfile(_RC_ZIP), f"Missing versioned RC ZIP: {_RC_ZIP}"
    assert os.path.isfile(_RC_MANIFEST), f"Missing versioned RC manifest: {_RC_MANIFEST}"
    assert os.path.getsize(_RC_ZIP) < 50 * 1024 * 1024

    manifest = json.loads(open(_RC_MANIFEST, encoding="utf-8").read())
    assert manifest["package_version"] == "v2.1.0-rc1"
    assert manifest["package_sha256"] == _sha256_file(_RC_ZIP)
    assert manifest["model_version"] == "khidki-dl-v11-contextual"
    assert manifest["model_sha256"] == "8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6"
    assert manifest["adapter_contract_version"] == "2.0"
    assert manifest["excludes_locked_eval_splits"] is True

    with zipfile.ZipFile(_RC_ZIP, "r") as zf:
        names = set(zf.namelist())
        # Exclude dev caches, raw/external dumps, locked eval benchmarks, block_probes, secrets, and unpromoted experimental weights
        for bad_frag in (
            ".venv", ".env", "__pycache__", "whisper", "external_raw",
            "external_tune_aug", "dataset/v2_clean", "dataset/benchmarks", "block_probes",
            "khidki_dl_v12_experimental",
        ):
            assert not any(bad_frag in n for n in names), f"Forbidden bundle entry matching {bad_frag}"

        # Packaged python/dataset/utterances.json must contain ONLY split='tune' rows (0 locked test rows)
        packaged_utt = json.loads(zf.read("python/dataset/utterances.json").decode("utf-8"))
        assert len(packaged_utt) == 349
        assert all(row.get("split") == "tune" for row in packaged_utt)

        # Verify source SHA-256 parity with current workspace runtime code
        for src_rel, pkg_rel in (
            ("khidki_ai/lexicon_backend.py", "python/khidki_ai/lexicon_backend.py"),
            ("khidki_ai/evidence_spans.py", "python/khidki_ai/evidence_spans.py"),
            ("khidki_ai/conversation_manager.py", "python/khidki_ai/conversation_manager.py"),
            ("khidki_ai/inference_adapter.py", "python/khidki_ai/inference_adapter.py"),
            ("khidki_ai/star.py", "python/khidki_ai/star.py"),
            ("khidki_ai/eval.py", "python/khidki_ai/eval.py"),
            ("khidki_ai/trainer.py", "python/khidki_ai/trainer.py"),
            ("deploy/parser_handler.py", "python/parser_handler.py"),
            ("deploy/voice_handler.py", "python/voice_handler.py"),
            ("lexicon/hi_lexicon.json", "python/lexicon/hi_lexicon.json"),
            ("models/khidki_trained_model.json", "python/models/khidki_trained_model.json"),
            ("models/nami_intent_model.json", "python/models/nami_intent_model.json"),
        ):
            src_sha = _sha256_file(os.path.join(_AI_DIR, src_rel))
            pkg_sha = hashlib.sha256(zf.read(pkg_rel)).hexdigest()
            assert pkg_sha == src_sha, f"Hash mismatch for {pkg_rel}"


def test_isolated_extracted_package_imports_and_e2e_scenarios(tmp_path):
    """Run isolated `python -I` E2E verification strictly from extracted v2.1.0-rc1 + rules ZIPs."""
    ext_dir = tmp_path / "lambda_opt"
    ext_dir.mkdir()
    with zipfile.ZipFile(_RULES_ZIP, "r") as zf:
        zf.extractall(ext_dir)
    with zipfile.ZipFile(_RC_ZIP, "r") as zf:
        zf.extractall(ext_dir)

    py_root = str(ext_dir / "python")
    script = f"""
import hashlib, json, os, sys, time

py_root = r"{py_root}"
sys.path = [py_root] + [p for p in sys.path if "khidki" not in p.lower()]

import parser_handler
from khidki_ai.inference_adapter import AiInferenceAdapter, CONTRACT_VERSION
from khidki_ai.schema import validate_parsed
from khidki_rules import evaluate

assert parser_handler.__file__.startswith(py_root), parser_handler.__file__
import khidki_rules
assert khidki_rules.__file__.startswith(py_root), khidki_rules.__file__
assert CONTRACT_VERSION == "2.0"

m_path = os.path.join(py_root, "models", "khidki_trained_model.json")
with open(m_path, "rb") as f:
    assert hashlib.sha256(f.read()).hexdigest() == "8b6a10756cabd390068ae0817d6911330fc6cc432a28eeae1aa9160bd87c87d6"

# Scenario A: Stage 3B indoor Devanagari splits + explicit child absence
tx_a = "कमरे मे कोई ला जल रा है और खिड़ की बं द है, पर बच्चे नहीं हैं।"
v1_a = parser_handler.lambda_handler({{"household_id": "PKG-A", "transcript": tx_a}})
validate_parsed(v1_a)
assert v1_a["combustion_source"] == "charcoal"
assert v1_a["indoor_use"] is True
assert v1_a["ventilation_reported"] == "closed"
assert v1_a["occupants_at_risk"] is False
assert evaluate(v1_a)["status"] == "RISK_REPORTED"
env_a = parser_handler.get_last_envelope()
assert env_a["contract_version"] == "2.0"
assert all(sp["evidence"] in tx_a and tx_a[sp["start"]:sp["end"]] == sp["evidence"] for sp in env_a["evidence_spans"])

# Scenario B: Stage 3B gas heater bedroom vs electric heater + unlit charcoal preservation
v2_gas = parser_handler.lambda_handler({{"contract_version": "2.0", "household_id": "PKG-GAS", "transcript": "Bedroom mein gas wala room heater chal raha hai aur sab theek hai."}})
assert v2_gas["structured_extraction"]["combustion_source"] == "other_combustion"
assert v2_gas["structured_extraction"]["indoor_use"] is True
assert evaluate(v2_gas["structured_extraction"])["status"] == "RISK_REPORTED"

v2_unlit = parser_handler.lambda_handler({{"contract_version": "2.0", "household_id": "PKG-UNLIT", "transcript": "Sone se pehle koyle kamre ke andar la ke rakh diye hain aur hawa bahar jaane ki jagah band hai."}})
assert v2_unlit["structured_extraction"]["ventilation_reported"] == "closed"
assert v2_unlit["structured_extraction"]["indoor_use"] is None
assert evaluate(v2_unlit["structured_extraction"])["status"] == "UNKNOWN"

# Scenario C: Contradictory denial + indirect smoldering + outdoor rooftop + tenant isolation
tx_b = "Chacha ne kaha kuch nahi jalaya par kamre mein kuch sulag raha hai, sabki tabiyat theek hai."
v2_b = parser_handler.lambda_handler({{"contract_version": "2.0", "household_id": "PKG-B", "transcript": tx_b, "include_conversation": True}})
assert "contradiction" in v2_b["structured_extraction"]["flags"]
assert evaluate(v2_b["structured_extraction"])["status"] == "UNKNOWN"

tx_c = "Chhat ke kone mein koyla jal raha hai, kamre mein nahi laye, sabki tabiyat theek hai."
assert evaluate(parser_handler.lambda_handler({{"household_id": "PKG-C", "transcript": tx_c}}))["status"] == "NO_HAZARD_REPORTED"

adp = parser_handler._get_adapter()
adp.configure_tenant("TEN-ISO-1", requester_id="TEN-ISO-1", preferred_dialect="bhojpuri", consent_neighbour_asha=True)
adp.configure_tenant("TEN-ISO-2", requester_id="TEN-ISO-2", preferred_dialect="garhwali", consent_neighbour_asha=False)
parser_handler.lambda_handler({{"household_id": "TEN-ISO-1", "transcript": "कमरे में अंगीठी जल रही है, दादी को चक्कर आ रहे हैं।"}})
parser_handler.lambda_handler({{"household_id": "TEN-ISO-2", "transcript": "कोई अंगीठी नहीं जलाई, सब ठीक हैं, कोई बीमार नहीं।"}})
assert adp.get_tenant_profile("TEN-ISO-2", requester_id="TEN-ISO-2")["last_status"] == "NO_HAZARD_REPORTED"
try:
    adp.get_tenant_profile("TEN-ISO-1", requester_id="TEN-ISO-2")
    raise AssertionError("Cross-tenant access was not blocked")
except PermissionError:
    pass

# Scenario D: Failure injections
bad_json_p = os.path.join(r"{str(tmp_path)}", "bad.json")
with open(bad_json_p, "w", encoding="utf-8") as bf:
    bf.write("{{bad")
corrupt_adp = AiInferenceAdapter(model_path=bad_json_p)
e_corr = corrupt_adp.infer(tenant_id="E-CORR", transcript="कमरे में चारकोल जल रहा है, दादी को चक्कर है।")
assert e_corr["model_error_status"] == "corrupted_model_fallback"
assert evaluate(e_corr["structured_extraction"])["status"] == "URGENT_FOLLOWUP"

to_adp = AiInferenceAdapter(timeout_ms=20.0, custom_safety_fn=lambda _t, _h: (time.sleep(0.12), {{}})[1])
e_to = to_adp.infer(tenant_id="E-TO", transcript="कमरे में अंगीठी है")
assert e_to["model_error_status"] == "timeout_fallback"
assert evaluate(e_to["structured_extraction"])["status"] == "UNKNOWN"

mal_adp = AiInferenceAdapter(custom_safety_fn=lambda _t, _h: {{"status": "NO_HAZARD_REPORTED"}})
assert mal_adp.infer(tenant_id="E-MAL", transcript="कमरे में अंगीठी है")["model_error_status"] == "malformed_response_fallback"

for bad_ev in (None, "bad", {{}}, {{"household_id": None, "transcript": 123}}):
    v1_bad = parser_handler.lambda_handler(bad_ev)
    validate_parsed(v1_bad)
    assert v1_bad["extraction_status"] == "failed"

print("ISOLATED_PKG_OK")
"""
    res = subprocess.run(
        [sys.executable, "-I", "-c", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "ISOLATED_PKG_OK" in res.stdout
