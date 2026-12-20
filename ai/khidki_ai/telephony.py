# -*- coding: utf-8 -*-
"""Telephony adapter interface + honest SIMULATED call adapter (no PSTN/SMS code)."""
from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from typing import Any

from .voice import load_prompts

logger = logging.getLogger("khidki.telephony")


class TelephonyAdapter(ABC):
    """Abstract interface for future telephony backends (Connect/Exotel/Twilio)."""

    @abstractmethod
    def place_call(self, household_id: str, script_ids: list[str]) -> str:
        """Initiate an outbound check-in call and return a call_id."""

    @abstractmethod
    def get_turns(self, call_id: str) -> list[dict[str, Any]]:
        """Return ordered turn dicts for the completed call."""


class SimulatedAdapter(TelephonyAdapter):
    """Simulated call adapter for MVP demo (real speech/parser pipeline, simulated PSTN leg)."""

    def __init__(self, fixture_answers: dict[str, str] | None = None) -> None:
        self._fixture_answers = dict(fixture_answers or {})
        self._calls: dict[str, list[dict[str, Any]]] = {}

    def place_call(self, household_id: str, script_ids: list[str]) -> str:
        prompts = load_prompts()
        call_id = f"sim-{household_id}-{uuid.uuid4().hex[:8]}"
        turns: list[dict[str, Any]] = []
        for pid in script_ids:
            if pid not in prompts:
                raise ValueError(f"Unknown prompt_id {pid!r} in SimulatedAdapter.")
            answer_text = self._fixture_answers.get(pid, "")
            turns.append({
                "prompt_id": pid,
                "prompt_text": prompts[pid],
                "text": answer_text,
                "audio_key": f"audio/prompts/{pid}.mp3",
                "simulated": True,
            })
        self._calls[call_id] = turns
        logger.info("SIMULATED place_call household_id=%s call_id=%s turns=%d", household_id, call_id, len(turns))
        return call_id

    def get_turns(self, call_id: str) -> list[dict[str, Any]]:
        if call_id not in self._calls:
            raise KeyError(f"Unknown simulated call_id: {call_id!r}")
        turns = self._calls[call_id]
        logger.info("SIMULATED get_turns call_id=%s count=%d", call_id, len(turns))
        return [dict(t, simulated=True) for t in turns]
