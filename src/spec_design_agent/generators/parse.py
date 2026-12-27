# ABOUTME: Decodes a strict JSON spec body or needs-decision response from a provider.

from __future__ import annotations

import json
import re

from ..types import HumanDecision
from .base import SpecGenerationOutput, TokenUsage

_FENCED_JSON = re.compile(r"```json\s*(.*?)```", re.IGNORECASE | re.DOTALL)
_LEAD_FENCE = re.compile(r"^```(?:markdown|md)?\s*\n?", re.IGNORECASE)
_TRAIL_FENCE = re.compile(r"\n?```\s*$", re.IGNORECASE)
_FRONTMATTER = re.compile(r"^﻿?---\r?\n.*?\r?\n---\r?\n", re.DOTALL)


def _coerce_decisions(value: object) -> list[HumanDecision]:
    if not isinstance(value, list):
        return []
    out: list[HumanDecision] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        q, impact, authority = item.get("question"), item.get("impact"), item.get("minimumAuthority")
        if isinstance(q, str) and isinstance(impact, str) and isinstance(authority, str):
            options = item.get("options")
            out.append(
                HumanDecision(
                    question=q,
                    impact=impact,
                    minimum_authority=authority,
                    options=[o for o in options if isinstance(o, str)] if isinstance(options, list) else None,
                )
            )
    return out


def _find_object(text: str) -> dict:
    # A model may put a sentence before its JSON, with or without a fence. Text that already
    # starts with the object goes first: a spec can contain a fenced example of its own.
    candidates = [text] if text.startswith("{") else []
    if fenced := _FENCED_JSON.search(text):
        candidates.append(fenced.group(1).strip())
    if "{" in text:
        candidates.append(text[text.index("{") :])
    if not candidates:
        raise ValueError("Provider response must be a JSON object")
    error: json.JSONDecodeError | None = None
    for candidate in candidates:
        try:
            obj = json.loads(candidate)
        except json.JSONDecodeError as exc:
            error = error or exc
            continue
        if not isinstance(obj, dict):
            raise ValueError("Provider response must be a JSON object")
        return obj
    raise ValueError("Provider response is not valid JSON") from error


def decode_generator_output(
    raw: str, model_provider: str, model: str, usage: TokenUsage | None = None
) -> SpecGenerationOutput:
    obj = _find_object(raw.strip())
    decisions = _coerce_decisions(obj.get("needsDecision"))
    if decisions:
        return SpecGenerationOutput(spec_body="", model_provider=model_provider, model=model, human_decisions=decisions, usage=usage)
    body = obj.get("specMarkdown")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("Provider response must contain a non-empty specMarkdown string")
    return SpecGenerationOutput(spec_body=body.strip(), model_provider=model_provider, model=model, usage=usage)
