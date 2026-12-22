"""Splits the healthcare policy files into chunks and stores them in Pinecone.

Run from the project root:
    python -m second_opinion.domains.healthcare.index_policies

Then try a search:
    python -m second_opinion.domains.healthcare.index_policies "What must a discharge plan include?"
"""

import sys

from second_opinion.domains.healthcare.fetch_policies import POLICY_FOLDER
from second_opinion.rag import vector_store
from second_opinion.rag.chunking import chunk_folder

NAMESPACE = "healthcare"


def main() -> None:
    client = vector_store.get_client()

    if len(sys.argv) > 1:
        for match in vector_store.search(client, sys.argv[1], NAMESPACE):
            print(f"\n{match['similarity']}  {match['document']}  |  {match['section']}")
            print(match["text"][:400])
        return

    chunks = chunk_folder(POLICY_FOLDER)
    vector_store.create_index_if_missing(client)
    saved = vector_store.store_chunks(client, chunks, NAMESPACE)
    print(f"Stored {saved} chunks in index '{vector_store.INDEX_NAME}', namespace '{NAMESPACE}'")


if __name__ == "__main__":
    main()
