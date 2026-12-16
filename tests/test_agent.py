"""Checks on the review agent. A stand-in replaces the language model."""

from second_opinion.agent.graph import Review, build_graph
from second_opinion.domains.lending import features, review
from second_opinion.domains.lending.protected_terms import find_protected_terms

PASSAGES = [
    {"id": "rule-0001", "document": "Rule", "section": "Notices", "text": "Give specific reasons."},
    {"id": "rule-0002", "document": "Rule", "section": "Bases", "text": "Do not use age."},
]
REASON = {"feature": "dti", "reason": "Debt to income ratio is higher than typical"}
GOOD = Review(follows_rules=True, concerns=[], explanation="The reasons are specific [1].")
BAD_CITATION = Review(follows_rules=True, concerns=[], explanation="The reasons are specific [9].")
CONCERN = Review(follows_rules=False, concerns=["Age was used [2]."], explanation="One reason breaks a rule [2].")


class FakeModel:
    """Returns the prepared reviews in order and remembers what it was asked."""

    def __init__(self, *reviews):
        self.reviews = list(reviews)
        self.messages = []

    def with_structured_output(self, schema, method):
        return self

    def invoke(self, messages):
        self.messages.append(messages[1][1])
        return self.reviews.pop(0)


def run(model, decision="approve", check_passed=True):
    graph = build_graph(
        model=model,
        instructions="Review the case.",
        score_case=lambda application: {"score": 0.1, "decision": decision, "reasons": [REASON]},
        find_rules=lambda decision, reasons: PASSAGES,
        run_checks=lambda decision, reasons: [
            {"name": "Example check", "passed": check_passed, "detail": "example detail"}
        ],
        find_protected_terms=find_protected_terms,
    )
    return graph.invoke({"application": {"annual_inc": 98765}})


def test_clean_approval_does_not_need_a_person():
    result = run(FakeModel(GOOD))
    assert result["needs_human"] is False
    assert result["human_reasons"] == []
    assert result["attempts"] == 1


def test_review_and_decline_always_need_a_person():
    assert run(FakeModel(GOOD), decision="review")["needs_human"] is True
    assert run(FakeModel(GOOD), decision="decline")["human_reasons"] == ["The decision is decline"]


def test_a_concern_or_a_failed_check_sends_an_approval_to_a_person():
    assert run(FakeModel(CONCERN))["human_reasons"] == ["The review raised a concern"]
    assert run(FakeModel(GOOD), check_passed=False)["human_reasons"] == ["Failed check: Example check"]


def test_wrong_citation_is_sent_back_once_and_can_be_fixed():
    model = FakeModel(BAD_CITATION, GOOD)
    result = run(model)
    assert result["attempts"] == 2
    assert result["citations_ok"] is True
    assert result["needs_human"] is False
    assert "wrong citation" not in model.messages[0]
    assert "wrong citation" in model.messages[1]


def test_agent_stops_after_two_bad_reviews_and_asks_a_person():
    result = run(FakeModel(BAD_CITATION, BAD_CITATION))
    assert result["attempts"] == 2
    assert result["needs_human"] is True
    assert "The review could not be backed by citations" in result["human_reasons"]


def test_model_sees_the_decision_but_not_the_whole_application():
    model = FakeModel(GOOD)
    run(model)
    assert "Debt to income ratio is higher than typical" in model.messages[0]
    assert "98765" not in model.messages[0]


def test_lending_checks_pass_for_a_normal_decline():
    assert all(check["passed"] for check in review.run_checks("decline", [REASON]))


def test_lending_checks_catch_bad_reasons():
    def failed(reasons):
        return [c["name"] for c in review.run_checks("decline", reasons) if not c["passed"]]

    assert failed([]) == ["There are 1 to 4 reasons"]
    assert failed([REASON] * 5) == ["There are 1 to 4 reasons"]
    assert failed([{"feature": "made_up", "reason": "x"}]) == [
        "Every reason is a factor the model really scored"
    ]


def test_lending_checks_catch_a_protected_feature(monkeypatch):
    monkeypatch.setattr(review, "get_model_features", lambda: (["dti", "age"], []))
    check = review.run_checks("decline", [REASON])[0]
    assert check["passed"] is False
    assert check["detail"] == "age"


def test_every_decision_has_rule_questions():
    assert set(review.RULE_QUESTIONS) == {"approve", "review", "decline"}
    assert not set(features.PROXY_COLUMNS) - review.BLOCKED_FEATURES


def test_rules_found_by_two_questions_are_kept_once(monkeypatch):
    monkeypatch.setattr(review.vector_store, "search", lambda *args: PASSAGES)
    assert review.find_rules(client=None, decision="decline") == PASSAGES
