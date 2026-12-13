"""Turns a risk score into a decision for the lending domain.

The cut-offs were chosen on the 2014 validation loans. See
docs/lending_model_notes.md for the numbers behind them.
"""

APPROVE_BELOW = 0.15   # scores under this are approved
DECLINE_FROM = 0.30    # scores at or above this are declined

APPROVE = "approve"
REVIEW = "review"      # a person has to look at the case
DECLINE = "decline"


def make_decision(score: float) -> str:
    """Return approve, review or decline for a risk score between 0 and 1."""
    if score < APPROVE_BELOW:
        return APPROVE
    if score < DECLINE_FROM:
        return REVIEW
    return DECLINE
