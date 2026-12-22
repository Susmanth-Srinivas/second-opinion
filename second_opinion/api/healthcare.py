"""The healthcare endpoints.

    POST /healthcare/score                       score a hospital discharge
    POST /healthcare/reviews                     let the agent review one
    POST /healthcare/reviews/{case_id}/decision  the person chooses

They use the same Scorer, the same agent graph, the same tables and the same
key check as lending. Only the case, the model, the rules and the decision
names differ. A healthcare case is read with GET /reviews/{case_id}.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from second_opinion.api import audit, reviews
from second_opinion.api.access import check_access
from second_opinion.domains.healthcare.schema import DischargeCase
from second_opinion.domains.healthcare.scorer import score_case

DOMAIN = "healthcare"

router = APIRouter(prefix="/healthcare", tags=["healthcare"], dependencies=[Depends(check_access)])


@router.post("/score")
def score(case: DischargeCase, request: Request) -> dict:
    """Score a discharge, decide, explain, and log the decision."""
    scorer = getattr(request.app.state, "healthcare_scorer", None)
    if scorer is None:
        raise HTTPException(status_code=503, detail="The healthcare model is not loaded")

    result = score_case(scorer, case)
    decision_id = audit.log_decision(
        request.app.state.database_url,
        domain=DOMAIN,
        model_version=scorer.model_version,
        score=result["score"],
        decision=result["decision"],
        reasons=result["reasons"],
        request=case.model_dump(mode="json"),
    )
    return {"decision_id": decision_id, **result, "model_version": scorer.model_version}


class PersonChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    choice: Literal["standard_discharge", "follow_up"]
    reviewer: str = Field(min_length=2, max_length=100, description="Who decided")
    note: str = Field(min_length=10, max_length=2000, description="Why, in a sentence")


def get_graph(request: Request):
    graph = getattr(request.app.state, "healthcare_review_graph", None)
    if graph is None:
        raise HTTPException(503, "The healthcare review agent is not available")
    return graph


@router.post("/reviews")
def start_review(case: DischargeCase, request: Request) -> dict:
    """Run the agent. Anything but a clean standard discharge waits for a person."""
    case_id = str(uuid.uuid4())
    get_graph(request).invoke(
        {"case_id": case_id, "application": case.model_dump(mode="json")},
        config={"configurable": {"thread_id": case_id}},
    )
    return reviews.get_case_or_404(request, case_id)


@router.post("/reviews/{case_id}/decision")
def decide(case_id: str, choice: PersonChoice, request: Request) -> dict:
    """Record the person's choice and let the paused case finish."""
    graph = get_graph(request)
    if reviews.get_case_or_404(request, case_id)["domain"] != DOMAIN:
        raise HTTPException(404, "This is not a healthcare case")
    return reviews.resume_case(graph, request, case_id, choice.model_dump())
