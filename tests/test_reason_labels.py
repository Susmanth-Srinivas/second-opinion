"""Checks on the test set of decline reasons and on the agreement numbers."""

from collections import Counter

import pytest

from second_opinion.domains.lending import label_reasons
from second_opinion.domains.lending.label_agreement import cohen_kappa, compare
from second_opinion.domains.lending.reason_labels import (
    LABELS,
    load_all_reasons,
    load_person_labels,
    load_test_set,
)


def test_test_set_is_complete_and_has_no_repeats():
    test_set = load_all_reasons()
    assert len({reason["id"] for reason in test_set}) == len(test_set)
    assert len({reason["reason"].lower() for reason in test_set}) == len(test_set)
    for reason in test_set:
        assert reason["label"] in LABELS or reason["label"] is None
        assert reason["first_label"] in LABELS
        assert reason["reason"].strip() and reason["why"].strip()
        assert isinstance(reason["tricky"], bool)


def test_every_label_has_enough_reasons_and_tricky_ones():
    test_set = load_test_set()
    counts = Counter(reason["label"] for reason in test_set)
    tricky = Counter(reason["label"] for reason in test_set if reason["tricky"])
    for label in LABELS:
        assert counts[label] >= 25
        assert tricky[label] >= 5


def test_final_labels_follow_the_two_labelers():
    """Where both agreed, that is the final label. A removed reason is not in the test set."""
    person = load_person_labels()
    for reason in load_all_reasons():
        assert reason["person_label"] == person[reason["id"]]
        if reason["first_label"] == reason["person_label"]:
            assert reason["label"] == reason["first_label"]
    assert all(reason["label"] in LABELS for reason in load_test_set())


def test_person_labels_only_use_known_ids_and_labels():
    ids = {reason["id"] for reason in load_all_reasons()}
    for reason_id, label in load_person_labels().items():
        assert reason_id in ids
        assert label in LABELS


def test_kappa_is_1_for_full_agreement_and_0_for_chance():
    assert cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1
    assert cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0


def test_kappa_matches_a_hand_calculation():
    # 8 of 10 agree. By chance: 0.5 * 0.5 + 0.5 * 0.5 = 0.5. Kappa = 0.3 / 0.5.
    first = ["a"] * 5 + ["b"] * 5
    second = ["a"] * 4 + ["b"] + ["b"] * 4 + ["a"]
    assert cohen_kappa(first, second) == pytest.approx(0.6)


def test_compare_lists_the_reasons_labeled_differently():
    test_set = [
        {"id": "1", "reason": "x", "label": "vague", "first_label": "vague", "tricky": True, "why": "w"},
        {"id": "2", "reason": "y", "label": "specific", "first_label": "specific", "tricky": False, "why": "w"},
        {"id": "3", "reason": "z", "label": "specific", "first_label": "specific", "tricky": False, "why": "w"},
    ]
    result = compare(test_set, {"1": "specific", "2": "specific"})
    assert result["labeled_by_person"] == 2
    assert result["same_label"] == 1
    assert result["tricky_same_label"] == 0
    assert [item["id"] for item in result["different"]] == ["1"]


def test_labeling_tool_reads_answers_and_keeps_a_fixed_order():
    assert label_reasons.read_answer(" 1 ") == "specific"
    assert label_reasons.read_answer("3") == "protected"
    assert label_reasons.read_answer("B") == "back"
    assert label_reasons.read_answer("4") is None
    test_set = load_test_set()
    assert label_reasons.get_order(test_set) == label_reasons.get_order(test_set)
    assert label_reasons.get_order(test_set) != test_set
