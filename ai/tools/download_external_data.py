# -*- coding: utf-8 -*-
"""Download large public, ungated Hindi, regional dialect, Hinglish, and Hindi medical corpora from HuggingFace."""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

RAW_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "dataset",
    "external_raw",
)

PARQUET_TARGETS = [
    ("Abhishekcr448/Hinglish-Everyday-Conversations-1M", "hinglish_conversations_25k.json", ["input", "output"], 25000),
    ("AmareshHebbar/hindi-medical-sft", "hindi_medical_sft_full.json", ["messages"], 25000),
    ("abhiprd2000/Maithili_Sentiment_8K", "maithili_8k.json", ["text", "domain", "language", "label"], 10000),
    ("kumarmanishiiit/awadhibhojpuri", "awadhi_bhojpuri_25k.json", ["text"], 25000),
    ("Yugrathee28/Hinglish-dataset", "hinglish_intent_full.json", ["text", "intent", "emotion"], 5000),
    ("OdiaGenAI/health_hindi_200", "health_hindi_200_full.json", ["Instruction", "Input", "Output"], 1000),
]

DIALECT_CONFIGS = [
    "awadhi", "bagri", "bhojpuri", "braj", "bundeli", "chhattisgarhi",
    "garhwali", "harouti", "haryanvi", "kumaoni", "magahi", "maithili",
    "marwari", "rajasthani", "surgujia",
]


def _get_json(url: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "KhidkiDatasetFetcher/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_parquet_dataset(dataset: str, out_name: str, cols: list[str], max_rows: int) -> None:
    try:
        import pandas as pd  # available in Python312 environment
    except ImportError:
        print(f"SKIP parquet {dataset} (pandas not installed)")
        return

    out_path = os.path.join(RAW_DIR, out_name)
    try:
        meta = _get_json(f"https://datasets-server.huggingface.co/parquet?dataset={urllib.parse.quote(dataset)}")
        pqs = meta.get("parquet_files", [])
        if not pqs:
            print("NO PARQUET:", dataset)
            return
        rows_collected: list[dict] = []
        for pf in pqs:
            if pf.get("split") == "test":
                continue  # keep train/validation external splits only
            url = pf["url"]
            df = pd.read_parquet(url)
            keep = [c for c in cols if c in df.columns]
            if not keep:
                keep = list(df.columns[:3])
            df = df[keep]
            for rec in df.to_dict(orient="records"):
                clean = {}
                for k, v in rec.items():
                    if hasattr(v, "tolist"):
                        v = v.tolist()
                    clean[k] = v
                rows_collected.append(clean)
                if len(rows_collected) >= max_rows:
                    break
            if len(rows_collected) >= max_rows:
                break
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(rows_collected, f, ensure_ascii=False)
        mb = round(os.path.getsize(out_path) / (1024 * 1024), 2)
        print(f"OK parquet {dataset} -> {len(rows_collected)} rows ({mb} MB) -> {out_name}")
    except Exception as exc:
        print(f"ERR parquet {dataset}: {exc}")


def download_hindi_news_shard(max_rows: int = 12000) -> None:
    try:
        import pandas as pd
    except ImportError:
        return
    out_path = os.path.join(RAW_DIR, "hindi_aggregated_12k.json")
    try:
        meta = _get_json("https://datasets-server.huggingface.co/parquet?dataset=pfin123%2Fhindi-aggregated")
        pqs = meta.get("parquet_files", [])
        if not pqs:
            return
        df = pd.read_parquet(pqs[0]["url"], columns=["text"])
        texts = [{"text": str(t)} for t in df["text"].dropna().head(max_rows).tolist()]
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(texts, f, ensure_ascii=False)
        mb = round(os.path.getsize(out_path) / (1024 * 1024), 2)
        print(f"OK parquet pfin123/hindi-aggregated -> {len(texts)} rows ({mb} MB)")
    except Exception as exc:
        print(f"ERR pfin123/hindi-aggregated: {exc}")


def download_dialect_asr_rows(per_dialect: int = 300) -> None:
    """Paginate grushaaaaa/indic-dialect-asr text rows cleanly via datasets-server (skipping binary audio)."""
    out_path = os.path.join(RAW_DIR, "hf_dialect_asr_large.json")
    rows_all: list[dict] = []
    for dl in DIALECT_CONFIGS:
        got = 0
        for offset in range(0, per_dialect, 100):
            url = (
                "https://datasets-server.huggingface.co/rows?dataset=grushaaaaa%2Findic-dialect-asr"
                f"&config={urllib.parse.quote(dl)}&split=train&offset={offset}&length=100"
            )
            try:
                data = _get_json(url, timeout=25)
                batch = data.get("rows", [])
                if not batch:
                    break
                for item in batch:
                    r = dict(item.get("row") or {})
                    txt = str(r.get("verbatim") or r.get("normalized") or r.get("text") or "").strip()
                    if txt:
                        rows_all.append({"dialect": dl, "text": txt, "source": "grushaaaaa/indic-dialect-asr"})
                        got += 1
                if len(batch) < 100:
                    break
            except Exception as exc:
                print(f"  warn dialect {dl}@{offset}: {exc}")
                break
        print(f"  dialect {dl}: {got} rows")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(rows_all, f, ensure_ascii=False)
    mb = round(os.path.getsize(out_path) / (1024 * 1024), 2)
    print(f"OK dialect ASR -> {len(rows_all)} total rows ({mb} MB)")


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    for ds, fn, cols, lim in PARQUET_TARGETS:
        download_parquet_dataset(ds, fn, cols, lim)
    download_hindi_news_shard(12000)
    download_dialect_asr_rows(300)


if __name__ == "__main__":
    main()
