"""Checks whether the passages a text cites really support what it says.

Week 2 checks in code that every citation points to a passage that exists.
That does not show the passage says what the text claims. Here a second
model, the judge, reads each claim next to the passages it cites.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

from second_opinion.rag.answer import get_cited_numbers

VERDICTS = ["supported", "partly", "not_supported"]

JUDGE_INSTRUCTIONS = (
    "You check a claim against the passages it cites.\n"
    "The claim comes from a review of one loan decision. Facts about that loan, "
    "given under 'The case', do not need to be in the passages. Judge only what "
    "the claim says about the rules.\n\n"
    "supported: the passages say everything the claim says about the rules.\n"
    "partly: the passages back the main point, but the claim adds a detail they do not contain.\n"
    "not_supported: the passages do not say it, or they say something different.\n\n"
    "Use only the passages. Do not use anything else you know about the rules."
)


class Verdict(BaseModel):
    why: str = Field(description="One sentence: what in the passages decides it")
    verdict: Literal["supported", "partly", "not_supported"]


def split_sentences(text: str) -> list[str]:
    """Split a text into sentences. A citation such as [1] stays with its sentence."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", text.strip())
    return [part.strip() for part in parts if part.strip()]


def get_claims(text: str) -> tuple[list[dict], list[str]]:
    """Return the sentences that cite a passage, and the ones that cite nothing."""
    claims, uncited = [], []
    for sentence in split_sentences(text):
        cited = get_cited_numbers(sentence)
        if cited:
            claims.append({"claim": sentence, "cited": cited})
        else:
            uncited.append(sentence)
    return claims, uncited


def build_question(claim: str, passages: list[str], case: str) -> str:
    numbered = "\n\n".join(f"Passage {n}:\n{text}" for n, text in enumerate(passages, start=1))
    return f"The case:\n{case}\n\nThe cited passages:\n\n{numbered}\n\nThe claim:\n{claim}"


def judge_claims(model, items: list[dict]) -> list[dict]:
    """Ask the judge about each item. An item has claim, passages (texts) and case."""
    judge = model.with_structured_output(Verdict, method="json_schema")
    requests = [
        [("system", JUDGE_INSTRUCTIONS),
         ("human", build_question(item["claim"], item["passages"], item["case"]))]
        for item in items
    ]
    answers = judge.batch(requests, config={"max_concurrency": 4})
    return [{"verdict": answer.verdict, "why": answer.why} for answer in answers]


def count_verdicts(verdicts: list[str]) -> dict:
    return {name: verdicts.count(name) for name in VERDICTS}
