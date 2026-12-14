# Searching an advisor’s client book

An advisor may remember part of an email (`NevisWealth`) or what a document proves
(`address proof` for a utility bill). Good search puts the right person or document
in the first three hits, keeps unrelated records out and returns `[]` when nothing fits.

## How search works

```mermaid
flowchart LR
    Q[Query] --> C[Client trigrams]
    Q --> B[Field-weighted BM25]
    Q --> V[Vector similarity]
    B --> F[Rank fusion]
    V --> F
    F --> R[Local reranker and score cut]
    C --> M[Merge hits]
    R --> M
```

**Index once.** Claude Haiku summarises each document at ingest, including what an
advisor could use it for. Full meaning-based search requires an Anthropic API key
for these summaries, though the API still runs without one and can then miss the
utility bill for `address proof`. We store the document, overlapping text chunks and
their embeddings in Postgres. Search makes no LLM call.

**The summary prompt is tuned to the domain on purpose.** We know the users are wealth
advisors, so the [prompt](src/search_api/core/clients/infrastructure/anthropic/summary_gateway.py)
asks what an advisor can use the document for and lists typical uses: proof of address,
proof of identity, income, source of wealth, risk profile. One of them matches the
`address proof` example in the task, so we checked that it matters. With the list, Haiku
called the October Iberdrola bill proof of address in 3 of 3 runs, and the reranker scored
it 0.21 to 0.54 for `address proof`. Without the list, it described the bill as household
running costs for budgeting in 3 of 3 runs. The score then dropped below 0.001, and
search missed the bill. Local models do not make this inference on their own: the bare bill
text scores about 0.00003.

**Clean the query.** Unicode NFKC, then emoji, exclamation marks and double quotes are
removed. They lowered the reranker score of the right document, and one emoji was enough
to lose the utility bill. None of the 525 benchmark queries change.

**Clients.** Postgres `pg_trgm` compares the query with each name, email and description.
Matching short character sequences handles typos and parts of an email address.

**Documents.** BM25 gives rare words more weight and searches the title, summary,
chunk text and owner profile. A title match counts more than a mention in the owner’s
notes. A second search uses pgvector to compare `multilingual-e5-small`
embeddings to find the same idea in different words or languages.

**Rank fusion.** Reciprocal rank fusion (RRF) combines the two document lists by position.
Agreement helps a document rise even though the scores use different scales. We keep
the best chunk per document and send up to 15 documents to the reranker.

**Rerank and filter.** A local INT8 `bge-reranker-v2-m3` cross-encoder reads the query
alongside each title, summary and best chunk. It can stop after a confident match and
a run of misses. A vector-only match needs a higher score to survive the cut because
a related document can still be the wrong type.

**Merge.** The [search use case](src/search_api/core/search/use_cases/search.py)
returns one ranked list. For a name or email lookup, the client comes before their
own documents.

## How we measured

We built [advisor_book](tests/evals/datasets/advisor_book/README.md) with 45 fictional
clients and 230 documents. We ran the same 120 dev and 115 test queries on clean and
OCR-damaged text. Paraphrases and queries about a single household stayed in the same
split. We also checked five synthetic books and 15 smoke cases. The [API benchmark](tests/evals/README.md)
used warm models and recorded summaries. LLMs graded relevance, so the results still
need validation with advisors.

We tuned on dev. One independent validator per change checked the test results.
We reused the test set across rounds. In R2, feedback revealed the approximate scores
of two false hits, and two calibration probes repeated test wording. Treat the
negative results as [retests](EVALS.md#r2-threshold-analysis).

## Results on the advisor book

Each pair shows **clean / bad OCR** on test. nDCG@10 rewards useful hits near the top.
A failure means none of the first three hits answered the query. Precision averages
the useful fraction over nonempty positive results. Median latency covers the 108
positive queries on an M3 Pro. The other seven queries should return nothing.

| Change | nDCG@10 | Top-three failures | Precision | Correct empties | p50 ms |
|---|---:|---:|---:|---:|---:|
| Original · Body text and English BGE (`e57a2f7`) | .6701 / .6814 | 27 / 26 | .7398 / .7439 | 7 / 7 | 1520 / 1543 |
| R1 · Field-weighted BM25, top 15, revised cut | .7495 / .7285 | 18 / 21 | .7668 / .7434 | 7 / 7 | 1242 / 1251 |
| R2 · Multilingual models, cut by retriever | .7947 / .7759 | 12 / 14 | .7823 / .7689 | 7 / 7 | 1747 / 1699 |
| **R4 · Stored chunk lengths, early stopping** | **.8027 / .7801** | **12 / 14** | .7698 / .7494 | 7 / 7 | **1300 / 1315** |

These runs use the original judgments in [EVALS.md for R1](EVALS.md#r1-validation),
[R2](EVALS.md#r2-validation) and [R4](EVALS.md#r4-validation). R4 also kept more
supporting hits at a small cost in precision. Early stopping skipped five wanted
documents on one bad OCR table lookup, though one answer still made the top three.

## What a query-time LLM buys

We also tried asking a model to grade each candidate. This clean test comparison uses
**extended judgments** that credit more related records, so the local score changes.
The experiment used earlier candidate lists and concurrent API calls. Costs cover
query-time model calls only, excluding ingest and hosting.

| Records graded | nDCG@10 | Failures / 108 | Correct empty / 7 | p50 ms | API cost / 1,000 |
|---|---:|---:|---:|---:|---:|
| Main · local R4 | .798 | 12 | 7 | 1300 | $0 |
| Up to 30 hybrid candidates → Haiku B | .839 | 11 | 6 | 3730 | $2.38 |
| 100 hybrid candidates → Perplexity Decider v1.2 (cut .20) | .895 | 7 | 7 | 771 | $1.02 |
| Whole book → Perplexity Decider v1.2 (cut .375) | .967 | 0 | 7 | 1035 | $4.48 |

The local row comes from [EVALS.md, R4](EVALS.md#r4-validation). The other three rows
come from a separate offline experiment.

Perplexity graded the hybrid shortlist faster than local search and missed fewer
answers in this run. Grading the whole book took 53 requests per search, and the cost
grows with book size. The local default keeps queries and candidates on the server
and avoids per-search fees and rate limits. An opt-in setting could enable hybrid
grading where sending client data to a provider is acceptable.

## What we left out

- **LLM index cards at ingest.** Neither version’s dev gains held up on test.
- **Lexical retrieval alone before Perplexity.** It missed candidates the grader needed and scored .770 on clean test.
- **A wider local shortlist.** Clean dev nDCG@10 fell from .857 to .803 after filtering, near main’s .805 on extended judgments.
- **Qwen3-Reranker-4B.** A small M3 Pro trial took 5.75 seconds at the median.

## Next steps

Distil LLM grades into the local reranker by fine-tuning it offline on labelled
query and passage pairs, or train a separate “show or hide” classifier. Only 38 of
40 [additional no-answer probes](EVALS.md#synthetic-v1-and-smoke) returned nothing.
Test filtering on more requests for a specific form when the book contains a similar one.
