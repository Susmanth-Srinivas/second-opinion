"""The scoring API.

Run from the project root:
    uvicorn second_opinion.api.main:app --reload

Then open http://127.0.0.1:8000/docs to try it in the browser.
"""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, Union

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from second_opinion import settings
from second_opinion.api import audit, healthcare, reviews
from second_opinion.api.access import check_access
from second_opinion.data_loading import storage
from second_opinion.domains.healthcare import scorer as healthcare_scorer
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.domains.lending.scorer import (
    MODEL_PATH,
    MODEL_S3_KEY,
    load_scorer,
    score_application,
)

DOMAIN = "lending"


class Reason(BaseModel):
    feature: str
    reason: str
    value: Optional[Union[float, str]]
    typical_value: Optional[float]
    impact: float


class ScoreResponse(BaseModel):
    decision_id: int
    score: float
    decision: str
    reasons: list[Reason]
    model_version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the API starts: load settings, the model and the table."""
    load_dotenv(".env")
    app.state.database_url = settings.get_database_url()

    # Use the local model file. If it is missing, fetch it from S3.
    if not MODEL_PATH.exists():
        storage.download_file(MODEL_S3_KEY, MODEL_PATH)
    app.state.scorer = load_scorer(MODEL_PATH)

    # The healthcare model is optional. Without its file, lending still works
    # and the healthcare endpoint answers that its model is not loaded.
    app.state.healthcare_scorer = None
    if not healthcare_scorer.MODEL_PATH.exists():
        try:
            storage.download_file(healthcare_scorer.MODEL_S3_KEY, healthcare_scorer.MODEL_PATH)
        except Exception as error:   # no file in S3, or no S3 at all
            print(f"Healthcare model not loaded: {error}")
    if healthcare_scorer.MODEL_PATH.exists():
        app.state.healthcare_scorer = healthcare_scorer.load_scorer()

    audit.create_decisions_table(app.state.database_url)

    with reviews.open_review_graphs(
        app.state.database_url, app.state.scorer, app.state.healthcare_scorer
    ) as graphs:
        app.state.review_graph = graphs["lending"]
        app.state.healthcare_review_graph = graphs["healthcare"]
        yield


app = FastAPI(title="Second Opinion", lifespan=lifespan)
app.include_router(reviews.router)
app.include_router(healthcare.router)


REVIEW_PAGE = Path(__file__).parent / "static" / "review.html"


@app.get("/", include_in_schema=False)
def review_page() -> FileResponse:
    """The screen for the person who reviews cases. It holds no data itself:
    it asks for the API key and then calls the endpoints below."""
    return FileResponse(REVIEW_PAGE)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/score", response_model=ScoreResponse, dependencies=[Depends(check_access)])
def score(application: LoanApplication) -> ScoreResponse:
    """Score a loan application, decide, explain, and log the decision."""
    scorer = app.state.scorer
    result = score_application(scorer, application)

    decision_id = audit.log_decision(
        app.state.database_url,
        domain=DOMAIN,
        model_version=scorer.model_version,
        score=result["score"],
        decision=result["decision"],
        reasons=result["reasons"],
        request=application.model_dump(mode="json"),
    )

    return ScoreResponse(
        decision_id=decision_id,
        score=result["score"],
        decision=result["decision"],
        reasons=result["reasons"],
        model_version=scorer.model_version,
    )
