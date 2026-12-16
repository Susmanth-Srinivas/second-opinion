"""Checks on the MCP tool, called through a real MCP client in memory."""

import asyncio

import pytest
from mcp import Client

from second_opinion.api import mcp_server
from tests.test_api import VALID_APPLICATION


class FakeScorer:
    model_version = "test"
    reason = "Debt to income ratio is higher than typical"

    def score(self, case):
        return {"score": 0.4, "reasons": [{"feature": "dti", "reason": self.reason}]}


@pytest.fixture
def logged(monkeypatch):
    """Use a stand-in model and collect what would go to the audit log."""
    rows = []

    def log_decision(database_url, **row):
        rows.append(row)
        return 7

    monkeypatch.setattr(mcp_server, "get_scorer", lambda: FakeScorer())
    monkeypatch.setattr(mcp_server, "get_database_url", lambda: "not used")
    monkeypatch.setattr(mcp_server.audit, "log_decision", log_decision)
    return rows


def call(application):
    async def run():
        async with Client(mcp_server.server) as client:
            return await client.call_tool("score_loan", {"application": application})

    return asyncio.run(run())


def test_tool_scores_a_loan_and_logs_it(logged):
    result = call(VALID_APPLICATION)
    assert not result.is_error
    assert result.structured_content["decision"] == "decline"
    assert result.structured_content["needs_human"] is True
    assert result.structured_content["decision_id"] == 7
    assert logged[0]["score"] == 0.4


@pytest.mark.parametrize("field, value", [("age", 67), ("marital_status", "single"), ("zip_code", "10001")])
def test_tool_refuses_protected_fields(logged, field, value):
    assert call({**VALID_APPLICATION, field: value}).is_error
    assert logged == []


def test_tool_blocks_a_reason_with_a_protected_term(logged, monkeypatch):
    monkeypatch.setattr(FakeScorer, "reason", "The applicant is 67 years old")
    result = call(VALID_APPLICATION)
    assert result.is_error
    assert "67" not in str(result.content)
    assert logged == []
