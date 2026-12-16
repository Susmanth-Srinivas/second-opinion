"""Checks that traces hide private data and that tests do not send any."""

import os

from second_opinion import tracing


def test_private_values_are_hidden_at_any_depth():
    trace = {
        "application": {"annual_inc": 98765},
        "score": 0.4,
        "reasons": [{"feature": "dti", "reason": "Debt is higher than typical", "value": 23.45}],
        "resume": {"choice": "approve", "reviewer": "Test Person", "note": "Called the applicant"},
    }
    hidden = tracing.hide_private_data(trace)

    for private in ("98765", "23.45", "Test Person", "Called the applicant"):
        assert private not in str(hidden)
    assert hidden["score"] == 0.4
    assert hidden["reasons"][0]["reason"] == "Debt is higher than typical"
    assert hidden["resume"]["choice"] == "approve"
    assert trace["application"] == {"annual_inc": 98765}  # the real data is not changed


def test_tracing_is_off_during_tests():
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert tracing.setup_tracing() is False


def test_tracing_needs_a_key_and_can_be_switched_off(monkeypatch):
    monkeypatch.delenv("LANGSMITH_TRACING")
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    assert tracing.is_enabled() is False
    monkeypatch.setenv("LANGSMITH_API_KEY", "not-a-real-key")
    assert tracing.is_enabled() is True
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    assert tracing.is_enabled() is False


def test_errors_keep_only_their_type():
    runs = [{"error": "ValueError('income 98765 is wrong')\nTraceback ..."}, {"error": None}]
    assert tracing.shorten_errors(runs) == [{"error": "ValueError"}, {"error": None}]
