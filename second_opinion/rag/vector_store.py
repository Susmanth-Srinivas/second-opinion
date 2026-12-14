"""Stores policy chunks in Pinecone and searches them by meaning.

Each chunk of text is turned into a list of numbers (an embedding). Texts
with a similar meaning get similar numbers. Pinecone stores the numbers and
finds the chunks closest to a question.

One index holds every domain. Each domain has its own namespace, for
example "lending", so a search never mixes rules from different domains.
"""

import os

from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

INDEX_NAME = "second-opinion"
EMBEDDING_MODEL = "llama-text-embed-v2"   # runs on Pinecone's servers
EMBEDDING_SIZE = 1024                     # numbers per embedding
EMBED_BATCH_SIZE = 96                     # most texts the model takes at once
# The free Pinecone plan only offers this cloud and region.
CLOUD = "aws"
REGION = "us-east-1"


def get_client() -> Pinecone:
    load_dotenv(".env")
    return Pinecone(api_key=os.environ["PINECONE_API_KEY"])


def create_index_if_missing(client) -> None:
    if not client.has_index(INDEX_NAME):
        client.create_index(
            name=INDEX_NAME,
            dimension=EMBEDDING_SIZE,
            metric="cosine",
            spec=ServerlessSpec(cloud=CLOUD, region=REGION),
        )


def embed_texts(client, texts: list[str], input_type: str) -> list[list[float]]:
    """Turn texts into embeddings.

    input_type is "passage" for stored text and "query" for a question. The
    model embeds the two a little differently, so they must not be mixed up.
    """
    embeddings = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[start : start + EMBED_BATCH_SIZE]
        result = client.inference.embed(
            model=EMBEDDING_MODEL,
            inputs=batch,
            parameters={"input_type": input_type, "truncate": "END"},
        )
        embeddings += [list(item.values) for item in result]
    return embeddings


def store_chunks(client, chunks: list[dict], namespace: str) -> int:
    """Embed the chunks and save them. Returns how many were saved.

    A chunk with an id that already exists is overwritten, so running this
    twice does not create duplicates.
    """
    embeddings = embed_texts(client, [chunk["text"] for chunk in chunks], "passage")
    vectors = []
    for chunk, embedding in zip(chunks, embeddings):
        details = {key: value for key, value in chunk.items() if key != "id"}
        vectors.append({"id": chunk["id"], "values": embedding, "metadata": details})

    index = client.Index(INDEX_NAME)
    index.upsert(vectors=vectors, namespace=namespace, batch_size=100, show_progress=False)
    return len(vectors)


def search(client, question: str, namespace: str, top_k: int = 5) -> list[dict]:
    """Return the chunks closest in meaning to the question, best first."""
    question_embedding = embed_texts(client, [question], "query")[0]
    index = client.Index(INDEX_NAME)
    result = index.query(
        vector=question_embedding, top_k=top_k, namespace=namespace, include_metadata=True
    )
    return [
        {"id": match.id, "similarity": round(match.score, 4), **dict(match.metadata)}
        for match in result.matches
    ]
