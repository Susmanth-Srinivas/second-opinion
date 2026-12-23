"""Compares how a model treats different groups of people, shared by every domain.

For each group it reports the same few numbers, so they can be put side by
side. The group is never a model input. It is only used here, after the
model has scored, to check the result.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from second_opinion.evaluation.classification import likely_range

# A group smaller than this is reported, but marked as too small to judge.
MIN_GROUP_SIZE = 200


def describe_group(scores, outcomes, flag_from: float) -> dict:
    """The numbers for one group.

    scores     the model's risk scores, 0 to 1
    outcomes   1 if the bad outcome happened, 0 if not
    flag_from  scores at or above this are flagged (the strictest decision)
    """
    scores = np.asarray(scores, dtype=float)
    outcomes = np.asarray(outcomes, dtype=int)
    flagged = scores >= flag_from
    happened = outcomes == 1

    low, high = likely_range(int(flagged.sum()), len(scores))
    result = {
        "people": int(len(scores)),
        "too_small_to_judge": bool(len(scores) < MIN_GROUP_SIZE),
        # How often the bad outcome really happened in this group.
        "outcome_rate": round(float(outcomes.mean()), 4),
        # caught_rate is a share of this many people, so it is shaky when this is small.
        "outcome_count": int(happened.sum()),
        # What the model expected on average. Close to outcome_rate is good.
        "average_score": round(float(scores.mean()), 4),
        # How often the model flags this group, with its likely range.
        "flagged_rate": round(float(flagged.mean()), 4),
        "flagged_rate_range": [round(low, 4), round(high, 4)],
        # Of the people where it happened, how many did the model flag?
        "caught_rate": round(float(flagged[happened].mean()), 4) if happened.any() else None,
        # Of the people where it did not happen, how many were flagged anyway?
        "false_alarm_rate": round(float(flagged[~happened].mean()), 4) if (~happened).any() else None,
        # How well the model ranks people inside this group. 0.5 is guessing.
        "auc": None,
    }
    if happened.any() and (~happened).any():
        result["auc"] = round(float(roc_auc_score(outcomes, scores)), 4)
    return result


def compare_groups(scores, outcomes, groups, flag_from: float) -> dict:
    """The numbers for every group, biggest group first, plus everyone together."""
    table = pd.DataFrame({"score": scores, "outcome": outcomes, "group": groups})
    table["group"] = table["group"].fillna("not recorded")

    report = {"everyone": describe_group(table["score"], table["outcome"], flag_from)}
    for name in table["group"].value_counts().index:
        part = table[table["group"] == name]
        report[str(name)] = describe_group(part["score"], part["outcome"], flag_from)
    return report


def largest_gap(report: dict, measure: str) -> dict:
    """The biggest difference in one measure between two groups that are big enough."""
    values = {
        name: numbers[measure]
        for name, numbers in report.items()
        if name != "everyone" and not numbers["too_small_to_judge"] and numbers[measure] is not None
    }
    if len(values) < 2:
        return {"measure": measure, "gap": None}
    highest = max(values, key=values.get)
    lowest = min(values, key=values.get)
    return {
        "measure": measure,
        "highest": highest,
        "lowest": lowest,
        "gap": round(values[highest] - values[lowest], 4),
    }
