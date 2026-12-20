# -*- coding: utf-8 -*-
"""Health endpoint handler (GET /api/v1/health)."""
from __future__ import annotations

import os
from typing import Any

from .models import now_ist_iso


def get_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "khidki-backend",
        "mode": os.getenv("KHIDKI_STORAGE_MODE", "local_in_memory"),
        "aws_resources_pending": True,
        "timestamp": now_ist_iso(),
    }
