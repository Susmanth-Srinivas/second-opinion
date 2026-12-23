"""Checks whether the readmission model treats groups of patients alike.

Race and gender are kept out of the model. They are read here from the raw
file, only for the test patients and only after scoring, to compare results.

Run from the project root:
    python -m second_opinion.domains.healthcare.fairness_check
"""

import json
from pathlib import Path

import pandas as pd

from second_opinion.domains.healthcare import decision, features
from second_opinion.domains.healthcare.loader import RAW_DATA_PATH, load_stays
from second_opinion.domains.healthcare.scorer import load_scorer
from second_opinion.evaluation.fairness import compare_groups, largest_gap
from second_opinion.features.split_groups import split_by_group

RESULTS_PATH = Path("reports/healthcare_fairness.json")
MEASURES = ["flagged_rate", "caught_rate", "false_alarm_rate", "auc"]


def age_band(age: int) -> str:
    if age < 40:
        return "under 40"
    if age < 60:
        return "40 to 59"
    if age < 80:
        return "60 to 79"
    return "80 and over"


def main() -> dict:
    scorer = load_scorer()
    stays = features.add_engineered_features(load_stays())
    _, _, test_part = split_by_group(stays, "patient_id")   # the same test patients as in training

    columns = scorer.numeric_features + scorer.categorical_features
    scores = scorer.pipeline.predict_proba(test_part[columns])[:, 1]
    outcomes = test_part[features.TARGET].to_numpy()

    # The protected columns, matched to the test stays by the stay's id.
    raw = pd.read_csv(RAW_DATA_PATH, na_values="?", low_memory=False).set_index("encounter_id")
    protected = raw.loc[test_part["stay_id"]]
    groupings = {
        "race": protected["race"].to_numpy(),
        "gender": protected["gender"].replace("Unknown/Invalid", None).to_numpy(),
        "age": test_part["age"].map(age_band).to_numpy(),
    }

    results = {
        "test_stays": int(len(test_part)),
        "flagged_means": f"follow_up, a score of {decision.FOLLOW_UP_FROM} or more",
        "groupings": {},
    }
    for name, groups in groupings.items():
        report = compare_groups(scores, outcomes, groups, decision.FOLLOW_UP_FROM)
        results["groupings"][name] = {
            "groups": report,
            "largest_gaps": [largest_gap(report, measure) for measure in MEASURES],
        }

    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    return results


def print_table(name: str, report: dict) -> None:
    print(f"\nBy {name}")
    headings = ["people", "returned", "avg score", "flagged", "caught", "false alarm", "AUC"]
    print(f"{'group':18}" + "".join(f"{heading:>13}" for heading in headings))
    for group, numbers in report.items():
        mark = " *" if numbers["too_small_to_judge"] else ""
        cells = [numbers["people"]] + [
            numbers[key] or 0
            for key in ("outcome_rate", "average_score", "flagged_rate", "caught_rate", "false_alarm_rate", "auc")
        ]
        print(f"{(group + mark):18}{cells[0]:>13}" + "".join(f"{cell:>13.3f}" for cell in cells[1:]))


if __name__ == "__main__":
    output = main()
    for grouping, content in output["groupings"].items():
        print_table(grouping, content["groups"])
        for gap in content["largest_gaps"]:
            print(f"  largest gap in {gap['measure']}: {gap.get('gap')} ({gap.get('highest')} vs {gap.get('lowest')})")
    print(f"\n* fewer than 200 people, too small to judge\nSaved {RESULTS_PATH}")
