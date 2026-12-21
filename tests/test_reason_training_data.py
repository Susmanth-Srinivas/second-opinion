"""Checks on the training data for the decline reason classifier."""

from second_opinion.domains.lending import reason_training_data as training_data
from second_opinion.domains.lending.reason_labels import (
    LABELS,
    TRAIN_PATH,
    VALIDATION_PATH,
    load_all_reasons,
    read_reasons,
)


def make(reason, label="vague"):
    return {"reason": reason, "label": label, "topic": "x"}


def test_normalize_ignores_case_and_punctuation():
    assert training_data.normalize("  Debt-to-income:  58%. ") == "debt to income 58%"


def test_only_agreed_reasons_are_kept():
    reasons = [make("a", "vague"), make("b", "specific")]
    assert training_data.keep_agreed(reasons, ["vague", "vague"]) == [reasons[0]]


def test_repeats_are_removed():
    reasons = [make("Other"), make("other."), make("Policy")]
    assert [r["reason"] for r in training_data.remove_repeats(reasons)] == ["Other", "Policy"]


def test_copies_of_test_reasons_are_removed():
    test_reasons = ["Unable to verify income", "Management decision"]
    reasons = [make("unable to verify income."), make("Unable to verify the income"), make("Too many late payments")]
    kept, removed = training_data.remove_test_copies(reasons, test_reasons)
    assert [r["reason"] for r in kept] == ["Too many late payments"]
    assert len(removed) == 2
    assert removed[0]["test_reason"] == "Unable to verify income"


def test_split_keeps_every_reason_once_and_every_label_in_both():
    reasons = [make(f"reason {n}", label) for label in LABELS for n in range(20)]
    train, validation = training_data.split(reasons)
    assert len(train) + len(validation) == 60
    assert len({r["reason"] + r["label"] for r in train + validation}) == 60
    assert training_data.count_labels(validation) == {label: 3 for label in LABELS}


def test_every_topic_belongs_to_a_label():
    assert set(training_data.TOPICS) == set(LABELS)


# The checks below read the saved training data.

def test_saved_data_has_valid_labels_and_no_repeats():
    reasons = read_reasons(TRAIN_PATH) + read_reasons(VALIDATION_PATH)
    assert all(reason["label"] in LABELS for reason in reasons)
    texts = [training_data.normalize(reason["reason"]) for reason in reasons]
    assert len(texts) == len(set(texts))
    assert len({reason["id"] for reason in reasons}) == len(reasons)


def test_saved_data_has_no_copy_of_a_test_reason():
    """The most important check: the test set must stay unseen."""
    test_reasons = [reason["reason"] for reason in load_all_reasons()]
    reasons = read_reasons(TRAIN_PATH) + read_reasons(VALIDATION_PATH)
    kept, removed = training_data.remove_test_copies(reasons, test_reasons)
    assert removed == []
