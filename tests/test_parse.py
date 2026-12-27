# Copyright (c) 2026 DPSystems, LLC.
# ABOUTME: Checks that a provider reply is read whether or not text or a fence surrounds its JSON.

import json

import pytest

from spec_design_agent.generators.parse import decode_generator_output

DECISION = json.dumps(
    {
        "needsDecision": [
            {
                "question": "Which region?",
                "impact": "Data residency",
                "options": ["US", "EU"],
                "minimumAuthority": "product owner",
            }
        ]
    }
)
SPEC_WITH_EXAMPLE = '# Spec\n\n```json\n{"id": 1}\n```\n\nDone.'
SPEC = json.dumps({"specMarkdown": SPEC_WITH_EXAMPLE})


def decode(raw: str):
    return decode_generator_output(raw, model_provider="test", model="test-model")


@pytest.mark.parametrize(
    "raw",
    [
        DECISION,
        f"```json\n{DECISION}\n```",
        f"I need a decision first.\n```json\n{DECISION}\n```",
        f"I need a {{region}} decision first.\n```json\n{DECISION}\n```",
        f"I need a decision first.\n{DECISION}",
    ],
    ids=["bare", "fenced", "text then fenced", "braces then fenced", "text then bare"],
)
def test_a_decision_request_is_read(raw):
    (decision,) = decode(raw).human_decisions
    assert decision.question == "Which region?"
    assert decision.options == ["US", "EU"]


@pytest.mark.parametrize(
    "raw", [SPEC, f"Here is the spec.\n{SPEC}"], ids=["bare", "text then bare"]
)
def test_a_spec_containing_a_json_example_is_read_whole(raw):
    assert decode(raw).spec_body == SPEC_WITH_EXAMPLE


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("I could not finish.", "must be a JSON object"),
        ("", "must be a JSON object"),
        (DECISION[:-5], "not valid JSON"),
        (f"I need a decision first.\n{DECISION[:-5]}", "not valid JSON"),
        ("```json\n[1, 2]\n```", "must be a JSON object"),
        ('{"other": 1}', "non-empty specMarkdown"),
    ],
    ids=[
        "no json",
        "empty",
        "cut off",
        "text then cut off",
        "not an object",
        "wrong keys",
    ],
)
def test_a_broken_reply_is_still_refused(raw, message):
    with pytest.raises(ValueError, match=message):
        decode(raw)
