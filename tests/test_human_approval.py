"""Checks on pausing a case and recording the person's choice.

The graph tests use memory and a stand-in model. The database tests are
skipped without PostgreSQL and remove their own rows.
"""

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from second_opinion.agent import cases
from second_opinion.agent.graph import build_graph
from second_opinion.api.main import app
from tests.test_agent import GOOD, PASSAGES, REASON, FakeModel
from tests.test_api import VALID_APPLICATION

ANSWER = {"choice": "approve", "reviewer": "Test Person", "note": "Income was verified by phone."}


def make_graph(decision, checkpointer, save_case, save_outcome, model=None):
    return build_graph(
        model=model or FakeModel(GOOD),
        instructions="Review the case.",
        score_case=lambda application: {"score": 0.4, "decision": decision, "reasons": [REASON]},
        find_rules=lambda decision, reasons: PASSAGES,
        run_checks=lambda decision, reasons: [{"name": "Example", "passed": True, "detail": ""}],
        find_protected_terms=lambda text: [],
        checkpointer=checkpointer,
        save_case=save_case,
        save_outcome=save_outcome,
    )


def config(case_id):
    return {"configurable": {"thread_id": case_id}}


def test_risky_case_pauses_and_continues_after_the_answer():
    saved, outcomes = [], []
    graph = make_graph("decline", InMemorySaver(), saved.append, lambda *args: outcomes.append(args))

    graph.invoke({"case_id": "a", "application": {}}, config("a"))
    assert graph.get_state(config("a")).next == ("ask_person",)
    assert outcomes == []

    graph.invoke(Command(resume=ANSWER), config("a"))
    assert graph.get_state(config("a")).next == ()
    assert outcomes == [("a", ANSWER)]
    assert len(saved) == 1  # continuing must not save the case again


def test_clean_approval_does_not_pause():
    saved = []
    graph = make_graph("approve", InMemorySaver(), saved.append, None)
    graph.invoke({"case_id": "b", "application": {}}, config("b"))
    assert graph.get_state(config("b")).next == ()
    assert len(saved) == 1


def test_paused_case_survives_a_restart():
    """A new graph with the same saved state can finish the case."""
    memory, outcomes = InMemorySaver(), []
    first = make_graph("decline", memory, lambda state: None, None)
    first.invoke({"case_id": "c", "application": {}}, config("c"))

    # This model has no replies left, so the test fails if it is asked again.
    second = make_graph(
        "decline", memory, None, lambda *args: outcomes.append(args), model=FakeModel()
    )
    second.invoke(Command(resume=ANSWER), config("c"))
    assert outcomes == [("c", ANSWER)]


@pytest.fixture
def api(database_url, monkeypatch):
    """The review endpoints with the real database and a stand-in model."""
    cases.create_table(database_url)
    created = []

    def save_case(state):
        created.append(state["case_id"])
        cases.save_case(database_url, "pytest", "test", state)

    def use_decision(decision):
        app.state.database_url = database_url
        app.state.review_graph = make_graph(
            decision,
            InMemorySaver(),
            save_case,
            lambda case_id, outcome: cases.save_outcome(database_url, case_id, outcome),
        )
        return TestClient(app)

    yield use_decision
    with psycopg.connect(database_url) as conn:
        conn.execute("DELETE FROM case_reviews WHERE case_id = ANY(%s)", (created,))


def test_person_can_overrule_the_model(api):
    client = api("decline")
    case = client.post("/reviews", json=VALID_APPLICATION).json()
    assert case["status"] == "waiting"
    assert case["final_decision"] is None
    assert case["case_id"] in [row["case_id"] for row in client.get("/reviews/waiting").json()]

    decided = client.post(f"/reviews/{case['case_id']}/decision", json=ANSWER).json()
    assert decided["status"] == "decided"
    assert decided["model_decision"] == "decline"
    assert decided["final_decision"] == "approve"
    assert decided["decided_by"] == "person"
    assert decided["reviewer"] == "Test Person"
    assert case["case_id"] not in [row["case_id"] for row in client.get("/reviews/waiting").json()]


def test_a_case_cannot_be_decided_twice(api, database_url):
    client = api("decline")
    case_id = client.post("/reviews", json=VALID_APPLICATION).json()["case_id"]
    url = f"/reviews/{case_id}/decision"
    assert client.post(url, json=ANSWER).status_code == 200
    assert client.post(url, json={**ANSWER, "choice": "decline"}).status_code == 409
    # The database refuses it too, even if the API check is passed.
    with pytest.raises(cases.CaseNotWaiting):
        cases.save_outcome(database_url, case_id, ANSWER)
    assert client.get(f"/reviews/{case_id}").json()["final_decision"] == "approve"


def test_clean_approval_is_stored_as_decided_by_the_model(api):
    case = api("approve").post("/reviews", json=VALID_APPLICATION).json()
    assert case["status"] == "decided"
    assert case["final_decision"] == "approve"
    assert case["decided_by"] == "model"


@pytest.mark.parametrize(
    "change", [{"choice": "maybe"}, {"reviewer": ""}, {"note": "ok"}, {"note": " " * 20}]
)
def test_choice_needs_a_name_and_a_real_note(api, change):
    client = api("decline")
    case_id = client.post("/reviews", json=VALID_APPLICATION).json()["case_id"]
    response = client.post(f"/reviews/{case_id}/decision", json={**ANSWER, **change})
    assert response.status_code == 422
    assert client.get(f"/reviews/{case_id}").json()["status"] == "waiting"


def test_unknown_case_and_missing_keys_give_clear_errors(api):
    client = api("decline")
    assert client.get(f"/reviews/{uuid.uuid4()}").status_code == 404
    app.state.review_graph = None
    assert client.post("/reviews", json=VALID_APPLICATION).status_code == 503
