# Search quality

Search quality is measured in two ways:

- **The benchmark** (below): 167 labelled queries on 92 documents of 32 clients. Three
  different models wrote the data without reading the code. This is the honest picture.
- **The smoke eval** (at the end): 15 cases on the README examples. It shows that the pipeline
  works end to end.

## Benchmark verdict, 11 December 2026

The system finds people well and documents by meaning badly.

| | Result |
| --- | --- |
| Queries for a client by name, part of a name, or email (33) | The client is in the top 3 for all 33 |
| Queries that name a client and a kind of document (16) | The document is in the top 3 for all 16 |
| Queries for a kind of document, such as `passport` (19) | 17 of 19 answered |
| Queries by meaning, such as `early exit penalty on the house loan` (32) | **14 of 32 answered** |
| Queries in another language than the document (19) | **10 of 19 answered** |
| Queries with a typo (18) | 13 of 18 answered |
| One-word and ambiguous queries, such as `statements` (12) | **7 of 12 answered** |
| Queries that nothing answers (18) | All 18 return nothing |
| All queries with an answer (149) | Recall@10 0.73, MRR 0.69, nDCG 0.67, 39 failed |
| Latency per query (Apple M1 Pro, CPU) | 2.4 s p50, 3.4 s p95 |

"Answered" means: a record that the advisor wants is in the top 3. The main cause of the
failures is one setting. The reranker drops every document that it scores under 0.1, and it
scores 38% of the wanted documents that reach it under 0.1. Of the 39 failed queries, 25 found
the wanted document and then dropped it. The system then returns an empty list, not a weak
list.

No code in `src/` changed for this benchmark. The numbers are a measurement, not a target that
the code was tuned to.

## How the benchmark was made

1. **One spec.** [SPEC.md](tests/integration/delivery/evals/benchmark/SPEC.md) describes the
   product, the data format, and the label rules. It comes from TASK.md, the README, and public
   checklists of what a wealth advisor keeps on file (identity and address documents for KYC,
   source-of-wealth evidence, tax returns, statements, trust deeds, wills, powers of attorney,
   insurance). It says nothing about how the search works.
2. **Three writers.** Claude Fable 5.2, GPT-6.2 Astra, and Gemini 4 Neon each wrote one slice
   from the spec only: 10 or 11 clients, 30 to 32 documents, 55 or 56 queries with labels.
   Astra and Neon worked in their own checkouts and had the instruction not to open `src/`,
   `tests/`, or the docs. About one third of the documents are not in English (German, French,
   Portuguese, Spanish, Italian, Polish, Czech, Hungarian, Danish). Titles are often useless
   on purpose (`IMG_7403.pdf`, `Scan 2026-10-28.pdf`).
3. **Labels with grades.** Grade 2: the advisor wants this record. Grade 1: related and
   acceptable to show. Not listed: noise.
4. **Blind check by a second model.** Astra labelled the Fable slice, Neon the Astra slice,
   Fable the Neon slice. The checker saw the records and the shuffled query texts, not the
   labels and not the query types.
5. **A third model decided every disagreement**, also blind. The final grade of a contested
   pair is the median of the three grades.
   [labels/](tests/integration/delivery/evals/benchmark/labels) has the checker's labels, the
   third model's grades with a reason for each, and the log of every disagreement.

| Slice | Pairs compared | Agreed | Same set of wanted records | Changed after the check |
| --- | ---: | ---: | ---: | ---: |
| fable | 120 | 84 | 48 of 56 queries | 18 pairs (16 only add or remove a grade 1) |
| astra | 71 | 71 | 56 of 56 queries | 0 |
| neon | 94 | 78 | 52 of 55 queries | 8 pairs (7 only add or remove a grade 1) |

A pair is one query and one record that the writer or the checker listed. The Astra slice has
full agreement. Its queries have one clear target each, and the log of the checker's session
shows that it read only the blind input. Fable then read all 56 label sets of that slice and
found none to change.

6. **The real pipeline.** Each slice goes into its own empty Postgres through `POST /clients`
   and `POST /clients/{id}/documents`. Claude (`claude-haiku-5-5`) wrote all 92 summaries
   through the app's own gateway on 11 December 2026; none failed. Each query calls
   `GET /search?q=...&limit=10` with the real embedding model, full-text search, trigram
   search, fusion, and the real reranker. No reranker call timed out.

The summaries are saved in
[summaries.json](tests/integration/delivery/evals/benchmark/summaries.json). A normal run
replays them, so it needs no Anthropic key and scores the same texts again.

## Run it

Docker must run. The first run downloads about 1.2 GB of model weights.

```sh
uv run pytest -m benchmark -s -q        # about 8 minutes: three slices, then the report
```

The run writes the raw hits to `benchmark/results/<slice>.json` and the report to
[REPORT.md](tests/integration/delivery/evals/benchmark/REPORT.md). The report lists every
failed query with what it wanted and what it got. The run asserts no quality level: a bad
result is a result.

```sh
# Ask Claude for new summaries (needs ANTHROPIC_API_KEY, 92 short calls) and save them:
SEARCH_API_BENCHMARK_RECORD_SUMMARIES=1 uv run pytest -m benchmark -s -q

# Diagnostic runs with one part switched off. Results go to benchmark/results/<variant>/:
SEARCH_API_BENCHMARK_VARIANT=no_threshold uv run pytest -m benchmark -s -q
SEARCH_API_BENCHMARK_VARIANT=no_reranker uv run pytest -m benchmark -s -q
SEARCH_API_BENCHMARK_VARIANT=no_summaries uv run pytest -m benchmark -s -q
```

## Measures

All measures use the 10 hits of each query.

- **Recall@k**: the share of the wanted records (grade 2) in the first k hits.
- **MRR@10**: 1 / rank of the first wanted record, 0 if none.
- **nDCG@10**: rank quality with both grades (gain 3 for grade 2, 1 for grade 1).
- **Precision**: the share of the returned hits with grade 1 or 2, for queries that returned
  something.
- **Failed**: no wanted record in the 10 hits (`miss`), or the first one is below rank 3
  (`low`), or a query without an answer returned something (`false_hits`).

## Results

Per slice, queries with an answer:

| Slice | Queries | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fable | 50 | 0.57 | 0.75 | 0.76 | 0.69 | 0.68 | 0.62 | 11 | 2502 | 3732 |
| astra | 50 | 0.56 | 0.61 | 0.65 | 0.62 | 0.60 | 0.74 | 19 | 1806 | 2811 |
| neon | 49 | 0.66 | 0.79 | 0.79 | 0.77 | 0.74 | 0.76 | 9 | 2529 | 3442 |
| **all** | 149 | 0.60 | 0.71 | 0.73 | 0.69 | 0.67 | 0.70 | 39 | 2368 | 3356 |

Per query type, all slices:

| Type | Example | Queries | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| exact_name | `carmen martínez-soler`, `weftrelay.cz` | 18 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.41 | 0 |
| partial | `brzez`, `sabine b` | 15 | 0.90 | 1.00 | 1.00 | 0.97 | 0.96 | 0.64 | 0 |
| typo | `lukasz zielinsky`, `pensoin statement` | 18 | 0.31 | 0.72 | 0.83 | 0.50 | 0.58 | 0.38 | 5 |
| semantic | `who gets the london flat after death` | 32 | 0.37 | 0.39 | 0.39 | 0.44 | 0.40 | 0.94 | 18 |
| multilingual | `seguro de vida` for an English policy | 19 | 0.53 | 0.53 | 0.53 | 0.53 | 0.52 | 0.95 | 9 |
| document_type | `passport`, `risk questionnaire` | 19 | 0.68 | 0.89 | 0.89 | 0.84 | 0.83 | 0.94 | 2 |
| scoped | `gallagher passport` | 16 | 0.94 | 1.00 | 1.00 | 0.97 | 0.88 | 0.72 | 0 |
| ambiguous | `statements`, `tax`, `garcia` | 12 | 0.18 | 0.43 | 0.46 | 0.50 | 0.45 | 0.81 | 5 |

Queries that nothing answers (`divorce decree`, `zqxj florb`): 18 of 18 returned nothing.
Each still took 2.4 s, because the reranker reads 10 candidates before it drops them all.

Notes on these tables:

- The low precision of the name queries comes from a label rule. A query for a person wants
  the client record, and the spec calls the other documents of that client noise. The system
  returns the client and then the client's documents. If those documents count as acceptable,
  precision is 0.97 for exact names, 0.89 for parts of names, and 0.90 for typos.
- Recall@1 of the typo queries is low because the client often comes after the client's own
  documents (see cause B below).
- The Astra slice is the hardest. Its documents are short and its queries avoid the words of
  the document (`replace a cracked soundboard` for a piano insurance schedule).

## Why queries fail

Three diagnostic runs on the same data show what each part of the pipeline does:

| Run | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed of 149 | Empty for the 18 without answer | p50 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| As shipped | 0.60 | 0.71 | 0.73 | 0.69 | 0.67 | 0.70 | 39 | 18 | 2368 |
| Reranker orders, drops nothing | 0.70 | 0.88 | 0.93 | 0.84 | 0.83 | 0.15 | 14 | 0 | * |
| No reranker (fusion order) | 0.54 | 0.73 | 0.91 | 0.70 | 0.74 | 0.15 | 36 | 0 | 47 * |
| No summaries (as without a key) | 0.43 | 0.52 | 0.54 | 0.49 | 0.50 | 0.63 | 69 | 18 | * |

\* The three diagnostic runs shared the CPU with each other. Their latency is too high: the
47 ms is an upper limit, and the other two are not shown.

What the runs say:

- **Retrieval is good.** With full-text and vector search alone, Recall@10 is 0.91.
- **The reranker orders well.** It lifts Recall@3 from 0.73 to 0.88 and MRR from 0.70 to 0.84.
- **The fixed cut at 0.1 throws most of that away.** With the cut, Recall@3 is 0.71: lower
  than with no reranker at all. For queries by meaning it is 0.39 with the cut and 0.81
  without.
- **The cut is also what keeps noise out.** Without it every query returns 10 hits, also the
  18 queries that nothing answers, and precision falls from 0.70 to 0.15.
- **The Claude summaries carry the search by meaning.** Without them Recall@10 falls from 0.73
  to 0.54, and for queries in another language from 0.53 to 0.08.
- **The reranker is 98% of the latency**: 2.4 s p50 with it, 47 ms without.

The cause of each of the 39 failures:

| Cause | Failed queries | Examples |
| --- | ---: | --- |
| A. The wanted document was a candidate, and the reranker scored it under 0.1 | 25 | `statements`, `tax bills`, `life policy`, `anti money laundering check`, `seguro de vida` |
| B. The client was found but ranked under the client's own documents | 2 | `holzel`, `aya ben saleem` |
| C. The client was not matched because the query has no accents | 1 | `jurgen bottcher` for Jürgen Böttcher |
| D. The reranker put noise above the wanted document | 4 | `borrowing against the portfolio`, `contrat de location du logement` |
| E. The wanted document was not among the 10 candidates | 7 | `Stromrechnung`, `hypothekenangebot`, `passprot`, `money due from investors` |

Causes B and C in detail. Client scores are trigram similarities (0.5 to 1.0) and document
scores are reranker probabilities, and one sorted list mixes them. A name with a typo scores
the client 0.5 to 0.8, and the documents that contain the correct name score 0.67 to 0.98.
`word_similarity` does not fold accents: `holzel` scores Hölzel exactly 0.50, and
`jurgen bottcher` scores Jürgen Böttcher under 0.5.

Cause E in detail. The embedding model (`bge-small-en-v1.5`) and the full-text configuration
(`english`) are English only. A German or French query finds a document only through English
words in its summary. A typo in a document word (`passprot`) finds nothing: only client search
has typo tolerance.

There is no fixed cut that works. From the scores of the run that drops nothing:

| Cut | Recall@3 | Recall@10 | MRR@10 | Precision | Failed of 149 | Empty for the 18 without answer |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.1 (shipped) | 0.71 | 0.73 | 0.69 | 0.70 | 39 | 18 |
| 0.05 | 0.74 | 0.75 | 0.72 | 0.64 | 35 | 18 |
| 0.02 | 0.76 | 0.78 | 0.74 | 0.60 | 31 | 17 |
| 0.01 | 0.79 | 0.81 | 0.77 | 0.56 | 26 | 16 |
| 0.005 | 0.82 | 0.85 | 0.79 | 0.53 | 22 | 15 |
| 0.001 | 0.86 | 0.90 | 0.82 | 0.40 | 16 | 10 |
| 0 | 0.88 | 0.93 | 0.84 | 0.15 | 14 | 0 |

Of the wanted documents, 38% score under 0.1 and 18% under 0.01. Of the noise documents, 10%
score 0.1 or more. The best document for `carbon credit registry extract`, which nothing
answers, scores 0.02.

## Other findings

- **Equal scores come back in any order.** A client whose description names another client
  ties with that client: `henrik lindqvist` scores Henrik Lindqvist 1.0 and also Inês Carvalho
  1.0, because her description says "Married to Henrik Lindqvist". `sabine b` scores Sabine
  Böttcher and her husband the same 0.89. Nine queries have two or more clients with the same
  score. In four of them (`henrik lindqvist`, `lindq`, `lindquist`, `sabine b`) one of these
  clients is not wanted, and in some runs it comes first.
- **Two runs on the same data are not identical.** The run with live summaries and the replay
  of the same summaries returned 9 of 167 queries in a different order, and 4 more with a
  different document score. The causes are the tie order above and a different best chunk
  for the same document: `custody statement` scored the same document 0.52 in two runs and
  0.91 in a third. Pooled Recall@1 was 0.59 and 0.60, and 40 and 39 queries failed.
- **Claude does not keep to the summary prompt.** The prompt asks for at most 60 words: 68 of
  92 summaries are longer (median 66, longest 98). The prompt forbids "he", "she", "his",
  "her": 20 of 92 summaries use one.
- **A summary can get the client's role wrong.** The lease `d-carvalho-porto-lease` says that
  the client lets a flat. The summary says "The client is the tenant, and the document can
  serve as proof of residential address". The prompt does not tell Claude which party the
  client is. Only the Fable slice summaries were read for such errors; this is the one found.
- **Indexing** took 1.2 to 1.3 s p50 per slice and 2.4 s at most per document with the live
  Claude call, and about 0.1 s without it.
- **Latency** is 1.8 to 2.5 s p50 per slice and up to 5.2 s p95 for one query type, on a
  laptop CPU with at most 32 documents in the database. This agrees with the 2-6 seconds
  in the README.

## Top fixes, with the expected effect

Nothing here is done. The effects are measured on this benchmark where a run exists, and
marked as estimates where not.

1. **Replace the fixed reranker cut.** Measured ceiling: Recall@10 0.73 to 0.93, MRR 0.69 to
   0.84, 25 of 39 failures gone, and 27 of the 32 queries by meaning answered, not 14. A lower
   fixed cut buys part of it (0.005: Recall@10 0.85, 3 of 18 no-answer queries return
   something). A better rule keeps a document relative to the best one, or keeps the top
   candidates and marks them as weak matches, and returns nothing only when all scores are
   near zero. Choose the rule on new data, not on these 167 queries.
2. **Make client search accent-blind and its order stable.** Compare unaccented text
   (`unaccent`), prefer a name match to a description match on equal scores, and add the ID as
   the last sort key. Fixes cause C (1 miss), the 4 name queries where a client who is only
   mentioned can come first, and the run-to-run differences. Estimate: Recall@1 for parts of
   names 0.90 to 1.00.
3. **Do not let a client's documents outrank the client on a name query.** Put a client that
   matches by name first, or score the two kinds on one scale. Fixes cause B (2 failures).
   14 of the 18 typo queries are names: if a matched client always came first, typo Recall@1
   would be 0.75, not 0.31 (computed from the hits of this run).
4. **Use multilingual models.** A multilingual embedding model and a multilingual reranker
   (for example `bge-m3` and `bge-reranker-v2-m3`) and a `simple` or per-language full-text
   configuration. This is the fix for cause E and part of D: 5 of the 19 queries in another
   language fail even with no cut. Not measured here.
5. **Cut the latency.** 98% is the reranker on 10 candidates. Skip it when the query is a
   clear client match (33 of 167 queries here are a name, a part of a name, or an email),
   rerank fewer candidates, or use a smaller or quantized model. Estimate: name queries in
   under 100 ms.
6. **Give the summary prompt the client's name and check its output.** Tell Claude who the
   client is, so the role is right, and reject or retry a summary that is too long. The
   summaries are worth it: they add 0.19 Recall@10.
7. **Add typo tolerance for document words.** Trigram match on titles and summaries, or spell
   correction against the words of the corpus. 2 of 18 typo queries here.

## Limits of this benchmark

- The data is synthetic and the labels come from models, not from advisors. Three models
  judged every contested label, and people judged none.
- Each slice has about 30 documents in its own database. A real book of clients has thousands,
  and more near-duplicates. Recall and precision will be lower there, and the database part of
  the latency higher.
- Each query ran once. Latency comes from one laptop.
- The label rule for name queries is strict (see the precision note above).
- The sweep of the cut and the fix estimates use these same 167 queries. After a fix, measure
  on new slices: the spec and the runner make a new slice cheap.

## Smoke eval

Run from the checkout with Docker running. The first run downloads about 1.2 GB of model weights.

```sh
uv run pytest -m slow -s -q tests/integration/delivery/evals
```

If Docker Desktop uses a per-user socket, set `DOCKER_HOST` to the active Docker endpoint first.

```sh
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
```

The smoke eval indexes three clients and seven documents through the public POST endpoints in a fresh
Postgres database. The records come from the project examples in the [README](README.md) and
the controller and real-model tests. Each query calls `GET /search?q=...&limit=3`
with the real embedding model, full-text and trigram search, vector search, fusion, and reranker.

Only the summaries are not live. They are hand-written in the style of the summary prompt and
replayed from [corpus.json](tests/integration/delivery/evals/corpus.json), so the run is
repeatable and needs no Anthropic key. Two payment documents have no summary, like documents
stored without a key. The corpus is small: the numbers show that the pipeline works end to end
and where it fails, not how it behaves on a large book of clients.

### Measured on 11 December 2026

| Measure | Result | Cases |
| --- | ---: | --- |
| Recall@3 | 0.8750 | 12 queries with relevant records |
| MRR@3 | 0.9167 | Same 12 queries |
| Precision@3 | 1.0000 | 11 returned hits, all relevant |
| Correct empty result | 1/1 | Unrelated query |
| HTTP 422 | 2/2 | Empty and whitespace-only input |

Recall averages the fraction of labelled records returned for each positive query. MRR averages
the reciprocal rank of its first relevant hit. A miss scores zero. Precision is the share of
all returned hits that are labelled relevant for their query.

The two misses, and why:

- `address proof` returned the London bill first, but not the Madrid bill. The reranker drops
  documents under 0.1. The Madrid summary in the corpus says "evidence of residential address",
  and the reranker scores that passage 0.004. With the summary worded "proof of the client's
  residential address", the same passage scores 0.18 and is returned. Search quality depends on
  how the summary is worded.
- `investment income payments` returned neither the dividend statement nor the payout notice.
  Both have no summary, and their short texts share no word with the query: the reranker
  scores both under 0.01.

The Spanish query naming Iberdrola found the Madrid bill.

Warm request latency on an Apple M1 Pro was **329.4 ms p50** and **457.2 ms p95**. The timer
covers each in-process HTTP request after model warmup and ingestion. It excludes the two HTTP
422 responses. Each of the 13 valid queries ran once. With this sample size, the nearest-rank
p95 is the slowest request. Two more runs produced the same ranking metrics, a p50 of 342 and
344 ms, and a p95 of 416 and 355 ms.

Every document here is one short chunk, so the reranker reads at most seven short passages.
The 2-6 seconds in the [README](README.md) are for 10 full-size candidates.

### Add a case

Add a row to [queries.json](tests/integration/delivery/evals/queries.json). Give it a case name,
the exact query, all relevant record labels, and the expected HTTP status. Labels come from
[corpus.json](tests/integration/delivery/evals/corpus.json). Use an empty label list for a
no-match or invalid query. For a required product example, set `require_hit` to `true` so
the command fails if all relevant records disappear. Each run prints the ranked labels,
status, and latency for every query.
