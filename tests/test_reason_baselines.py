"""Checks on the scoring code and on the classifiers that need no model."""

import pytest

from second_opinion.domains.lending import reason_baselines, reason_classifiers
from second_opinion.domains.lending.reason_labels import LABELS, load_test_set
from second_opinion.evaluation.classification import score_predictions, score_with_details


def test_scores_match_a_hand_calculation():
    correct = ["a", "a", "a", "b", "b"]
    predicted = ["a", "a", "b", "b", "b"]
    result = score_predictions(correct, predicted, ["a", "b"])
    assert result["right"] == 4
    assert result["accuracy"] == 0.8
    assert result["per_label"]["a"] == {"precision": 1.0, "recall": 0.6667, "f1": 0.8, "reasons": 3}
    assert result["per_label"]["b"]["precision"] == 0.6667
    assert result["confusion_matrix"]["rows"] == [[2, 1], [0, 2]]


def test_an_answer_that_is_not_a_label_counts_as_wrong():
    result = score_predictions(["a", "b"], ["a", "none"], ["a", "b"])
    assert result["right"] == 1
    assert result["not_a_label"] == 1
    assert result["per_label"]["b"]["recall"] == 0


def test_details_list_mistakes_and_tricky_reasons():
    test_set = [
        {"id": "1", "reason": "x", "label": "a", "tricky": True},
        {"id": "2", "reason": "y", "label": "b", "tricky": False},
    ]
    result = score_with_details(test_set, ["b", "b"], ["a", "b"])
    assert result["tricky_total"] == 1
    assert result["tricky_right"] == 0
    assert result["mistakes"] == [{"id": "1", "reason": "x", "correct": "a", "predicted": "b"}]


@pytest.mark.parametrize(
    "answer, label",
    [
        ("specific", "specific"),
        ("Protected.", "protected"),
        ("Label: vague", "vague"),
        ("It is either vague or specific", "none"),
        ("I cannot say", "none"),
        ("", "none"),
    ],
)
def test_label_is_read_from_a_model_answer(answer, label):
    assert reason_classifiers.read_label(answer) == label


def test_instructions_name_every_label():
    for label in LABELS:
        assert label in reason_classifiers.INSTRUCTIONS


def test_word_list_is_scored_as_protected_or_not():
    result = reason_baselines.score_word_list(load_test_set())
    assert result["total"] == len(load_test_set())
    assert set(result["per_label"]) == {"protected", "not protected"}
    assert result["per_label"]["protected"]["reasons"] == 30


def test_llm_labels_come_back_in_order():
    class FakeLabeler:
        def with_structured_output(self, schema, method):
            return self

        def batch(self, requests, config):
            return [reason_classifiers.ReasonLabel(label="vague") for _ in requests]

    assert reason_classifiers.classify_with_llm(FakeLabeler(), ["x", "y"]) == ["vague", "vague"]


def test_instructions_do_not_give_away_a_test_reason():
    """An example in the instructions must not be one of the test questions."""
    instructions = reason_classifiers.INSTRUCTIONS.lower()
    for reason in load_test_set():
        assert reason["reason"].lower() not in instructions
    assert "540" not in instructions
