"""Scores what exists before any fine tuning, on the test set of decline reasons.

Run from the project root (uses a small amount of API credit):
    python -m second_opinion.domains.lending.reason_baselines
"""

import json
from pathlib import Path

from second_opinion.domains.lending import reason_classifiers
from second_opinion.domains.lending.reason_labels import LABELS, load_test_set
from second_opinion.evaluation.classification import score_with_details
from second_opinion.rag.llm import get_model, get_model_name

RESULTS_PATH = Path("reports/lending_reason_baselines.json")


def score_word_list(test_set: list[dict]) -> dict:
    """The word list only knows protected or not, so the other two labels are merged."""
    merged = [
        {**reason, "label": "protected" if reason["label"] == "protected" else "not protected"}
        for reason in test_set
    ]
    predicted = [reason_classifiers.classify_with_word_list(r["reason"]) for r in test_set]
    return score_with_details(merged, predicted, ["protected", "not protected"])


def print_summary(name: str, result: dict) -> None:
    print(f"\n{name}: {result['right']} of {result['total']} right ({result['accuracy']:.1%}), "
          f"tricky {result['tricky_right']} of {result['tricky_total']}")
    for label, numbers in result["per_label"].items():
        print(f"  {label:14} precision {numbers['precision']:.2f}  recall {numbers['recall']:.2f}")
    for mistake in result["mistakes"]:
        print(f"  wrong: {mistake['reason']}  (said {mistake['predicted']}, is {mistake['correct']})")


def main() -> None:
    test_set = load_test_set()
    reasons = [reason["reason"] for reason in test_set]

    results = {
        "test_reasons": len(test_set),
        "word_list": score_word_list(test_set),
        "claude": {
            "model": get_model_name(),
            **score_with_details(
                test_set, reason_classifiers.classify_with_llm(get_model(), reasons), list(LABELS)
            ),
        },
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print_summary("Word list (protected or not)", results["word_list"])
    print_summary(f"Claude ({results['claude']['model']})", results["claude"])


if __name__ == "__main__":
    main()
