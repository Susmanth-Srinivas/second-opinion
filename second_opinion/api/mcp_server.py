"""An MCP server that lets an AI app call the risk model as a tool.

MCP (Model Context Protocol) is a standard way for AI apps to find and call
tools. The app starts this program and talks to it over stdin and stdout, so
nothing here may print to stdout.

Run from the project root:
    python -m second_opinion.api.mcp_server
"""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from second_opinion.api import audit
from second_opinion.domains.lending.review import check_wording
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.domains.lending.scorer import MODEL_PATH, load_scorer, score_application

DOMAIN = "lending"
# The AI app may start this program from any folder.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

server = MCPServer(
    "second-opinion",
    instructions=(
        "Scores loan applications with a credit risk model. The result is advice. "
        "A person must decide every case where needs_human is true."
    ),
)


class LoanScore(BaseModel):
    """What the tool returns. The AI app sees these fields and their types."""

    decision_id: int
    score: float
    decision: str
    reasons: list[str]
    needs_human: bool
    model_version: str


@lru_cache
def get_scorer():
    """Load the model on the first call and keep it."""
    return load_scorer(PROJECT_ROOT / MODEL_PATH)


def get_database_url() -> str:
    load_dotenv(PROJECT_ROOT / ".env")
    return os.environ["DATABASE_URL"]


@server.tool(annotations=ToolAnnotations(destructive_hint=False, open_world_hint=False))
def score_loan(application: LoanApplication) -> LoanScore:
    """Score one 36 month loan application for the risk of default.

    Returns a score from 0 to 1 (higher is riskier), a decision (approve,
    review or decline), the main reasons, and whether a person must decide.
    Protected characteristics and location are not accepted as input.
    Every call is written to the audit log.
    """
    scorer = get_scorer()
    result = score_application(scorer, application)

    wording = check_wording(result["reasons"])
    if not wording["passed"]:
        raise ValueError(f"Blocked: a reason named a protected characteristic ({wording['detail']})")

    decision_id = audit.log_decision(
        get_database_url(),
        domain=DOMAIN,
        model_version=scorer.model_version,
        score=result["score"],
        decision=result["decision"],
        reasons=result["reasons"],
        request=application.model_dump(mode="json"),
    )
    return LoanScore(
        decision_id=decision_id,
        score=result["score"],
        decision=result["decision"],
        reasons=[reason["reason"] for reason in result["reasons"]],
        needs_human=result["decision"] != "approve",
        model_version=scorer.model_version,
    )


if __name__ == "__main__":
    audit.create_decisions_table(get_database_url())
    server.run()
