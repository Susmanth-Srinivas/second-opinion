"""Puts the scores of all four classifiers of decline reasons in one table.

It runs no model. It only reads the results that the other programs saved.

Run from the project root:
    python -m second_opinion.domains.lending.reason_comparison
"""

import json
from pathlib import Path

from second_opinion.evaluation.classification import likely_range

BASELINES_PATH = Path("reports/lending_reason_baselines.json")
BEFORE_PATH = Path("reports/lending_reason_small_model_before.json")
AFTER_PATH = Path("reports/lending_reason_small_model_finetuned.json")
RESULTS_PATH = Path("reports/lending_reason_comparison.json")


def load_results() -> dict:
    """Return the saved test result of each classifier, by name."""
    baselines = json.loads(BASELINES_PATH.read_text(encoding="utf-8"))
    return {
        "Word list (protected or not)": baselines["word_list"],
        "Claude Haiku 5.5": baselines["claude"],
        "Small model before training": json.loads(BEFORE_PATH.read_text(encoding="utf-8")),
        "Small model after QLoRA": json.loads(AFTER_PATH.read_text(encoding="utf-8"))["test"],
    }


def summarize(result: dict) -> dict:
    """The numbers of one classifier that go in the table."""
    low, high = likely_range(result["right"], result["total"])
    protected = result["per_label"]["protected"]
    return {
        "right": result["right"],
        "total": result["total"],
        "accuracy": result["accuracy"],
        "likely_range": [low, high],
        "tricky_right": result["tricky_right"],
        "tricky_total": result["tricky_total"],
        # Of the protected reasons, the share that was caught.
        "protected_recall": protected["recall"],
        # Of the reasons flagged as protected, the share that really were.
        "protected_precision": protected["precision"],
        "mistakes": result["mistakes"],
    }


def find_shared_mistakes(summaries: dict) -> list[dict]:
    """List every reason that some classifier got wrong, with who got it wrong."""
    wrong = {}
    for name, summary in summaries.items():
        for mistake in summary["mistakes"]:
            entry = wrong.setdefault(mistake["id"], {"reason": mistake["reason"], "wrong_for": []})
            entry["wrong_for"].append(name)
    return [{"id": reason_id, **entry} for reason_id, entry in sorted(wrong.items())]


def main() -> None:
    summaries = {name: summarize(result) for name, result in load_results().items()}
    results = {"classifiers": summaries, "reasons_someone_got_wrong": find_shared_mistakes(summaries)}
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print("| | Right | Likely range | Tricky | Protected caught | Flags that were right |")
    print("|---|---|---|---|---|---|")
    for name, s in summaries.items():
        low, high = s["likely_range"]
        print(f"| {name} | {s['right']} of {s['total']} ({s['accuracy']:.1%}) | {low:.0%} to {high:.0%} "
              f"| {s['tricky_right']} of {s['tricky_total']} | {s['protected_recall']:.0%} "
              f"| {s['protected_precision']:.0%} |")


if __name__ == "__main__":
    main()
