"""Compares the labels of the person with the labels the test set came with.

Run from the project root:
    python -m second_opinion.domains.lending.label_agreement
"""

import json
from collections import Counter
from pathlib import Path

from second_opinion.domains.lending.reason_labels import load_all_reasons, load_person_labels

RESULTS_PATH = Path("reports/lending_label_agreement.json")


def cohen_kappa(first: list[str], second: list[str]) -> float:
    """Agreement between two labelers, corrected for agreeing by chance.

    1 means they always agree. 0 means no better than chance.
    """
    total = len(first)
    observed = sum(a == b for a, b in zip(first, second)) / total

    first_counts, second_counts = Counter(first), Counter(second)
    by_chance = sum(
        (first_counts[label] / total) * (second_counts[label] / total) for label in first_counts
    )
    if by_chance == 1:
        return 1.0
    return (observed - by_chance) / (1 - by_chance)


def compare(test_set: list[dict], person_labels: dict) -> dict:
    """Return the agreement numbers and the reasons that were labeled differently."""
    labeled = [reason for reason in test_set if reason["id"] in person_labels]
    first = [reason["first_label"] for reason in labeled]
    second = [person_labels[reason["id"]] for reason in labeled]
    tricky = [a == b for reason, a, b in zip(labeled, first, second) if reason["tricky"]]

    return {
        "reasons_in_test_set": len(test_set),
        "labeled_by_person": len(labeled),
        "same_label": sum(a == b for a, b in zip(first, second)),
        "agreement": round(sum(a == b for a, b in zip(first, second)) / len(labeled), 4),
        "cohen_kappa": round(cohen_kappa(first, second), 4),
        "tricky_reasons": len(tricky),
        "tricky_same_label": sum(tricky),
        "different": [
            {
                "id": reason["id"],
                "reason": reason["reason"],
                "first_label": a,
                "person_label": b,
                "final_label": reason["label"] or "removed from the test set",
                "why_first_label": reason["why"],
            }
            for reason, a, b in zip(labeled, first, second)
            if a != b
        ],
    }


def main() -> None:
    test_set = load_all_reasons()
    person_labels = load_person_labels()
    if not person_labels:
        print("No labels yet. Run: python -m second_opinion.domains.lending.label_reasons")
        return

    result = compare(test_set, person_labels)
    RESULTS_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"Labeled: {result['labeled_by_person']} of {result['reasons_in_test_set']}")
    print(f"Same label: {result['same_label']} ({result['agreement']:.0%})")
    print(f"Cohen's kappa: {result['cohen_kappa']}")
    print(f"Tricky reasons with the same label: {result['tricky_same_label']} of {result['tricky_reasons']}")
    for item in result["different"]:
        print(f"\n{item['id']}: {item['reason']}")
        print(f"  you: {item['person_label']}, first label: {item['first_label']}")
        print(f"  why: {item['why_first_label']}")


if __name__ == "__main__":
    main()
