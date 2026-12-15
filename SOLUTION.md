# Searching an advisor's client book

**Result:** local search finds a wanted record in the first three hits for 96 of 108 held-out queries
(nDCG@10 .803, up from .670), in about 1.3 s, with no LLM call at search time.

**Next:** To try it, follow the [README quick start](README.md#quick-start). For how it was built
and measured, read [the research story](docs/research/index.md).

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

1. **Index once.** Claude Haiku summarises each document at upload. Search makes no LLM call.
2. **Clean the query.** NFKC; emoji, exclamation marks and double quotes removed.
3. **Clients.** Postgres `pg_trgm` matches name, email and description.
4. **Documents.** BM25 over title, summary, chunk text and owner profile, plus `multilingual-e5-small` vectors.
5. **Rank fusion.** Reciprocal rank fusion (RRF) merges the two lists; up to 15 documents go on.
6. **Rerank and filter.** A local INT8 `bge-reranker-v2-m3` scores them and drops weak hits.
7. **Merge.** One ranked list. For a name or email lookup, the client comes before their own documents.

<details>
<summary>Each step in detail</summary>

**Index once.** Claude Haiku summarises each document at ingest, including what an advisor
could use it for. Full meaning-based search requires an Anthropic API key for these summaries.
The API still runs without one, but can then miss the utility bill for `address proof`. The API
stores the document, overlapping text chunks and their embeddings in Postgres.

**Clean the query.** Unicode NFKC, then emoji, exclamation marks and double quotes are
removed. They lowered the reranker score of the right document, and one emoji was enough
to lose the utility bill. None of the 525 benchmark queries change.

**Clients.** Matching short character sequences handles typos and parts of an email address.

**Documents.** BM25 gives rare words more weight. A title match counts more than a mention in
the owner's notes. The vector search finds the same idea in different words or languages.

**Rank fusion.** RRF combines the two document lists by position. Agreement helps a document
rise even though the scores use different scales. Only the best chunk per document goes on.

**Rerank and filter.** The cross-encoder reads the query alongside each title, summary and
best chunk. It can stop after a confident match and a run of misses. A vector-only match needs
a higher score to survive the cut, because a related document can still be the wrong type.

**Merge.** The [search use case](src/search_api/core/search/use_cases/search.py) returns one
ranked list.

</details>

## The summary prompt is tuned to the domain, on purpose

The users are wealth advisors. So the [prompt](src/search_api/core/clients/infrastructure/anthropic/summary_gateway.py)
asks what an advisor can use the document for, and lists typical uses: proof of address, proof
of identity, income, source of wealth, risk profile. One of them matches the task's
`address proof` example, so I checked that it matters.

| Prompt | Haiku calls the October Iberdrola bill proof of address | Reranker score for `address proof` |
|---|---:|---:|
| With the list of uses | 3 of 3 runs | 0.21 to 0.54 |
| Without the list | 0 of 3 runs (it says household running costs for budgeting) | below 0.001: search missed the bill |
| Bare bill text, no summary | n/a | about 0.00003 |

Local models do not make this inference on their own.

## How I measured

- [advisor_book](tests/evals/datasets/advisor_book/README.md): 45 fictional clients, 230 documents,
  120 dev and 115 test queries, on clean and OCR-damaged text.
- Also five synthetic books and 15 smoke cases.
- I tuned on dev. One independent validator per change checked the test results.

**Note:** LLMs graded relevance, so the results still need validation with advisors. I reused the
test set across rounds. In R2, feedback revealed the approximate scores of two false hits,
and two calibration probes repeated test wording. Treat the negative results as
[retests](EVALS.md#r2-threshold-analysis).

<details>
<summary>Benchmark setup</summary>

Paraphrases and queries about a single household stayed in the same split. The
[API benchmark](tests/evals/README.md) used warm models and recorded summaries.

</details>

## Results on the advisor book

Each pair shows **clean / bad OCR** on test.

| Change | nDCG@10 | Top-three failures | Precision | Correct empties | p50 ms |
|---|---:|---:|---:|---:|---:|
| Original · Body text and English BGE (`e57a2f7`) | .6701 / .6814 | 27 / 26 | .7398 / .7439 | 7 / 7 | 1520 / 1543 |
| R1 · Field-weighted BM25, top 15, revised cut | .7495 / .7285 | 18 / 21 | .7668 / .7434 | 7 / 7 | 1242 / 1251 |
| R2 · Multilingual models, cut by retriever | .7947 / .7759 | 12 / 14 | .7823 / .7689 | 7 / 7 | 1747 / 1699 |
| **R4 · Stored chunk lengths, early stopping** | **.8027 / .7801** | **12 / 14** | .7698 / .7494 | 7 / 7 | **1300 / 1315** |

**Note:** R4 kept more supporting hits at a small cost in precision. Early stopping skipped five
wanted documents on one bad OCR table lookup, though one answer still made the top three.

<details>
<summary>What the columns mean and where the runs are</summary>

- nDCG@10 rewards useful hits near the top.
- A failure means none of the first three hits answered the query.
- Precision averages the useful fraction over nonempty positive results.
- Median latency covers the 108 positive queries on an M3 Pro. The other seven queries should
  return nothing.
- These runs use the original judgments in [EVALS.md for R1](EVALS.md#r1-validation),
  [R2](EVALS.md#r2-validation) and [R4](EVALS.md#r4-validation).

</details>

## What a query-time LLM buys

Asking a model to grade each candidate beats local search, but adds a per-search fee and sends
client data to a provider. This clean test comparison uses **extended judgments** that credit
more related records, so the local score changes.

| Records graded | nDCG@10 | Failures / 108 | Correct empty / 7 | p50 ms | API cost / 1,000 |
|---|---:|---:|---:|---:|---:|
| Main · local R4 | .798 | 12 | 7 | 1300 | $0 |
| Up to 30 hybrid candidates → Haiku B | .839 | 11 | 6 | 3730 | $2.38 |
| 100 hybrid candidates → Perplexity Decider v1.2 (cut .20) | .895 | 7 | 7 | 771 | $1.02 |
| Whole book → Perplexity Decider v1.2 (cut .375) | .967 | 0 | 7 | 1035 | $4.48 |

- Perplexity graded the hybrid shortlist faster than local search and missed fewer answers in this run.
- Grading the whole book took 53 requests per search, and the cost grows with book size.
- The local default keeps queries and candidates on the server and avoids per-search fees and rate limits.
- An opt-in setting could enable hybrid grading where sending client data to a provider is acceptable.

<details>
<summary>Where these numbers come from</summary>

The local row comes from [EVALS.md, R4](EVALS.md#r4-validation). The other three rows come from
a separate offline experiment. It used earlier candidate lists and concurrent API calls. Costs
cover query-time model calls only, excluding ingest and hosting.

</details>

## What I left out

- **LLM index cards at ingest.** Neither version's dev gains held up on test.
- **Lexical retrieval alone before Perplexity.** It missed candidates the grader needed and scored .770 on clean test.
- **A wider local shortlist.** Clean dev nDCG@10 fell from .857 to .803 after filtering, near main's .805 on extended judgments.
- **Qwen3-Reranker-4B.** A small M3 Pro trial took 5.75 seconds at the median.

## Next steps

1. Distil LLM grades into the local reranker by fine-tuning it offline on labelled query and passage pairs.
2. Or train a separate "show or hide" classifier.
3. Test filtering on more requests for a specific form when the book contains a similar one:
   only 38 of 40 [additional no-answer probes](EVALS.md#synthetic-v1-and-smoke) returned nothing.
