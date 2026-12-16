"""Runs real questions through the policy search and the language model.

It checks three things that code can check:
  1. every answer cites only passages that were given to the model
  2. the answer cites the section where a person would expect the answer
  3. the model says it does not know when the rules do not cover a question

It does not check that a cited passage really supports the claim. The answers
are saved, so a person can read them.

Run from the project root (uses a small amount of API credit):
    python -m second_opinion.domains.lending.answer_check
"""

import json
from pathlib import Path

from second_opinion.domains.lending.ask_policy import TOP_K
from second_opinion.domains.lending.index_policies import NAMESPACE
from second_opinion.domains.lending.retrieval_check import QUESTIONS
from second_opinion.rag import vector_store
from second_opinion.rag.answer import answer_question
from second_opinion.rag.llm import get_model, get_model_name

RESULTS_PATH = Path("reports/lending_answer_check.json")

# Regulation B does not answer these, so the model should say so.
OUT_OF_SCOPE_QUESTIONS = [
    "What is the maximum interest rate a lender may charge on a personal loan?",
    "What credit score does an applicant need to be approved?",
    "How do I file my income tax return?",
]


def main() -> None:
    client = vector_store.get_client()
    model = get_model()

    questions = QUESTIONS + [(question, None) for question in OUT_OF_SCOPE_QUESTIONS]
    results = []
    for question, expected in questions:
        passages = vector_store.search(client, question, NAMESPACE, top_k=TOP_K)
        result = answer_question(model, question, passages)
        if expected:
            result["passed"] = result["status"] == "answered" and any(
                expected in citation["section"] for citation in result["citations"]
            )
        else:
            result["passed"] = result["status"] == "no_answer"
        results.append(result)
        print(f"{'ok  ' if result['passed'] else 'FAIL'} {result['status']:14} {question}")

    covered = results[: len(QUESTIONS)]
    out_of_scope = results[len(QUESTIONS) :]
    summary = {
        "model": get_model_name(),
        "passages_per_question": TOP_K,
        "covered_questions": len(covered),
        "answered_citing_expected_section": sum(r["passed"] for r in covered),
        "out_of_scope_questions": len(out_of_scope),
        "correctly_said_no_answer": sum(r["passed"] for r in out_of_scope),
        "answers_with_bad_citations": sum(r["status"] == "bad_citations" for r in results),
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
        "results": results,
    }
    RESULTS_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print({key: value for key, value in summary.items() if key != "results"})


if __name__ == "__main__":
    main()
