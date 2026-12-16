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

## Answers with citations (2026-12-16)

`ask_policy.py` finds the 8 closest chunks, numbers them, and asks Claude
Haiku 5.5 to answer only from them and cite each statement like [1]. Code
then checks the citations and gives every answer a status:

| Status | Meaning |
|---|---|
| answered | Every citation points to a passage the model was given |
| no_answer | The model said the passages do not cover the question |
| bad_citations | A citation is missing or points to nothing |

The model is one setting (`LLM_MODEL` in `.env`). AWS Bedrock was the first
choice, but this AWS account has no usable model limits there yet.

### Answer check

`answer_check.py` asks the 12 questions from the search check, plus 3 that
Regulation B does not answer.

| | Result |
|---|---|
| Answered and cited the expected section | 12 of 12 |
| Said it does not know, when it should | 3 of 3 |
| Answers with bad citations | 0 of 15 |
| Tokens for all 15 questions | 54,099 in, 7,405 out |

At $0.10 per million tokens in and $0.50 out, that run cost about $0.009.

### What the automatic check missed

With 5 passages per question, the check also gave 12 of 12. Reading the
answers showed a real mistake. Asked which characteristics may never be used,
the model left out public assistance income. The passage that defines
"prohibited basis" ranked 7th, so the model never saw it. The citations were
valid and the section was right, but the answer was incomplete.

Giving the model 8 passages fixed that answer. This was tuned on the same
questions it was checked with, so it is not proof that 8 is best.

Limits: 15 questions, one run each, written by the same person who built the
search. Answers vary between runs. Code checks that a citation exists, not
that the passage supports the claim.

## Not done yet

- No automatic check that a passage supports the claim. Planned for the
  week 3 evaluation.
- No reranking and no keyword search.
- Chunk size and overlap were not tuned.
