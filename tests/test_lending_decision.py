"""Checks on the rule that turns a score into a decision."""

from second_opinion.domains.lending import decision


def test_low_score_is_approved():
    assert decision.make_decision(0.05) == "approve"


def test_middle_score_goes_to_review():
    assert decision.make_decision(0.20) == "review"


def test_high_score_is_declined():
    assert decision.make_decision(0.45) == "decline"


def test_cut_offs_belong_to_the_higher_band():
    assert decision.make_decision(decision.APPROVE_BELOW) == "review"
    assert decision.make_decision(decision.DECLINE_FROM) == "decline"
