"""Checks that a policy search returns the right section of Regulation B.

Each question has the section a person would expect to find the answer in.
The check counts how often that section is in the top results.

Run from the project root (needs the Pinecone index to be filled):
    python -m second_opinion.domains.lending.retrieval_check
"""

import json
from pathlib import Path

from second_opinion.domains.lending.index_policies import NAMESPACE
from second_opinion.rag import vector_store

RESULTS_PATH = Path("reports/lending_retrieval_check.json")
TOP_K = 5

# (question, text that the expected section heading contains)
QUESTIONS = [
    ("What must a lender tell an applicant when it denies a loan?", "1002.9"),
    ("How many days does a creditor have to notify an applicant of its decision?", "1002.9"),
    ("Is it enough to say the applicant did not reach the minimum credit score?", "1002.9"),
    ("Which characteristics of an applicant may never be used in a credit decision?", "1002.2"),
    ("Can a credit scoring system take the age of an applicant into account?", "1002.6"),
    ("May a lender consider that part of the income comes from public assistance?", "1002.6"),
    ("Can a creditor ask an applicant about their marital status?", "1002.5"),
    ("How long must a creditor keep the records of an application?", "1002.12"),
    ("When does a creditor have to give the applicant a copy of the appraisal?", "1002.14"),
    ("What are examples of reasons a lender can list on a denial notice?", "Form C-"),
    ("What is the purpose of Regulation B?", "1002.1 "),
    ("What does adverse action mean?", "1002.2"),
]


def main() -> None:
    client = vector_store.get_client()
    results = []
    for question, expected in QUESTIONS:
        matches = vector_store.search(client, question, NAMESPACE, top_k=TOP_K)
        sections = [match["section"] for match in matches]
        # Position of the first result from the expected section, or None.
        position = next((i + 1 for i, s in enumerate(sections) if expected in s), None)
        results.append(
            {
                "question": question,
                "expected": expected.strip(),
                "found_at": position,
                "top_section": sections[0],
            }
        )
        print(f"{'ok  ' if position else 'MISS'} {position or '-'}  {question}")

    found = sum(1 for r in results if r["found_at"])
    first = sum(1 for r in results if r["found_at"] == 1)
    summary = {
        "questions": len(results),
        "expected_section_in_top_5": found,
        "expected_section_is_first": first,
        "embedding_model": vector_store.EMBEDDING_MODEL,
        "results": results,
    }
    RESULTS_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"\nExpected section in the top {TOP_K}: {found} of {len(results)}")
    print(f"Expected section is the first result: {first} of {len(results)}")


if __name__ == "__main__":
    main()
