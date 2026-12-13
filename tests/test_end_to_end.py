"""One full run through the real API, model and database.

Skipped when the database or the saved model is not available. The test
removes the decision row it creates.
"""

import json
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from second_opinion.api.main import app
from second_opinion.domains.lending.scorer import MODEL_PATH, load_scorer

EXAMPLE_PATH = Path("examples/lending_application.json")


def test_load_scorer_needs_a_model_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_scorer(tmp_path / "missing.joblib")


def test_example_request_is_scored_and_logged(database_url):
    if not MODEL_PATH.exists():
        pytest.skip("The model has not been trained on this machine")

    application = json.loads(EXAMPLE_PATH.read_text())

    # Using TestClient in a "with" block runs the real startup code.
    with TestClient(app) as client:
        response = client.post("/score", json=application)

    assert response.status_code == 200
    body = response.json()
    try:
        assert 0 <= body["score"] <= 1
        assert body["decision"] in {"approve", "review", "decline"}
        assert len(body["reasons"]) == 3

        with psycopg.connect(database_url) as conn:
            row = conn.execute(
                "SELECT score, decision FROM decisions WHERE id = %s", (body["decision_id"],)
            ).fetchone()
        assert row == (body["score"], body["decision"])
    finally:
        with psycopg.connect(database_url) as conn:
            conn.execute("DELETE FROM decisions WHERE id = %s", (body["decision_id"],))
