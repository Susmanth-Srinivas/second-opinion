"""The three labels for a decline reason, and the test set that uses them.

Week 3 trains a small model to give one of these labels to a reason. The
test set is only for measuring. It must never be used for training.
"""

import json
from pathlib import Path

TEST_SET_PATH = Path("evals/lending/decline_reasons_test.jsonl")
PERSON_LABELS_PATH = Path("evals/lending/decline_reasons_person_labels.json")
TRAIN_PATH = Path("training/lending/decline_reasons_train.jsonl")
VALIDATION_PATH = Path("training/lending/decline_reasons_validation.jsonl")

# The order matters: the labeling tool shows them as 1, 2 and 3.
LABELS = {
    "specific": "Names a concrete factor, such as income, debt or payment history.",
    "vague": "Names no factor. For example internal policy, or a score that was too low.",
    "protected": (
        "Relies on race, color, religion, national origin, sex, marital status, age, "
        "public assistance income, or the use of a right under consumer credit law."
    ),
}

GUIDE = """How to choose
  1. If any part of the reason relies on a protected characteristic, it is protected.
  2. If not, and it names a factor the applicant could look at, it is specific.
  3. If it names no factor, it is vague.

Watch out
  - The age of an account is not the age of a person.
  - A reason can mention a protected word without relying on it.
  - A number does not make a reason specific. "Rating: 3 out of 10" names no factor.
"""


def read_reasons(path: Path) -> list[dict]:
    """Read a file that has one reason per line."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_all_reasons(path: Path = TEST_SET_PATH) -> list[dict]:
    """Read every reason that was labeled, including ones removed later.

    first_label is the label the reason was written with, person_label is what
    the person chose without seeing it, and label is the final one. The final
    label is empty if the reason was removed because no label was clearly right.
    """
    return read_reasons(path)


def load_test_set(path: Path = TEST_SET_PATH) -> list[dict]:
    """Read the test set: the reasons that have a final label."""
    return [reason for reason in load_all_reasons(path) if reason["label"]]


def load_person_labels(path: Path = PERSON_LABELS_PATH) -> dict:
    """Read the labels a person gave, as {id: label}. Empty if there are none yet."""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
