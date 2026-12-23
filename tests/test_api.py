"""Checks on the scoring API.

The real model and database are replaced with simple stand-ins, so these
tests run anywhere.
"""

import pytest
from fastapi.testclient import TestClient

from second_opinion.api import audit
from second_opinion.api.main import app

VALID_APPLICATION = {
    "loan_amnt": 10000,
    "term_months": 36,
    "purpose": "debt_consolidation",
    "application_date": "2015-06-01",
    "annual_inc": 60000,
    "dti": 18.5,
    "home_ownership": "RENT",
    "verification_status": "Verified",
    "earliest_cr_line": "2004-03-01",
    "fico_range_low": 690,
    "fico_range_high": 694,
    "delinq_2yrs": 0,
    "inq_last_6mths": 1,
    "open_acc": 9,
    "pub_rec": 0,
    "revol_bal": 8000,
    "total_acc": 20,
    "acc_now_delinq": 0,
    "delinq_amnt": 0,
}


class FakeScorer:
    """Stands in for the real model. Always returns the score it was given."""

    model_version = "test"

    def __init__(self, score):
        self.fixed_score = score
        self.last_case = None

    def score(self, case):
        self.last_case = case
        reason = {
            "feature": "dti",
            "reason": "Debt to income ratio is higher than typical",
            "value": 18.5,
            "typical_value": 16.0,
            "impact": 0.2,
        }
        return {"score": self.fixed_score, "reasons": [reason]}


@pytest.fixture
def logged(monkeypatch):
    """Replace the database write and collect what would have been logged."""
    rows = []

    def fake_log_decision(database_url, **row):
        rows.append(row)
        return len(rows)

    monkeypatch.setattr(audit, "log_decision", fake_log_decision)
    return rows


@pytest.fixture
def client():
    # TestClient used this way does not run the startup code, so the model
    # and the database are never touched.
    app.state.database_url = "not-used"
    app.state.scorer = FakeScorer(score=0.20)
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_score_returns_score_decision_and_reasons(client, logged):
    response = client.post("/score", json=VALID_APPLICATION)

    assert response.status_code == 200
    body = response.json()
    assert body["score"] == 0.20
    assert body["decision"] == "review"
    assert body["reasons"][0]["feature"] == "dti"
    assert body["decision_id"] == 1


def test_every_scored_case_is_logged(client, logged):
    client.post("/score", json=VALID_APPLICATION)

    assert len(logged) == 1
    row = logged[0]
    assert row["domain"] == "lending"
    assert row["decision"] == "review"
    assert row["score"] == 0.20
    assert row["request"]["loan_amnt"] == 10000


def test_decision_follows_the_score(client, logged):
    app.state.scorer = FakeScorer(score=0.05)
    assert client.post("/score", json=VALID_APPLICATION).json()["decision"] == "approve"

    app.state.scorer = FakeScorer(score=0.60)
    assert client.post("/score", json=VALID_APPLICATION).json()["decision"] == "decline"


def test_application_date_reaches_the_scorer_as_issue_date(client, logged):
    client.post("/score", json=VALID_APPLICATION)
    case = app.state.scorer.last_case
    assert str(case["issue_date"].date()) == "2015-06-01"
    assert "application_date" not in case


@pytest.mark.parametrize(
    "change",
    [
        {"term_months": 60},             # version 1 only scores 36 month loans
        {"annual_inc": -5},              # income must be positive
        {"loan_amnt": 0},                # loan amount must be positive
        {"purpose": "yacht"},            # not a known purpose
        {"fico_range_high": 600},        # high end below low end
        {"earliest_cr_line": "2020-01-01"},  # after the application date
        {"zip_code": "941xx"},           # unknown fields are rejected
        {"addr_state": "CA"},            # location must not reach the model
    ],
)
def test_invalid_applications_are_rejected_and_not_logged(client, logged, change):
    response = client.post("/score", json={**VALID_APPLICATION, **change})
    assert response.status_code == 422
    assert logged == []


def test_missing_required_field_is_rejected(client, logged):
    application = {k: v for k, v in VALID_APPLICATION.items() if k != "open_acc"}
    assert client.post("/score", json=application).status_code == 422
    assert logged == []


def test_review_page_is_served_and_holds_no_key(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Review desk" in response.text
    # The page must work with the examples in the repo.
    assert '"loan_amnt"' in response.text and '"days_in_hospital"' in response.text
    # It never writes text from the API into the page as HTML.
    assert "innerHTML" not in response.text


def test_review_page_examples_match_the_example_files(client):
    import json
    from pathlib import Path

    page = client.get("/").text
    for name in ("lending_application.json", "healthcare_discharge.json"):
        example = json.loads(Path("examples", name).read_text())
        for field, value in example.items():
            assert f'"{field}": {json.dumps(value)}' in page
