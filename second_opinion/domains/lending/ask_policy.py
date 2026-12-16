"""Answers a question about the lending rules, with citations.

Run from the project root:
    python -m second_opinion.domains.lending.ask_policy "Can a lender consider age?"
"""

import sys

from second_opinion.domains.lending.index_policies import NAMESPACE
from second_opinion.rag import vector_store
from second_opinion.rag.answer import answer_question
from second_opinion.rag.llm import get_model

# With 5 passages, the definition of "prohibited basis" was missed (it ranked 7th)
# and the answer left out public assistance income. See docs/lending_rag_notes.md.
TOP_K = 8


def ask_policy(question: str) -> dict:
    """Find the closest policy passages and answer from them."""
    passages = vector_store.search(vector_store.get_client(), question, NAMESPACE, top_k=TOP_K)
    return answer_question(get_model(), question, passages)


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python -m second_opinion.domains.lending.ask_policy "your question"')
        return

    result = ask_policy(sys.argv[1])
    print(result["answer"])
    print(f"\nStatus: {result['status']}")
    for citation in result["citations"]:
        print(f"[{citation['number']}] {citation['document']} | {citation['section']}")


if __name__ == "__main__":
    main()
