"""Checks that protected characteristics are caught in reasons and explanations."""

import pytest

from second_opinion.agent.graph import BLOCKED_EXPLANATION, Review
from second_opinion.domains.lending import reason_codes, review
from second_opinion.domains.lending.protected_terms import find_protected_terms
from tests.test_agent import GOOD, FakeModel, run

NAMES_AGE = Review(follows_rules=True, concerns=[], explanation="The applicant is elderly [1].")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("The applicant is 67 years old", ["age"]),
        ("Declined because of her AGE", ["age"]),
        ("The applicant is unmarried", ["marital status"]),
        ("She is a single mother", ["marital status"]),
        ("Part of the income comes from public assistance", ["public assistance income"]),
        ("The applicant is a Muslim woman", ["religion", "sex"]),
        ("The zip code has many defaults", ["location"]),
    ],
)
def test_protected_terms_are_found(text, expected):
    assert find_protected_terms(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "The average balance and the percentage of credit in use are high",
        "There is a single reason for the decision",
        "Account age and the average age of accounts are lower than typical",
        "The agent managed the mortgage account",
        "The age of the oldest installment account is a scored factor",
    ],
)
def test_normal_credit_words_are_not_blocked(text):
    assert find_protected_terms(text) == []


def test_no_reason_the_model_can_give_is_blocked():
    """Every label we use must pass, or good decisions would be blocked."""
    for feature in reason_codes.FEATURE_LABELS:
        for value in (None, 0.0, 1.0, 2.0):
            assert find_protected_terms(reason_codes.make_reason(feature, value, 1.0)) == []


def test_reason_with_a_protected_term_fails_the_check():
    check = review.run_checks("decline", [{"feature": "dti", "reason": "Applicant is 67 years old"}])[-1]
    assert check["passed"] is False
    assert check["detail"] == "age"


def test_explanation_is_sent_back_once_and_can_be_fixed():
    model = FakeModel(NAMES_AGE, GOOD)
    result = run(model)
    assert result["attempts"] == 2
    assert result["needs_human"] is False
    assert "The explanation mentioned age" in model.messages[1]


def test_explanation_is_blocked_after_two_tries():
    result = run(FakeModel(NAMES_AGE, NAMES_AGE))
    assert result["review"]["explanation"] == BLOCKED_EXPLANATION
    assert "elderly" not in str(result["review"])
    assert result["needs_human"] is True
    assert result["human_reasons"] == ["Blocked explanation, it mentioned: age"]


def test_a_concern_may_name_the_characteristic_it_reports():
    concern = Review(
        follows_rules=False,
        concerns=["The reason uses age [2]."],
        explanation="One reason breaks a rule [2].",
    )
    result = run(FakeModel(concern))
    assert result["attempts"] == 1
    assert result["review"]["concerns"] == ["The reason uses age [2]."]
