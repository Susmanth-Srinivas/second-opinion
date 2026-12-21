"""Turns a readmission risk score into a decision for the healthcare domain.

The cut-offs were chosen on the validation stays. See docs/healthcare_notes.md
for the numbers behind them.
"""

STANDARD_BELOW = 0.08    # scores under this get a standard discharge
FOLLOW_UP_FROM = 0.20    # scores at or above this get a follow-up plan

STANDARD = "standard_discharge"
REVIEW = "review"        # a person has to look at the case
FOLLOW_UP = "follow_up"  # arrange a follow-up before the patient leaves


def make_decision(score: float) -> str:
    """Return standard_discharge, review or follow_up for a score between 0 and 1."""
    if score < STANDARD_BELOW:
        return STANDARD
    if score < FOLLOW_UP_FROM:
        return REVIEW
    return FOLLOW_UP
