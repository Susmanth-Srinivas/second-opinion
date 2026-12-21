"""Lets a person label the test reasons, without seeing the labels already given.

Labeling blind matters. If you see the first label, you tend to agree with it.

Run from the project root. You can stop at any time and continue later:
    python -m second_opinion.domains.lending.label_reasons
"""

import json
import random

from second_opinion.domains.lending.reason_labels import (
    GUIDE,
    LABELS,
    PERSON_LABELS_PATH,
    load_all_reasons,
    load_person_labels,
)

KEYS = {str(number): label for number, label in enumerate(LABELS, start=1)}


def get_order(test_set: list[dict]) -> list[dict]:
    """Mix the reasons, the same way every time, so the labels are not in blocks."""
    mixed = list(test_set)
    random.Random(7).shuffle(mixed)
    return mixed


def read_answer(answer: str) -> str | None:
    """Turn what was typed into a label, "back" or "quit". None if it is not valid."""
    answer = answer.strip().lower()
    if answer in KEYS:
        return KEYS[answer]
    return {"b": "back", "q": "quit"}.get(answer)


def save(labels: dict) -> None:
    PERSON_LABELS_PATH.write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    reasons = get_order(load_all_reasons())
    labels = load_person_labels()

    print("Label each reason a lender gave for declining a loan.\n")
    for number, (label, meaning) in enumerate(LABELS.items(), start=1):
        print(f"  {number} = {label}: {meaning}")
    print(f"\n{GUIDE}")
    print("Type 1, 2 or 3 and press Enter. b = go back one, q = save and stop.\n")

    position = 0
    while position < len(reasons):
        reason = reasons[position]
        if reason["id"] in labels:
            position += 1
            continue

        answer = read_answer(input(f"[{position + 1} of {len(reasons)}] {reason['reason']}\n> "))
        if answer is None:
            print("Please type 1, 2, 3, b or q.")
        elif answer == "quit":
            break
        elif answer == "back":
            if position > 0:
                position -= 1
                labels.pop(reasons[position]["id"], None)
                save(labels)
        else:
            labels[reason["id"]] = answer
            save(labels)
            position += 1

    done = len(labels)
    print(f"\nSaved {done} of {len(reasons)} labels in {PERSON_LABELS_PATH}.")
    if done == len(reasons):
        print("All done. Now run: python -m second_opinion.domains.lending.label_agreement")


if __name__ == "__main__":
    main()
