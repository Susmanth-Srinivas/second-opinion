"""Checks on the group comparison."""

from second_opinion.evaluation import fairness


def test_numbers_for_one_group():
    #                 flagged  flagged  not      not
    scores = [0.9, 0.8, 0.1, 0.2]
    outcomes = [1, 0, 1, 0]
    numbers = fairness.describe_group(scores, outcomes, flag_from=0.5)
    assert numbers["people"] == 4
    assert numbers["outcome_rate"] == 0.5
    assert numbers["flagged_rate"] == 0.5
    assert numbers["caught_rate"] == 0.5        # 1 of the 2 where it happened
    assert numbers["false_alarm_rate"] == 0.5   # 1 of the 2 where it did not
    assert numbers["too_small_to_judge"] is True


def test_groups_are_compared_and_missing_names_are_kept():
    scores = [0.9] * 300 + [0.1] * 300 + [0.9]
    outcomes = [1, 0] * 300 + [1]
    groups = ["a"] * 300 + ["b"] * 300 + [None]
    report = fairness.compare_groups(scores, outcomes, groups, flag_from=0.5)
    assert set(report) == {"everyone", "a", "b", "not recorded"}
    assert report["a"]["flagged_rate"] == 1.0
    assert report["b"]["flagged_rate"] == 0.0

    gap = fairness.largest_gap(report, "flagged_rate")
    assert gap == {"measure": "flagged_rate", "highest": "a", "lowest": "b", "gap": 1.0}


def test_small_groups_do_not_count_for_the_gap():
    report = fairness.compare_groups([0.9] * 300 + [0.1] * 5, [1] * 305, ["a"] * 300 + ["b"] * 5, 0.5)
    assert report["b"]["too_small_to_judge"] is True
    assert fairness.largest_gap(report, "flagged_rate")["gap"] is None


def test_auc_is_left_out_when_a_group_has_one_outcome_only():
    assert fairness.describe_group([0.2, 0.3], [0, 0], 0.5)["auc"] is None
