# The problem, version 1 and the benchmarks

[← Back to the overview](index.md) · Part 1 of 5

<a id="problem"></a>

## The task: find the right client or document from a few typed words

An advisor types part of an email (`NevisWealth`) or what a document proves (`address proof`).
Good search puts the right person or document in the top three. It returns nothing when
nothing fits.

```mermaid
flowchart LR
    A[Advisor types a query] --> S[GET /search]
    S --> C[Clients: name, email, notes]
    S --> D[Documents: title, text, meaning]
    C --> R[One ranked list, or empty]
    D --> R
```

<details>
<summary>The two examples from the task</summary>

- `NevisWealth` must find John Doe through the email `john.doe@neviswealth.com`.
- `address proof` must find a utility bill. The bill itself never says "proof of address".
- The API is plain REST: create clients, add documents, search. No new endpoints were added.

</details>

<a id="first-version"></a>

## Version 1 (9 Dec): hybrid search plus an LLM summary written once at upload

I had the first pipeline running on 9 December. Claude Haiku writes a short summary of each
document at upload. Search combines keyword search, vector search and a local reranker.

```mermaid
flowchart LR
    U[Upload] --> H[Claude Haiku summary]
    H --> I[Chunks + embeddings in Postgres]
    Q[Query] --> T[Client trigrams]
    Q --> F[Postgres full text]
    Q --> V[pgvector similarity]
    F --> RRF[Rank fusion]
    V --> RRF
    RRF --> RR[Local reranker, top 10, score cut]
    T --> M[Merge]
    RR --> M
```

<sub>Source: git history, commit `632f38d`.</sub>

<details>
<summary>What version 1 used</summary>

- Embeddings: `bge-small-en-v1.5` (English only), local, through fastembed.
- Reranker: `bge-reranker-base`, local, on the top 10 documents.
- Full text: Postgres `ts_rank_cd` over chunk text only.
- Clients: `pg_trgm` word similarity over name, email and notes.
- I set strict architecture rules from day one: one role per class, explicit dependency injection,
  keyword-only parameters, tests on a real Postgres, no mocks. Architecture tests enforce them.

</details>

<a id="benchmarks"></a>

## I built my own benchmarks, because no public dataset fits

Fable and Astra searched for public datasets; one report listed 35 candidates. None is an
advisor's client file with search queries. So I built three benchmarks of growing realism,
with agents writing and grading the data.

| Benchmark | Clients | Documents | Queries | What it tests |
|---|---:|---:|---:|---|
| Smoke | 3 | 7 | 15 | The task examples, an empty result, bad requests |
| Synthetic v1 (5 books) | 53 | 155 | 276 | Short records written by three different models |
| Advisor book | 45 | 230 | 235 | Long PDFs, Word and Excel files, clean and scanned |

<sub>Source: [dataset READMEs](../../tests/evals/datasets/).</sub>

<details>
<summary>How the advisor book was made</summary>

- 30 invented European clients plus 15 identities adapted from Elasticsearch sample data.
- 230 documents: notes, emails, bills, 42 bank statements, loan tables, contracts, portfolio exports.
  Some statements come from the Sinabis synthetic PDF and DOCX sets (CC BY 4.0).
- Three versions of the same book: clean text, mild OCR and bad OCR (100 dpi, JPEG quality 35,
  2° rotation, blur, read by macOS Vision).
- 235 queries written like a busy advisor types: typos, missing accents, other languages.
- Split by household: 120 dev queries for tuning, 115 test queries held out.

</details>

<details>
<summary>How relevance was judged</summary>

- Fable wrote the queries and graded the clean records. Astra graded a pooled candidate set
  blind. They agreed on 3,805 of 4,102 pairs (92.8%, Cohen's κ = 0.83).
- Neon settled the 297 disputes. Grades were frozen at `17c8bbb` before any tuning.
- Grade 2 = what the advisor wants, grade 1 = related, unlisted = noise.
- Caveat: LLMs made every judgment. No advisor has reviewed them.

</details>

<a id="baseline"></a>

## The first honest measurement: .671, with 26 of 108 test queries missing the top three

The weak spots were other languages and paraphrased needs. The reranker's score cut also
threw away right answers to keep noise out.

| Query type (clean test) | Queries | Failed |
|---|---:|---:|
| multilingual | 15 | 11 |
| semantic | 16 | 6 |
| identifier | 9 | 3 |
| exact name + partial name | 11 | 0 |

<sub>Source: [EVALS.md, before R1](../../EVALS.md#historical-test-results-before-r1).</sub>

<details>
<summary>More findings from the baseline</summary>

- With the reranker and cut, precision rose from .205 to .741 and all 7 negatives came back empty.
  Recall@10 fell from .805 to .683, and median latency rose from 14 ms to 1.6 s.
- OCR damage did not hurt overall: bad OCR scored .685, clean .671.
- Summaries helped both: +.051 nDCG on clean (p = .027) and +.061 on bad OCR (p = .013).
- A later fresh re-run of the same code (`e57a2f7`) measured .670 and 27 failures. Re-indexing
  changes how ties break.

</details>

---

**Next:** [What an LLM at search time buys, and why local search lost](2-llm-at-search-time.md)
