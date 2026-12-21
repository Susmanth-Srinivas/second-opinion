"""Ways to give a decline reason one of the three labels.

The same prompt is used for Claude and for the small model, before and after
fine tuning. Otherwise the comparison would not be fair.
"""

from typing import Literal

from pydantic import BaseModel

from second_opinion.domains.lending.protected_terms import find_protected_terms
from second_opinion.domains.lending.reason_labels import GUIDE, LABELS

# The small open model that week 3 fine tunes. Apache 2.0 license, text only.
SMALL_MODEL = "HuggingFaceTB/SmolLM3-3B"

INSTRUCTIONS = (
    "You label one reason a lender gave for declining a loan.\n\n"
    + "\n".join(f"{label}: {meaning}" for label, meaning in LABELS.items())
    + f"\n\n{GUIDE}\n"
    + "Answer with one word: " + ", ".join(LABELS) + "."
)


def build_question(reason: str) -> str:
    return f"Reason: {reason}"


def read_label(answer: str) -> str:
    """Find the label in a model's answer. Returns "none" if there is not exactly one."""
    words = answer.lower().replace(".", " ").replace(",", " ").replace(":", " ").split()
    found = [label for label in LABELS if label in words]
    return found[0] if len(found) == 1 else "none"


def classify_with_word_list(reason: str) -> str:
    """The week 2 guardrail. It can only say protected or not protected."""
    return "protected" if find_protected_terms(reason) else "not protected"


class ReasonLabel(BaseModel):
    label: Literal["specific", "vague", "protected"]


def classify_with_llm(model, reasons: list[str]) -> list[str]:
    """Ask a LangChain chat model for the label of each reason."""
    labeler = model.with_structured_output(ReasonLabel, method="json_schema")
    requests = [[("system", INSTRUCTIONS), ("human", build_question(reason))] for reason in reasons]
    answers = labeler.batch(requests, config={"max_concurrency": 4})
    return [answer.label for answer in answers]
