# Lending policy search: notes

All numbers below were measured on 2026-12-13.

## Documents

Regulation B (12 CFR Part 1002), Subpart A, from the government eCFR site,
version 2026-12-10. Regulation B implements the Equal Credit Opportunity
Act. It is in the public domain.

| File | Words | Chunks |
|---|---|---|
| The rule | 12,258 | 81 |
| Official interpretations | 17,833 | 118 |
| Sample notices | 3,783 | 23 |
| Total | 33,874 | 222 |

Left out on purpose:

- Subpart B, which is about collecting data on small business loans.
- CFPB circulars 2022-03 and 2023-03 on adverse action notices. The CFPB
  withdrew both in May 2025.

## Chunks

- A file is first split at its section headings.
- A section is then cut into chunks of at most about 1,500 characters, on
  paragraph borders. One paragraph is repeated between neighbouring chunks.
- Each chunk starts with its section heading and stores its document,
  section and file name, so an answer can cite where it came from.
- Sizes: shortest 378 characters, median 1,363, longest 2,323. A single long
  paragraph is never cut, which is why some chunks are above 1,500.

## Embeddings and storage

- Embedding model: `llama-text-embed-v2`, run by Pinecone, 1,024 numbers per
  chunk.
- Pinecone index `second-opinion`, cosine similarity, namespace `lending`.
  Another domain gets its own namespace in the same index.
- Chunk ids are stable, so loading the documents again overwrites the old
  chunks and makes no duplicates.

## Search check

`retrieval_check.py` asks 12 questions. Each has the section where a person
would expect the answer.

| | Result |
|---|---|
| Expected section in the top 5 results | 12 of 12 |
| Expected section is the first result | 9 of 12 |

Limits of this check: it is only 12 questions, and the same person wrote
the questions and built the search. It shows the search works. It is not a
full evaluation. The details are in `reports/lending_retrieval_check.json`.

## Not done yet

- No language model writes an answer yet. That is the next step.
- No reranking and no keyword search.
- Chunk size and overlap were not tuned.
