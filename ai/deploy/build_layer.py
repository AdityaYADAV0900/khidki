# -*- coding: utf-8 -*-
"""Build AWS Lambda layers: dist/khidki_rules_layer.zip, dist/khidki_ai_layer.zip, and Step 6 release candidates."""
import hashlib
import importlib.metadata
import json
import os
import sys
import time
import zipfile
from typing import Any

DEPLOY_DIR = os.path.dirname(os.path.abspath(__file__))
AI_DIR = os.path.dirname(DEPLOY_DIR)
REPO_ROOT = os.path.dirname(AI_DIR)
DIST_DIR = os.path.join(AI_DIR, "dist")
if AI_DIR not in sys.path:
    sys.path.insert(0, AI_DIR)


def _add_dir(zf: zipfile.ZipFile, src_dir: str, arc_prefix: str) -> None:
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".venv", "dist", "whisper")]
        for fn in files:
            if fn.endswith((".pyc", ".pyo")):
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, src_dir)
            zf.write(full, os.path.join(arc_prefix, rel).replace("\\", "/"))


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_ai_bundle_contents(
    zf: zipfile.ZipFile,
    *,
    include_handlers: bool = False,
    tune_only_utterances: bool = False,
    include_experimental_v12: bool = True,
    include_block_probes: bool = True,
) -> None:
    _add_dir(zf, os.path.join(AI_DIR, "khidki_ai"), "python/khidki_ai")
    _add_dir(zf, os.path.join(AI_DIR, "prompts"), "python/prompts")
    _add_dir(zf, os.path.join(AI_DIR, "lexicon"), "python/lexicon")
    _add_dir(zf, os.path.join(AI_DIR, "tools"), "python/tools")
    knowledge_dir = os.path.join(AI_DIR, "knowledge")
    if os.path.isdir(knowledge_dir):
        _add_dir(zf, knowledge_dir, "python/knowledge")
    models_dir = os.path.join(AI_DIR, "models")
    if os.path.isdir(models_dir):
        if include_experimental_v12:
            _add_dir(zf, models_dir, "python/models")
        else:
            for mfn in ("khidki_trained_model.json", "nami_intent_model.json"):
                mp = os.path.join(models_dir, mfn)
                if os.path.isfile(mp):
                    zf.write(mp, f"python/models/{mfn}")

    utt_path = os.path.join(AI_DIR, "dataset", "utterances.json")
    if tune_only_utterances:
        with open(utt_path, encoding="utf-8") as uf:
            raw_rows = json.load(uf)
        tune_rows = [r for r in raw_rows if r.get("split") == "tune"]
        zf.writestr(
            "python/dataset/utterances.json",
            json.dumps(tune_rows, ensure_ascii=False, indent=2),
        )
    else:
        zf.write(utt_path, "python/dataset/utterances.json")

    if include_block_probes:
        zf.write(os.path.join(AI_DIR, "dataset", "block_probes.json"), "python/dataset/block_probes.json")
    if include_handlers:
        for fn in ("parser_handler.py", "voice_handler.py"):
            hp = os.path.join(DEPLOY_DIR, fn)
            if os.path.isfile(hp):
                zf.write(hp, f"python/{fn}")
    for rel in ("shared/contracts/parsed_response.schema.json", "shared_contracts/parsed_response.schema.json"):
        schema_path = os.path.join(REPO_ROOT, rel)
        if os.path.exists(schema_path):
            zf.write(schema_path, "shared/contracts/parsed_response.schema.json")
            break


def build() -> tuple[str, str]:
    os.makedirs(DIST_DIR, exist_ok=True)
    rules_zip = os.path.join(DIST_DIR, "khidki_rules_layer.zip")
    with zipfile.ZipFile(rules_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _add_dir(zf, os.path.join(AI_DIR, "khidki_rules"), "python/khidki_rules")
        _add_dir(zf, os.path.join(AI_DIR, "registry"), "python/registry")

    ai_zip = os.path.join(DIST_DIR, "khidki_ai_layer.zip")
    with zipfile.ZipFile(ai_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_ai_bundle_contents(zf, include_handlers=False)

    for path in (rules_zip, ai_zip):
        sz_kb = os.path.getsize(path) / 1024.0
        print(f"Built {path} ({sz_kb:.1f} KB)")
    return rules_zip, ai_zip


def _installed_dep_versions() -> dict[str, str]:
    out: dict[str, str] = {}
    for pkg in ("jsonschema", "boto3", "pytest"):
        try:
            out[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            out[pkg] = "not_installed"
    return out


def build_release_candidate(
    zip_name: str = "khidki_ai_layer_v2_1_rc.zip",
    manifest_name: str = "khidki_ai_layer_v2_1_rc.manifest.json",
    *,
    package_version: str = "v2.1.0-rc1",
    tune_only_utterances: bool = True,
    include_experimental_v12: bool = False,
    include_block_probes: bool = False,
) -> tuple[str, str]:
    """Build non-destructive versioned release archive + SHA-256 manifest (never overwrites frozen Phase 9/10 ZIPs)."""
    os.makedirs(DIST_DIR, exist_ok=True)
    out_zip = os.path.join(DIST_DIR, zip_name)
    out_manifest = os.path.join(DIST_DIR, manifest_name)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_ai_bundle_contents(
            zf,
            include_handlers=True,
            tune_only_utterances=tune_only_utterances,
            include_experimental_v12=include_experimental_v12,
            include_block_probes=include_block_probes,
        )

    model_path = os.path.join(AI_DIR, "models", "khidki_trained_model.json")
    with open(model_path, encoding="utf-8") as mf:
        model_ver = str(json.load(mf).get("model_version") or "unknown")
    model_sha = _sha256_file(model_path)

    from khidki_ai.inference_adapter import CONTRACT_VERSION

    entries: list[dict[str, Any]] = []
    with zipfile.ZipFile(out_zip, "r") as zf:
        for info in sorted(zf.infolist(), key=lambda i: i.filename):
            raw = zf.read(info.filename)
            entries.append({
                "path": info.filename,
                "size_bytes": info.file_size,
                "compressed_bytes": info.compress_size,
                "sha256": hashlib.sha256(raw).hexdigest(),
            })

    manifest = {
        "package_filename": zip_name,
        "package_version": package_version,
        "package_size_bytes": os.path.getsize(out_zip),
        "package_sha256": _sha256_file(out_zip),
        "model_version": model_ver,
        "model_sha256": model_sha,
        "adapter_contract_version": CONTRACT_VERSION,
        "excludes_locked_eval_splits": tune_only_utterances,
        "includes_experimental_v12": include_experimental_v12,
        "build_timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python_runtime_target": "python3.12",
        "dependency_versions": _installed_dep_versions(),
        "entry_count": len(entries),
        "files": entries,
    }
    with open(out_manifest, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)
    print(f"Built RC {out_zip} ({manifest['package_size_bytes'] / (1024*1024):.2f} MB), manifest={out_manifest}")
    return out_zip, out_manifest


if __name__ == "__main__":
    import sys
    if "--rc" in sys.argv[1:] or "--rc-v2" in sys.argv[1:]:
        build_release_candidate()
    else:
        build()
