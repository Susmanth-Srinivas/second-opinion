"""The healthcare endpoint: scores a hospital discharge.

It uses the same Scorer, the same audit table and the same key check as
lending. Only the case, the model and the decision names differ.
"""

from fastapi import APIRouter, Depends, HTTPException, Request

from second_opinion.api import audit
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
