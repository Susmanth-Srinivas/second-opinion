"""Scores the labels a classifier gave against the correct labels."""

from sklearn.metrics import confusion_matrix, precision_recall_fscore_support


def score_predictions(correct: list[str], predicted: list[str], labels: list[str]) -> dict:
    """Return accuracy, the numbers for each label, and the confusion matrix.

    precision: of the reasons given this label, the share that really have it
    recall:    of the reasons that really have this label, the share that got it
    f1:        one number that is only high when both are high
    macro_f1:  the average f1 of the labels, so every label counts the same

    A prediction that is not one of the labels counts as wrong.
    """
    total = len(correct)
    right = sum(a == b for a, b in zip(correct, predicted))

    precision, recall, f1, count = precision_recall_fscore_support(
        correct, predicted, labels=labels, average=None, zero_division=0
    )
    per_label = {
        label: {
            "precision": round(float(precision[i]), 4),
            "recall": round(float(recall[i]), 4),
            "f1": round(float(f1[i]), 4),
            "reasons": int(count[i]),
        }
        for i, label in enumerate(labels)
    }
    matrix = confusion_matrix(correct, predicted, labels=labels)

    return {
        "total": total,
        "right": right,
        "accuracy": round(right / total, 4),
        "macro_f1": round(float(f1.mean()), 4),
        "per_label": per_label,
        # Row = correct label, column = predicted label, in the order of labels.
        "confusion_matrix": {"labels": labels, "rows": matrix.tolist()},
        "not_a_label": sum(label not in labels for label in predicted),
    }


def score_with_details(test_set: list[dict], predicted: list[str], labels: list[str]) -> dict:
    """Score the predictions for a test set, and add the tricky reasons and every mistake.

    Each item of the test set has id, reason, label and tricky.
    """
    correct = [reason["label"] for reason in test_set]
    result = score_predictions(correct, predicted, labels)

    tricky = [a == b for reason, a, b in zip(test_set, correct, predicted) if reason["tricky"]]
    result["tricky_total"] = len(tricky)
    result["tricky_right"] = sum(tricky)
    result["mistakes"] = [
        {"id": reason["id"], "reason": reason["reason"], "correct": a, "predicted": b}
        for reason, a, b in zip(test_set, correct, predicted)
        if a != b
    ]
    return result


def likely_range(right: int, total: int) -> tuple[float, float]:
    """The range the true accuracy probably lies in (95% Wilson interval).

    A score on a small test set is only an estimate. With 91 reasons, 86 right
    could come from a model whose true accuracy is anywhere in this range.
    """
    z = 1.96
    share = right / total
    middle = share + z * z / (2 * total)
    spread = z * ((share * (1 - share) + z * z / (4 * total)) / total) ** 0.5
    bottom = 1 + z * z / total
    return round((middle - spread) / bottom, 4), round((middle + spread) / bottom, 4)
