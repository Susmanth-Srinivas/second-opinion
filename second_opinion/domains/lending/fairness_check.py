"""Checks whether the lending model treats groups of applicants alike.

The Lending Club data holds no race, sex or age, so a real fair lending test
is not possible with it. This compares the groups the data does have: the
region of the country and the income band. Neither is a model input in this
form. Location is kept out of the model because it can stand in for a
protected group, which is the reason to look at it here.

Run from the project root (needs PostgreSQL):
    python -m second_opinion.domains.lending.fairness_check
"""

import json
from pathlib import Path

import pandas as pd

from second_opinion.domains.lending import decision, features
from second_opinion.domains.lending.loader import load_clean_loans
from second_opinion.domains.lending.scorer import load_scorer
from second_opinion.domains.lending.train_models import TRAIN_END, VALID_END
from second_opinion.evaluation.fairness import compare_groups, largest_gap
from second_opinion.features.split import split_by_time

RESULTS_PATH = Path("reports/lending_fairness.json")
MEASURES = ["flagged_rate", "caught_rate", "false_alarm_rate", "auc"]

# The four regions of the US Census Bureau.
REGIONS = {
    "Northeast": "CT ME MA NH RI VT NJ NY PA",
    "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}
STATE_TO_REGION = {state: region for region, states in REGIONS.items() for state in states.split()}


def income_band(income: float) -> str:
    if income < 40000:
        return "under $40,000"
    if income < 70000:
        return "$40,000 to $69,999"
    if income < 100000:
        return "$70,000 to $99,999"
    return "$100,000 and over"


def main() -> dict:
    scorer = load_scorer()
    loans = features.add_engineered_features(load_clean_loans())
    _, _, test_part = split_by_time(loans, "issue_date", TRAIN_END, VALID_END)   # the 2015 loans

    columns = scorer.numeric_features + scorer.categorical_features
    inputs = test_part[columns].astype({name: float for name in scorer.numeric_features})
    scores = scorer.pipeline.predict_proba(inputs)[:, 1]
    outcomes = test_part[features.TARGET].to_numpy()

    groupings = {
        "region": test_part["addr_state"].map(STATE_TO_REGION).to_numpy(),
        "income": test_part["annual_inc"].map(income_band).to_numpy(),
    }

    results = {
        "test_loans": int(len(test_part)),
        "flagged_means": f"decline, a score of {decision.DECLINE_FROM} or more",
        "groupings": {},
    }
    for name, groups in groupings.items():
        report = compare_groups(scores, outcomes, pd.Series(groups), decision.DECLINE_FROM)
        results["groupings"][name] = {
            "groups": report,
            "largest_gaps": [largest_gap(report, measure) for measure in MEASURES],
        }

    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    return results


if __name__ == "__main__":
    output = main()
    keys = ("people", "outcome_rate", "average_score", "flagged_rate", "caught_rate", "false_alarm_rate", "auc")
    for grouping, content in output["groupings"].items():
        print(f"\nBy {grouping}: " + ", ".join(keys))
        for group, numbers in content["groups"].items():
            print(f"  {group:22}" + "  ".join(str(numbers[key]) for key in keys))
        for gap in content["largest_gaps"]:
            print(f"  largest gap in {gap['measure']}: {gap.get('gap')} ({gap.get('highest')} vs {gap.get('lowest')})")
    print(f"\nSaved {RESULTS_PATH}")
