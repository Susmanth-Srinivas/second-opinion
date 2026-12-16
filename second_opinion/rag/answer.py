"""Answers a question using only the retrieved policy passages (RAG).

The passages are numbered in the prompt, and the model must cite them like
[1] or [2]. The citations are then checked in code, because a model can
make up a citation that looks real.
"""

import re

from langchain_core.prompts import ChatPromptTemplate

NO_ANSWER = "The policy passages do not answer this question."

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You answer questions about lending rules for a loan reviewer.\n"
            "Use only the numbered passages. Do not use anything else you know.\n"
            "After each statement, cite the passage that supports it, like [1].\n"
            "Keep the answer under 150 words.\n"
            f'If the passages do not answer the question, reply exactly: "{NO_ANSWER}"',
        ),
        ("human", "Passages:\n\n{passages}\n\nQuestion: {question}"),
    ]
)


def format_passages(passages: list[dict]) -> str:
    """Number the passages from 1, with their source above the text."""
    blocks = []
    for number, passage in enumerate(passages, start=1):
        blocks.append(f"[{number}] {passage['document']}\n{passage['text']}")
    return "\n\n".join(blocks)


def get_cited_numbers(answer: str) -> list[int]:
    """Return the passage numbers cited in an answer, in order, once each.

    Both [1][2] and [1, 2] are understood.
    """
    numbers = []
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer):
        for number in group.split(","):
            if int(number) not in numbers:
                numbers.append(int(number))
    return numbers


def answer_question(model, question: str, passages: list[dict]) -> dict:
    """Ask the model and return its answer with checked citations.

    status is one of:
      answered        every citation points to a passage that was given
      no_answer       the model said the passages do not cover the question
      bad_citations   a citation is missing or points to nothing
    """
    chain = PROMPT | model
    reply = chain.invoke({"passages": format_passages(passages), "question": question})
    answer = reply.text.strip()

    usage = reply.usage_metadata or {}

    cited = get_cited_numbers(answer)
    valid = [number for number in cited if 1 <= number <= len(passages)]

    if NO_ANSWER in answer and not cited:
        status = "no_answer"
    elif valid and valid == cited:
        status = "answered"
    else:
        status = "bad_citations"

    return {
        "question": question,
        "answer": answer,
        "status": status,
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "citations": [
            {
                "number": number,
                "id": passages[number - 1]["id"],
                "document": passages[number - 1]["document"],
                "section": passages[number - 1]["section"],
            }
            for number in valid
        ],
    }
