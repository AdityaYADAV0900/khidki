# -*- coding: utf-8 -*-
"""Authentication & RBAC helper (Cognito JWT claims in AWS, X-Khidki-* headers in local dev)."""
from __future__ import annotations

import os
from typing import Any

from .models import ApiError

ALL_AUTHENTICATED = {"ward_admin", "asha", "neighbour", "viewer", "scheduler", "call_adapter"}


def extract_caller(event: dict[str, Any]) -> dict[str, str]:
    """Extract caller role & user id from API GW Cognito JWT claims or local-dev headers."""
    rc = event.get("requestContext") or {}
    authorizer = rc.get("authorizer") or {}
    jwt = authorizer.get("jwt") or {}
    claims = jwt.get("claims") or {}
    if claims:
        role = str(claims.get("custom:role") or claims.get("cognito:groups") or "").strip()
        sub = str(claims.get("sub") or claims.get("username") or "cognito-user").strip()
        if not role:
            raise ApiError(403, "forbidden", "Caller token has no assigned role.")
        return {"user_id": sub, "role": role}

    # Local dev / test header mode (disabled if AUTH_MODE=strict_jwt)
    if os.getenv("KHIDKI_AUTH_MODE", "local_dev") != "strict_jwt":
        headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
        role = headers.get("x-khidki-role", "").strip()
        user_id = headers.get("x-khidki-user", "").strip() or "local-user"
        if role:
            return {"user_id": user_id, "role": role}

    raise ApiError(401, "unauthenticated", "Authentication required.")


def require_role(event: dict[str, Any], allowed_roles: set[str]) -> dict[str, str]:
    caller = extract_caller(event)
    if caller["role"] not in allowed_roles:
        raise ApiError(403, "forbidden", f"Role {caller['role']!r} is not permitted for this operation.")
    return caller
