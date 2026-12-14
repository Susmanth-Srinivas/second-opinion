"""Checks on the Pinecone code. A stand-in replaces the real Pinecone client."""

from types import SimpleNamespace

from second_opinion.rag import vector_store


class FakeIndex:
    def __init__(self):
        self.upserts = []
        self.queries = []

    def upsert(self, vectors, namespace, **options):
        self.upserts.append((vectors, namespace))

    def query(self, vector, top_k, namespace, include_metadata):
        self.queries.append((vector, top_k, namespace))
        match = SimpleNamespace(
            id="rule-0001", score=0.81234, metadata={"section": "Notices", "text": "Tell the applicant."}
        )
        return SimpleNamespace(matches=[match])


class FakeClient:
    """Embeds every text as [length of the text, 0.0]."""

    def __init__(self, existing_indexes=()):
        self.existing_indexes = set(existing_indexes)
        self.created = []
        self.embed_calls = []
        self.fake_index = FakeIndex()
        self.inference = SimpleNamespace(embed=self.embed)

    def embed(self, model, inputs, parameters):
        self.embed_calls.append((len(inputs), parameters["input_type"]))
        return [SimpleNamespace(values=[float(len(text)), 0.0]) for text in inputs]

    def has_index(self, name):
        return name in self.existing_indexes

    def create_index(self, **settings):
        self.created.append(settings)

    def Index(self, name):
        return self.fake_index


def test_index_is_created_only_when_missing():
    client = FakeClient()
    vector_store.create_index_if_missing(client)
    assert client.created[0]["name"] == vector_store.INDEX_NAME
    assert client.created[0]["dimension"] == vector_store.EMBEDDING_SIZE

    client = FakeClient(existing_indexes=[vector_store.INDEX_NAME])
    vector_store.create_index_if_missing(client)
    assert client.created == []


def test_texts_are_embedded_in_batches_and_keep_their_order():
    client = FakeClient()
    texts = ["x" * n for n in range(1, 201)]

    embeddings = vector_store.embed_texts(client, texts, "passage")

    assert [e[0] for e in embeddings] == [float(n) for n in range(1, 201)]
    assert client.embed_calls == [(96, "passage"), (96, "passage"), (8, "passage")]


def test_chunks_are_stored_with_their_text_and_source():
    client = FakeClient()
    chunks = [{"id": "rule-0000", "document": "Rule", "section": "Notices", "text": "abc"}]

    saved = vector_store.store_chunks(client, chunks, namespace="lending")

    vectors, namespace = client.fake_index.upserts[0]
    assert saved == 1
    assert namespace == "lending"
    assert vectors == [
        {
            "id": "rule-0000",
            "values": [3.0, 0.0],
            "metadata": {"document": "Rule", "section": "Notices", "text": "abc"},
        }
    ]


def test_search_embeds_the_question_as_a_query_and_returns_matches():
    client = FakeClient()

    matches = vector_store.search(client, "why?", namespace="lending", top_k=3)

    assert client.embed_calls == [(1, "query")]
    assert client.fake_index.queries == [([4.0, 0.0], 3, "lending")]
    assert matches == [
        {"id": "rule-0001", "similarity": 0.8123, "section": "Notices", "text": "Tell the applicant."}
    ]
