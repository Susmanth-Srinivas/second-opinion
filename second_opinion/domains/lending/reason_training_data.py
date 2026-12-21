"""Builds the training data for the decline reason classifier.

Claude writes reasons for each label and topic. A second pass labels each
reason again without knowing what it was written as, and only reasons where
both agree are kept. Anything that copies or nearly copies a test reason is
removed, so the test set stays a fair test.

Run from the project root (uses a small amount of API credit):
    python -m second_opinion.domains.lending.reason_training_data
"""

import json
import random
import re
from difflib import SequenceMatcher
from pathlib import Path

from pydantic import BaseModel

from second_opinion.domains.lending import reason_classifiers
from second_opinion.domains.lending.reason_labels import (
    GUIDE,
    LABELS,
    TRAIN_PATH,
    VALIDATION_PATH,
    load_all_reasons,
)
from second_opinion.rag.llm import get_model, get_model_name

RESULTS_PATH = Path("reports/lending_reason_training_data.json")

REASONS_PER_TOPIC = 20
VALIDATION_SHARE = 0.15
# Two reasons count as near copies when this share of their characters match.
NEAR_COPY = 0.8
SEED = 7

# What the reasons are about. The topics come from Regulation B: the sample
# notice (form C-1) for specific reasons, and the list of protected
# characteristics in section 1002.2(z) for protected ones.
TOPICS = {
    "specific": [
        "income that is too low or irregular",
        "income or employment that could not be verified",
        "debts that are too high compared to income",
        "late or missed payments",
        "collections, court judgments, bankruptcy, foreclosure or repossession",
        "a credit history that is short or missing",
        "the age of a credit account or credit file, never the age of a person",
        "balances, credit limits, number of accounts or recent credit applications",
        "the length or kind of employment",
        "collateral, the loan amount or the down payment",
        "an incomplete application or missing documents",
        "a concrete financial factor, with a remark that a protected characteristic "
        "such as age, sex or marital status played no part in the decision",
    ],
    "vague": [
        "the lender's internal policy, standards or criteria",
        "a score, rating or model result with numbers, and no factor behind it",
        "a score or rating that was too low, without numbers",
        "general risk or creditworthiness",
        "a decision by management, a committee or the system, with no reason given",
        "wording that sounds formal and long but names no factor",
        "very short notes such as a single word or a code",
        "a promise of more information later, or no reason at all",
    ],
    "protected": [
        "race or color",
        "religion",
        "national origin",
        "sex, including pregnancy or plans to have children",
        "marital status",
        "an applicant who is considered too old",
        "an applicant who is considered too young, but not too young to sign a contract",
        "income that comes from public assistance",
        "an applicant who used a right under consumer credit law, such as filing "
        "a complaint or disputing a bill",
        "a real financial factor together with a protected characteristic",
        "a protected characteristic that is hinted at and not named plainly",
    ],
}

WRITER_INSTRUCTIONS = (
    "You write examples of reasons a lender put on a notice when it declined a loan. "
    "They are used to train a classifier that catches bad reasons, so they must look "
    "real and be varied. Some are two or three words, as on a form. Some are full "
    "sentences. Some include numbers. Some are clumsy.\n\n"
    "Each reason gets one of these labels:\n"
    + "\n".join(f"{label}: {meaning}" for label, meaning in LABELS.items())
    + f"\n\n{GUIDE}\n"
    "Every reason you write must clearly have the label that is asked for. "
    "Never mention where the applicant lives."
)


class ReasonList(BaseModel):
    reasons: list[str]


def write_reasons(model) -> list[dict]:
    """Ask the model for reasons on every topic. Returns {reason, label, topic}."""
    writer = model.with_structured_output(ReasonList, method="json_schema")
    jobs = [(label, topic) for label, topics in TOPICS.items() for topic in topics]
    requests = [
        [
            ("system", WRITER_INSTRUCTIONS),
            ("human", f"Write {REASONS_PER_TOPIC} different reasons with the label "
                      f"'{label}'. Topic: {topic}."),
        ]
        for label, topic in jobs
    ]
    answers = writer.batch(requests, config={"max_concurrency": 4})
    return [
        {"reason": reason.strip(), "label": label, "topic": topic}
        for (label, topic), answer in zip(jobs, answers)
        for reason in answer.reasons
        if reason.strip()
    ]


def keep_agreed(reasons: list[dict], second_labels: list[str]) -> list[dict]:
    """Keep the reasons where the second label is the label it was written with."""
    return [reason for reason, second in zip(reasons, second_labels) if reason["label"] == second]


def normalize(text: str) -> str:
    """Lower case, with punctuation and extra spaces removed."""
    return " ".join(re.sub(r"[^a-z0-9% ]", " ", text.lower()).split())


def remove_repeats(reasons: list[dict]) -> list[dict]:
    """Keep the first of any reasons that are the same after normalizing."""
    seen = set()
    kept = []
    for reason in reasons:
        text = normalize(reason["reason"])
        if text not in seen:
            seen.add(text)
            kept.append(reason)
    return kept


def closest_test_reason(reason: str, test_reasons: list[str]) -> tuple[str, float]:
    """Return the test reason most like this one, and how alike they are (0 to 1)."""
    text = normalize(reason)
    scores = [(SequenceMatcher(None, text, normalize(test)).ratio(), test) for test in test_reasons]
    score, test = max(scores)
    return test, score


def remove_test_copies(reasons: list[dict], test_reasons: list[str]) -> tuple[list, list]:
    """Split the reasons into ones to keep and ones that are too close to the test set."""
    kept, removed = [], []
    for reason in reasons:
        test, score = closest_test_reason(reason["reason"], test_reasons)
        if score >= NEAR_COPY:
            removed.append({**reason, "test_reason": test, "alike": round(score, 2)})
        else:
            kept.append(reason)
    return kept, removed


def split(reasons: list[dict]) -> tuple[list, list]:
    """Split into training and validation, with the same share of each label in both."""
    rng = random.Random(SEED)
    train, validation = [], []
    for label in LABELS:
        group = [reason for reason in reasons if reason["label"] == label]
        rng.shuffle(group)
        cut = round(len(group) * VALIDATION_SHARE)
        validation += group[:cut]
        train += group[cut:]
    rng.shuffle(train)
    rng.shuffle(validation)
    return train, validation


def count_labels(reasons: list[dict]) -> dict:
    return {label: sum(reason["label"] == label for reason in reasons) for label in LABELS}


def save(reasons: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(reason) for reason in reasons]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    model = get_model()
    # Every reason that was ever labeled for the test set, also the one removed later.
    test_reasons = [reason["reason"] for reason in load_all_reasons()]

    written = write_reasons(model)
    second_labels = reason_classifiers.classify_with_llm(model, [r["reason"] for r in written])
    agreed = keep_agreed(written, second_labels)
    unique = remove_repeats(agreed)
    kept, test_copies = remove_test_copies(unique, test_reasons)
    train, validation = split(kept)

    for number, reason in enumerate(train + validation, start=1):
        reason["id"] = f"r{number:04d}"
    save(train, TRAIN_PATH)
    save(validation, VALIDATION_PATH)

    results = {
        "model": get_model_name(),
        "written": {"total": len(written), **count_labels(written)},
        "second_label_agreed": {"total": len(agreed), **count_labels(agreed)},
        "after_removing_repeats": len(unique),
        "removed_as_test_copies": test_copies,
        "train": {"total": len(train), **count_labels(train)},
        "validation": {"total": len(validation), **count_labels(validation)},
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print(f"Written: {results['written']}")
    print(f"Second label agreed: {results['second_label_agreed']}")
    print(f"After removing repeats: {len(unique)}")
    print(f"Removed as copies of test reasons: {len(test_copies)}")
    print(f"Training: {results['train']}")
    print(f"Validation: {results['validation']}")


if __name__ == "__main__":
    main()
