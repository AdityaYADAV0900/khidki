# -*- coding: utf-8 -*-
"""Single-table store (`khidki-main` PK/SK + GSI1) with thread-safe InMemory and persistent SQLite backends."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from copy import deepcopy
from typing import Any

from .models import new_id, now_ist_iso, today_ist


class InMemoryKhidkiStore:
    """Thread-safe local single-table store mirroring DynamoDB `khidki-main`."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.items: dict[tuple[str, str], dict[str, Any]] = {}

    def put_item(self, pk: str, sk: str, data: dict[str, Any], *, condition_absent: bool = False) -> bool:
        with self._lock:
            key = (pk, sk)
            if condition_absent and key in self.items:
                return False
            rec = deepcopy(data)
            rec["PK"] = pk
            rec["SK"] = sk
            self.items[key] = rec
            return True

    def get_item(self, pk: str, sk: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self.items.get((pk, sk))
            return deepcopy(rec) if rec is not None else None

    def query_pk(self, pk: str, sk_prefix: str = "") -> list[dict[str, Any]]:
        with self._lock:
            rows = [
                deepcopy(v)
                for (k_pk, k_sk), v in self.items.items()
                if k_pk == pk and k_sk.startswith(sk_prefix)
            ]
        rows.sort(key=lambda r: r["SK"])
        return rows

    def query_prefix(self, pk_prefix: str, sk_exact: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            rows = [
                deepcopy(v)
                for (k_pk, k_sk), v in self.items.items()
                if k_pk.startswith(pk_prefix) and (sk_exact is None or k_sk == sk_exact)
            ]
        rows.sort(key=lambda r: (r["PK"], r["SK"]))
        return rows

    def query_gsi1(self, gsi1pk: str, gsi1sk_prefix: str = "") -> list[dict[str, Any]]:
        with self._lock:
            rows = [
                deepcopy(v)
                for v in self.items.values()
                if v.get("GSI1PK") == gsi1pk and str(v.get("GSI1SK", "")).startswith(gsi1sk_prefix)
            ]
        rows.sort(key=lambda r: str(r.get("GSI1SK", "")))
        return rows

    def write_audit(
        self,
        *,
        actor: str,
        action: str,
        entity: str,
        rule_ids: list[str] | None = None,
        detail: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ts = now_ist_iso()
        pk = f"AUDIT#{today_ist()}"
        sk = f"{ts}#{new_id('AUD')}"
        rec = {
            "actor": actor,
            "action": action,
            "entity": entity,
            "rule_ids": list(rule_ids or []),
            "detail": deepcopy(detail or {}),
            "created_at": ts,
        }
        self.put_item(pk, sk, rec)
        return rec


class SQLiteKhidkiStore(InMemoryKhidkiStore):
    """Persistent SQLite-backed single-table store matching `InMemoryKhidkiStore` API."""

    def __init__(self, db_path: str) -> None:
        super().__init__()
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS khidki_main (
                pk TEXT NOT NULL,
                sk TEXT NOT NULL,
                gsi1pk TEXT,
                gsi1sk TEXT,
                data_json TEXT NOT NULL,
                PRIMARY KEY (pk, sk)
            )
            """
        )
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_gsi1 ON khidki_main (gsi1pk, gsi1sk);")
        self._conn.commit()
        self._load_cache()

    def _load_cache(self) -> None:
        with self._lock:
            cur = self._conn.execute("SELECT pk, sk, data_json FROM khidki_main")
            for pk, sk, raw in cur.fetchall():
                self.items[(pk, sk)] = json.loads(raw)

    def put_item(self, pk: str, sk: str, data: dict[str, Any], *, condition_absent: bool = False) -> bool:
        with self._lock:
            if not super().put_item(pk, sk, data, condition_absent=condition_absent):
                return False
            rec = self.items[(pk, sk)]
            self._conn.execute(
                """
                INSERT OR REPLACE INTO khidki_main (pk, sk, gsi1pk, gsi1sk, data_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pk, sk, rec.get("GSI1PK"), rec.get("GSI1SK"), json.dumps(rec, ensure_ascii=False)),
            )
            self._conn.commit()
            return True
