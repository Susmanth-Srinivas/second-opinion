"""API endpoints for the review agent and the person who decides.

    POST /reviews                      review a loan application
    GET  /reviews/waiting              cases that wait for a person
    GET  /reviews/{case_id}            one case with everything known about it
    POST /reviews/{case_id}/decision   the person approves or declines

The two GET endpoints show cases of every domain. Healthcare has its own
endpoints to start a review and to decide it, in healthcare.py.
"""

import os
import uuid
from contextlib import contextmanager
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from second_opinion.agent import cases
from second_opinion.api.access import check_access
from second_opinion.domains.healthcare.review import build_healthcare_graph
from second_opinion.domains.lending.review import build_lending_graph
from second_opinion.domains.lending.schema import LoanApplication

DOMAIN = "lending"
NEEDED_KEYS = ("PINECONE_API_KEY", "ANTHROPIC_API_KEY")

# Every endpoint here needs the API key.
router = APIRouter(prefix="/reviews", tags=["reviews"], dependencies=[Depends(check_access)])


class PersonDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    choice: Literal["approve", "decline"]
    reviewer: str = Field(min_length=2, max_length=100, description="Who decided")
    note: str = Field(min_length=10, max_length=2000, description="Why, in a sentence")


@contextmanager
def open_review_graphs(database_url: str, scorer, healthcare_scorer=None):
    """Give the API one review graph per domain, as a dictionary.

    Paused cases are kept in PostgreSQL. Without the Pinecone and Claude keys
    there are no graphs, and only the score endpoints work. Without the
    healthcare model there is no healthcare graph.
    """
    cases.create_table(database_url)
    graphs = {"lending": None, "healthcare": None}
    if not all(os.environ.get(key) for key in NEEDED_KEYS):
        yield graphs
        return

    def pause_options(domain, model_version, checkpointer):
        return {
            "checkpointer": checkpointer,
            "save_case": lambda state: cases.save_case(database_url, domain, model_version, state),
            "save_outcome": lambda case_id, outcome: cases.save_outcome(database_url, case_id, outcome),
        }

    options = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    with ConnectionPool(database_url, min_size=1, max_size=5, kwargs=options) as pool:
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        graphs["lending"] = build_lending_graph(
            scorer=scorer, **pause_options(DOMAIN, scorer.model_version, checkpointer)
        )
        if healthcare_scorer is not None:
            graphs["healthcare"] = build_healthcare_graph(
                scorer=healthcare_scorer,
                **pause_options("healthcare", healthcare_scorer.model_version, checkpointer),
            )
        yield graphs


def get_graph(request: Request):
    graph = request.app.state.review_graph
    if graph is None:
        raise HTTPException(503, f"The review agent needs {' and '.join(NEEDED_KEYS)} in .env")
    return graph


def get_case_or_404(request: Request, case_id: str) -> dict:
    case = cases.get_case(request.app.state.database_url, case_id)
    if case is None:
        raise HTTPException(404, "There is no case with this id")
    return case


@router.post("")
def start_review(application: LoanApplication, request: Request) -> dict:
    """Run the agent. A risky case is saved and waits for a person."""
    case_id = str(uuid.uuid4())
    get_graph(request).invoke(
        {"case_id": case_id, "application": application.model_dump(mode="json")},
        config={"configurable": {"thread_id": case_id}},
    )
    return get_case_or_404(request, case_id)


@router.get("/waiting")
def get_waiting(request: Request) -> list[dict]:
    return cases.list_waiting(request.app.state.database_url)


@router.get("/{case_id}")
def get_review(case_id: str, request: Request) -> dict:
    return get_case_or_404(request, case_id)


@router.post("/{case_id}/decision")
def decide(case_id: str, decision: PersonDecision, request: Request) -> dict:
    """Record the person's choice and let the paused case finish."""
    graph = get_graph(request)
    if get_case_or_404(request, case_id)["domain"] == "healthcare":
        raise HTTPException(404, "This is a healthcare case. Use /healthcare/reviews to decide it")
    return resume_case(graph, request, case_id, decision.model_dump())


def resume_case(graph, request: Request, case_id: str, outcome: dict) -> dict:
    """Hand the person's choice to the paused graph. Shared by every domain."""
    if get_case_or_404(request, case_id)["status"] != "waiting":
        raise HTTPException(409, "This case was already decided")
    try:
        graph.invoke(Command(resume=outcome), config={"configurable": {"thread_id": case_id}})
    except cases.CaseNotWaiting:
        raise HTTPException(409, "This case was already decided") from None
    return get_case_or_404(request, case_id)
