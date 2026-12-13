# Search quality

Search quality is measured in two ways:

- **The benchmark** (below): 276 labelled queries on 155 documents of 53 clients, in five
  slices. Three different models wrote the data from one spec, without reading the code.
  Three slices (167 queries) showed what to fix. Two more slices (109 queries) were written
  and frozen before the fixes existed. They are the held-out check: no rule was chosen on
  them.
- **The smoke eval** (at the end): 15 cases on the README examples. It shows that the pipeline
  works end to end.

## Benchmark verdict, 11 December 2026

The system finds people well. It answers about half of the queries by meaning. It is weak
on a query in another language than the document.

The first measurement (commit `99c29ec`) named the causes of the failures. Three fixes
followed: a new reranker cut, a client search that ignores accents and has a fixed order, and
a rule that puts a client found by name before the client's own documents. This table shows
the code before and after the three fixes:

| | Benchmark slices | Held-out slices |
| --- | ---: | ---: |
| Queries with an answer | 149 | 97 |
| Recall@1 | 0.60 → 0.69 | 0.49 → 0.66 |
| Recall@3 | 0.71 → 0.77 | 0.62 → 0.73 |
| Recall@10 | 0.73 → 0.78 | 0.64 → 0.75 |
| MRR@10 | 0.69 → 0.78 | 0.64 → 0.78 |
| nDCG@10 | 0.67 → 0.75 | 0.61 → 0.73 |
| Precision | 0.70 → 0.67 | 0.70 → 0.72 |
| Failed queries | 39 → 29 | 33 → 21 |
| Queries that worked before and fail now | 0 | 0 |
| Queries that nothing answers | 18 of 18 return nothing, before and after | 12 of 12 return nothing, before and after |

The fixes were chosen on the benchmark slices, so the held-out column is the honest one. The
held-out slices after the fixes, per kind of query:

| Queries in the held-out slices | Answered before | Answered after |
| --- | ---: | ---: |
| For a client by name, part of a name, or email (22) | 22 | 22 |
| With a typo, such as `lindquist` for Lindqvist (12) | 8 | 11 |
| By meaning, such as `leaving the rental early` (21) | 5 | **12** |
| In another language than the document (11) | 2 | **2** |
| For a kind of document, such as `power of attorney` (12) | 11 | 12 |
| That name a client and a kind of document (10) | 8 | 9 |
| One-word and ambiguous, such as `statement` (9) | 8 | 8 |
| That nothing answers (12) | 12 return nothing | 12 return nothing |

"Answered" means: a record that the advisor wants is in the top 3.

What is still wrong after the fixes:

- **Other languages.** 2 of 11 held-out queries and 10 of 19 benchmark queries in another
  language than the document are answered. The embedding model, the full-text configuration,
  and the reranker are English only. No fix here touched that.
- **Queries by meaning.** 12 of 21 held-out queries and 17 of 32 benchmark queries are
  answered. For 17 of the 24 that fail, the reranker ranks the wanted
  document in the top 3 but scores it 0.03 or less, as low as the documents of queries that
  nothing answers.
- **Latency.** A query takes 2 to 5 seconds on a laptop CPU, almost all of it in the
  reranker. The fixes did not change that.

## The three fixes

1. **A two-level reranker cut** (`RerankCutService`). Before, the search dropped every
   document that the reranker scored under 0.1. Now a document that scores 0.1 or more
   stays, as before. A weaker document also stays if it scores at least 0.03 and at least a
   quarter of the best document's score. `life policy` scores the life cover of a client
   0.074 and nothing else higher: before, the result was empty, and now it is that document.
   Next to a document at 0.9, a document at 0.05 is still dropped. Both numbers are settings
   (`min_weak_rerank_score`, `min_weak_rerank_ratio`).
2. **Client search ignores accents and has a fixed order.** Both the query and the client
   fields go through the Postgres `unaccent` function before the trigram comparison:
   `jurgen bottcher` now scores Jürgen Böttcher 1.0, not under 0.5. Clients with the same score
   come in a fixed order: the better match in the name first, then the better match in the
   email, then the lower ID. A client who is only named in the description of another client
   no longer comes before that client.
3. **A client found by name comes before the client's own documents.** A query is a name
   query for a client if every word of the query matches the client's name or email
   (`jon doe`, `neviswealth`, not `john doe passport`). Such a client moves up to its
   best own document and comes just before it. The scores in the response do not change. A
   document of another client with a higher score stays above.

How the fixes were kept honest:

- The rule and the numbers of fix 1 were chosen on the three benchmark slices only, from the
  reranker scores of a run that drops nothing. Fixes 2 and 3 have no tuned number.
- The two held-out slices were written, label-checked, and committed together with the runs
  of the old code on all five slices (commit `3f21308`). No file in `src/` differs from
  `99c29ec` at that commit, and its message states the rule of fix 1 with both numbers.
- The fixes came after that commit. The new code ran once on all five slices. Nothing in
  `src/` changed after that run.

The effect of each fix, counted in queries that failed before and are answered now:

| Fix | Benchmark slices | Held-out slices |
| --- | --- | --- |
| 1. Two-level cut | 7: `statements` (2 slices), `life policy`, `sold his company`, `retirement paperwork`, `avoid investing in tobacco`, `investment restrictions and banned sectors` | 9: `power of attorney`, `leaving the rental early`, `why are the shares frozen`, `cash set aside for twins`, `can the buyer collect alone`, `salomé dépôt vente`, `what did he sell the business for`, `savings for the kids university`, `client wants defence stocks out` |
| 2. Accents | 2: `jurgen bottcher`, `holzel` | 2: `korisvari`, `ruta svelme` |
| 3. Client before own documents | 1: `aya ben saleem` | 1: `lindquist` |
| All | 10 of 39 | 12 of 33 |

Fixes 2 and 3 also move the client to rank 1 in queries that were already counted as
answered with the client at rank 2 or 3. Recall@1 of the typo queries goes from 0.31 to 0.81
on the benchmark slices and from 0.25 to 0.88 on the held-out slices.

What fix 1 costs:

- **Some empty results are now one wrong document.** 5 benchmark queries and 2
  held-out queries that returned nothing before now return one wrong document with a score
  from 0.05 to 0.07: `tax bills` returns a water bill. They failed before and they fail
  now, but a wrong answer can cost the advisor more time than no answer.
- **Precision** on the benchmark slices falls from 0.70 to 0.67 (held-out: 0.70 to 0.72).
  Name queries with no strong document now also show weak documents of that client:
  `inês m` returns the client and two of her documents at 0.09 and 0.08.
- **The margin to noise is small.** The floor of the weak level is 0.03. The best document of
  a query that nothing answers scores up to 0.020 on the benchmark slices
  (`carbon credit registry extract`) and up to 0.016 on the held-out slices
  (`marriage certificate`). All 30 such queries still return nothing. A query like these
  with one document at 0.03 will return it.

Fix 1 recovers only a part of what the old cut lost. The first measurement counted 25
benchmark queries whose wanted document was a candidate that scored under 0.1. The new cut
brings back 7 of them. The others score under 0.03 or far under the best document, in the
same range as the documents of queries that nothing answers. No cut on this reranker's score
separates the two groups (see "Why queries still fail").

## Before and after, per query type

Every cell is before → after. Before: the code at commit `99c29ec`.

Benchmark slices (the fixes were chosen on these):

| Type | Queries | Recall@1 | Recall@3 | Recall@10 | MRR@10 | Precision | Failed | p50 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| exact_name | 18 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 0.41 → 0.41 | 0 → 0 | 2262 → 2210 |
| partial | 15 | 0.90 → 0.97 | 1.00 → 1.00 | 1.00 → 1.00 | 0.97 → 1.00 | 0.64 → 0.58 | 0 → 0 | 2215 → 2458 |
| typo | 18 | 0.31 → 0.81 | 0.72 → 0.89 | 0.83 → 0.89 | 0.50 → 0.86 | 0.38 → 0.39 | 5 → 2 | 2351 → 2281 |
| semantic | 32 | 0.37 → 0.43 | 0.39 → 0.48 | 0.39 → 0.48 | 0.44 → 0.51 | 0.94 → 0.81 | 18 → 15 | 2519 → 2514 |
| multilingual | 19 | 0.53 → 0.53 | 0.53 → 0.53 | 0.53 → 0.53 | 0.53 → 0.53 | 0.95 → 0.82 | 9 → 9 | 2404 → 2303 |
| document_type | 19 | 0.68 → 0.73 | 0.89 → 0.95 | 0.89 → 0.95 | 0.84 → 0.89 | 0.94 → 0.94 | 2 → 1 | 2261 → 2194 |
| scoped | 16 | 0.94 → 0.94 | 1.00 → 1.00 | 1.00 → 1.00 | 0.97 → 0.97 | 0.72 → 0.72 | 0 → 0 | 2442 → 2449 |
| ambiguous | 12 | 0.18 → 0.26 | 0.43 → 0.58 | 0.46 → 0.64 | 0.50 → 0.75 | 0.81 → 0.71 | 5 → 2 | 2391 → 2270 |
| **all with an answer** | 149 | 0.60 → 0.69 | 0.71 → 0.77 | 0.73 → 0.78 | 0.69 → 0.78 | 0.70 → 0.67 | 39 → 29 | 2368 → 2331 |
| negative (returned something) | 18 | | | | | | 0 → 0 | 2472 → 2275 |

Held-out slices:

| Type | Queries | Recall@1 | Recall@3 | Recall@10 | MRR@10 | Precision | Failed | p50 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| exact_name | 12 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 0.48 → 0.48 | 0 → 0 | 3764 → 2037 |
| partial | 10 | 0.95 → 0.95 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 0.78 → 0.78 | 0 → 0 | 3697 → 2336 |
| typo | 12 | 0.25 → 0.88 | 0.67 → 0.88 | 0.83 → 0.92 | 0.49 → 0.92 | 0.52 → 0.54 | 4 → 1 | 3776 → 2468 |
| semantic | 21 | 0.20 → 0.51 | 0.20 → 0.51 | 0.20 → 0.51 | 0.24 → 0.57 | 0.90 → 0.88 | 16 → 9 | 4543 → 2467 |
| multilingual | 11 | 0.14 → 0.14 | 0.18 → 0.18 | 0.18 → 0.18 | 0.18 → 0.18 | 0.75 → 0.50 | 9 → 9 | 4179 → 2561 |
| document_type | 12 | 0.56 → 0.64 | 0.75 → 0.83 | 0.79 → 0.88 | 0.92 → 1.00 | 0.88 → 0.90 | 1 → 0 | 6119 → 2682 |
| scoped | 10 | 0.75 → 0.85 | 0.80 → 0.90 | 0.80 → 0.90 | 0.80 → 0.90 | 0.73 → 0.76 | 2 → 1 | 3659 → 2150 |
| ambiguous | 9 | 0.41 → 0.41 | 0.74 → 0.78 | 0.74 → 0.78 | 0.89 → 0.89 | 0.78 → 0.72 | 1 → 1 | 3531 → 2764 |
| **all with an answer** | 97 | 0.49 → 0.66 | 0.62 → 0.73 | 0.64 → 0.75 | 0.64 → 0.78 | 0.70 → 0.72 | 33 → 21 | 4179 → 2457 |
| negative (returned something) | 12 | | | | | | 0 → 0 | 5002 → 2283 |

Per slice:

| Slice | Written by | Queries with an answer | Recall@10 | MRR@10 | Failed | No-answer queries that return nothing |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| fable | Claude Fable 5.2 | 50 | 0.76 → 0.79 | 0.69 → 0.76 | 11 → 9 | 6 → 6 of 6 |
| astra | GPT-6.2 Astra | 50 | 0.65 → 0.70 | 0.62 → 0.72 | 19 → 14 | 6 → 6 of 6 |
| neon | Gemini 4 Neon | 49 | 0.79 → 0.85 | 0.77 → 0.87 | 9 → 6 | 6 → 6 of 6 |
| holdout_astra | GPT-6.2 Astra, new session | 47 | 0.61 → 0.73 | 0.57 → 0.74 | 19 → 12 | 6 → 6 of 6 |
| holdout_fable | Claude Fable 5.2, new session | 50 | 0.68 → 0.76 | 0.70 → 0.82 | 14 → 9 | 6 → 6 of 6 |

[REPORT.md](tests/evals/runs/synthetic_v1/REPORT.md) has all measures, the
list of the queries that changed, and every failed query with what it wanted and what it got.

### Latency

The fixes add no measurable time. The reranker is about 98% of the time of a query, and
the fixes do not change what the reranker reads.

| | Before | After |
| --- | ---: | ---: |
| Search without the reranker, all 276 queries, p50 | 45 ms | 42 ms |
| Search without the reranker, all 276 queries, p95 | 99 ms | 101 ms |
| Full search, benchmark slices, p50 | 2368 ms | 2331 ms |
| Full search, benchmark slices, p95 | 3356 ms | 6354 ms |
| Full search, held-out slices, p50 | 4179 ms | 2457 ms |
| Full search, held-out slices, p95 | 9337 ms | 5850 ms |

The two rows without the reranker are the clean comparison: the old and the new code ran
at the same time on the same machine. They cover everything that the fixes touch: the
client query with `unaccent` and the name check, the cut, and the merge.

The rows of the full search are not a clean comparison. The laptop (Apple M1 Pro, CPU)
also ran other jobs during these runs, and the reranker takes as long as the CPU lets
it. A second run of the old code on the held-out slices measured 2874 ms and 5084 ms p50
for the two slices, where the first run measured 3551 ms and 4547 ms. The same code and
data differ by more between two runs than the old code differs from the new code. On an
idle machine the first measurement gave 2.4 s p50 and 3.4 s p95, and that is still the
best estimate for the new code.

## How the benchmark was made

1. **One spec.** [SPEC.md](tests/evals/datasets/synthetic_v1/SPEC.md) describes the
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
4. **Blind check by a second model.** The checker saw the records and the shuffled query
   texts, not the labels and not the query types.
5. **A third model decided every disagreement**, also blind. The final grade of a contested
   pair is the median of the three grades.
   Each slice keeps the checker's labels, the third model's grades and reasons, and
   the disagreement log in `annotations/`
   ([Fable example](tests/evals/datasets/synthetic_v1/fable/annotations/)).

| Slice | Writer | Checker, third model | Pairs compared | Agreed | Same set of wanted records | Changed after the check |
| --- | --- | --- | ---: | ---: | ---: | --- |
| fable | Fable | Astra, Neon | 120 | 84 | 48 of 56 queries | 18 pairs (16 only add or remove a grade 1) |
| astra | Astra | Neon, not needed | 71 | 71 | 56 of 56 queries | 0 |
| neon | Neon | Fable, Astra | 94 | 78 | 52 of 55 queries | 8 pairs (7 only add or remove a grade 1) |
| holdout_astra | Astra, new session | Neon, not needed | 75 | 75 | 53 of 53 queries | 0 |
| holdout_fable | Fable, new session | Astra, Neon | 101 | 85 | 53 of 56 queries | 5 pairs |

A pair is one query and one record that the writer or the checker listed. Both Astra slices
have full agreement. Their queries have one clear target each, and the logs of the checker's
sessions show that it read only the blind input.

6. **The real pipeline.** Each slice goes into its own empty Postgres through `POST /clients`
   and `POST /clients/{id}/documents`. Claude (`claude-haiku-5-5`) wrote all 155 summaries
   through the app's own gateway on 11 December 2026; none failed. Each query calls
   `GET /search?q=...&limit=10` with the real embedding model, full-text search, trigram
   search, fusion, and the real reranker. No reranker call timed out.

Each slice saves its summaries in `summaries/clean.json`
([Fable example](tests/evals/datasets/synthetic_v1/fable/summaries/clean.json)).
The harness checks the SHA-256 of each document before replay. A normal run needs no
Anthropic key. The [dataset card](tests/evals/datasets/synthetic_v1/README.md) explains
how the original files became JSONL and qrels.

### The held-out slices

The first three slices showed what to fix, and the rule of fix 1 was chosen on their scores.
A rule that is tested on the data that it was chosen on looks better than it is. So two new
slices were made before the code changed:

- **holdout_astra**: 10 clients, 30 documents, 53 queries. GPT-6.2 Astra wrote it in a new
  session with a new checkout. The log of that session shows that it read TASK.md and SPEC.md
  and no other file.
- **holdout_fable**: 11 clients, 33 documents, 56 queries. Claude Fable 5.2 wrote it in a
  new session that had only TASK.md and SPEC.md.

Both got the same blind label check as the first slices (see the table above). Then the
slices, the final labels, and the runs of the old code went into one commit (`3f21308`),
before any change in `src/`.

What limits the value of the held-out check:

- The writers are the same models as for the first slices, in new sessions. The spec is the
  same, so the slices are alike in style. A slice by a fourth model or by an advisor is a
  stronger check.
- holdout_fable comes from the same model as the author of the fixes, in a session that saw
  no code and no results. holdout_astra alone shows the same direction: 19 failed queries
  before, 12 after.
- The author of the fixes saw some held-out data before the code changed: the totals of the
  old code's run, the texts of the 6 no-answer queries of holdout_astra, and the texts of the
  16 contested queries of holdout_fable. No rule and no number changed after that.

## Harness migration check, 13 December 2026

The [new harness](tests/evals/README.md) captured all five books at `9ff089d` using
the same application code and recorded summaries. All 276 requests succeeded and no
reranker timed out. The [new report](tests/evals/runs/synthetic_v1/REPORT.md) scores
the [captured hits](tests/evals/runs/synthetic_v1/). Here “published” means the **after**
column above. Both rows in each split agree at the published precision.

| Split | Run | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | Correct empty | p50 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dev | Published | 0.69 | 0.77 | 0.78 | 0.78 | 0.75 | 0.67 | 29/149 | 18/18 | 2331 |
| dev | New | 0.69 | 0.77 | 0.78 | 0.78 | 0.75 | 0.67 | 29/149 | 18/18 | 1841 |
| test | Published | 0.66 | 0.73 | 0.75 | 0.78 | 0.73 | 0.72 | 21/97 | 12/12 | 2457 |
| test | New | 0.66 | 0.73 | 0.75 | 0.78 | 0.73 | 0.72 | 21/97 | 12/12 | 1627 |

Rescoring the [published responses](tests/evals/runs/synthetic_v1/archive/default/)
with 1/rank reproduced the original per-query ranking measures to floating-point
precision. Fresh ingestion reproduced every verdict. Two queries in `holdout_fable`
changed quality because the API returned an additional document.

- `holdout_fable-q20`, **statement**, gained a wanted custody statement at rank 4.
  Recall@10 rose from 2/3 to 3/3, nDCG from 0.65949 to 0.84884 and precision from
  2/4 to 3/5. For held-out ambiguous queries, Recall@5 and Recall@10 went from 0.78
  to 0.81, nDCG from 0.80 to 0.82 and precision from 0.72 to 0.73.
- `holdout_fable-q56`, **us withholding tax form**, gained an unrelated CRS form at
  rank 3. Precision fell from 1/2 to 1/3. Held-out semantic precision went from
  0.88 to 0.87.

The changes bring `holdout_fable` nDCG from 0.74 to 0.75. Unrounded pooled test
Recall@10 went from 0.74521 to 0.74865, nDCG from 0.73103 to 0.73299 and precision
from 0.71720 to 0.71637. Dev quality matched on every query. The p50 timings above
are for positive queries. CPU load varied between measurements.

### Why the API returned different hits

Four additional fresh ingests with the cut disabled reproduced both possible scores
for each document. Full-text search breaks equal ranks by randomly generated chunk
ID. That changes the positions used by rank fusion to choose the one passage the
reranker reads. Vector positions stayed fixed. Scoring each passage separately
confirmed the scores below. The original default responses omit rejected scores,
so the below-cut values come from the diagnostic runs.

| Query | Chunk 0 | Chunk 1 | Effective cut | Additional hit |
|---|---:|---:|---:|---|
| statement | 0.02111 | 0.05604 | 0.03532 | `d-lindqvist-casper-custody-statement` |
| us withholding tax form | 0.05042 | 0.12171 | 0.10000 | `d-lindqvist-aino-crs` |

For example, the CRS chunks ranked 12th and 9th in vector search. With full-text
positions 2 and 5, the first chunk won. At positions 2 and 4 the second won. Both
rank pairs occurred with identical input. Four other queries exchanged equal-grade
hits without changing quality. `astra-q07` and `neon-q46` exchanged clients tied on
name and email scores, with generated client IDs breaking the ties.
`holdout_fable-q08` and `holdout_fable-q14` exchanged two grade-0 documents each.
The run files retain the raw scores and order. No application logic or labels changed.

## Run it

Docker must run. The first run downloads about 1.2 GB of model weights.

```sh
uv run pytest -m eval -s -q        # about 15 minutes: five slices, then the report
```

The run writes raw hits and a Markdown report under `tests/evals/runs/local/synthetic_v1/`.
The [committed report](tests/evals/runs/synthetic_v1/REPORT.md) compares the measured
pipeline with the [original baseline](tests/evals/runs/synthetic_v1/archive/baseline/)
and lists every failure. The benchmark has no quality pass threshold.
See the [eval guide](tests/evals/README.md) for saving runs and replaying the report.

```sh
# Ask Claude for new summaries (needs ANTHROPIC_API_KEY, 155 short calls) and save them:
SEARCH_API_BENCHMARK_RECORD_SUMMARIES=1 uv run pytest -m eval -s -q

# Diagnostic runs with one part switched off. The filenames include the variant.
SEARCH_API_BENCHMARK_VARIANT=no_threshold uv run pytest -m eval -s -q
SEARCH_API_BENCHMARK_VARIANT=no_reranker uv run pytest -m eval -s -q
SEARCH_API_BENCHMARK_VARIANT=no_summaries uv run pytest -m eval -s -q
```

## Measures

The harness scores the first ten hits in API order with `ir-measures` and the trec_eval
provider. It passes 1/rank as the score because a promoted client may precede a document
with a higher API score. The original API scores remain in the run JSON.

- **Recall@k**: the share of the wanted records (grade 2) in the first k hits.
- **MRR@10**: 1 / rank of the first wanted record, 0 if none.
- **nDCG@10**: rank quality with both grades (gain 3 for grade 2, 1 for grade 1).
- **Precision**: the share of the returned hits with grade 1 or 2, for queries that returned
  something.
- **Failed**: no wanted record in the 10 hits (`miss`), or the first one is below rank 3
  (`low`), or a query without an answer returned something (`false_hits`).

Two notes on the tables:

- The low precision of the name queries comes from a label rule. A query for a person wants
  the client record, and the spec calls the other documents of that client noise. The system
  returns the client and then the client's documents.
- The Astra slices are the hardest. Their documents are short and their queries avoid the
  words of the document (`replace a cracked soundboard` for a piano insurance schedule).

## Why queries still fail

Diagnostic runs of the new code on the same data show what each part of the pipeline does:

| Run | Slices | Recall@1 | Recall@3 | Recall@10 | MRR@10 | Precision | Failed | No-answer queries that return nothing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| As shipped | benchmark | 0.69 | 0.77 | 0.78 | 0.78 | 0.67 | 29 of 149 | 18 of 18 |
| Reranker orders, drops nothing | benchmark | 0.76 | 0.90 | 0.93 | 0.88 | 0.15 | 11 | 0 |
| No reranker (fusion order) | benchmark | 0.61 | 0.77 | 0.93 | 0.75 | 0.15 | 30 | 0 |
| No summaries (as without a key) | benchmark | 0.55 | 0.63 | 0.63 | 0.60 | 0.61 | 54 | 18 of 18 |
| As shipped | held-out | 0.66 | 0.73 | 0.75 | 0.78 | 0.72 | 21 of 97 | 12 of 12 |
| Reranker orders, drops nothing | held-out | 0.73 | 0.85 | 0.91 | 0.88 | 0.15 | 10 | 0 |
| No reranker (fusion order) | held-out | 0.62 | 0.81 | 0.91 | 0.79 | 0.15 | 16 | 0 |

The run without summaries was not made on the held-out slices.

- **Retrieval is good.** With full-text and vector search alone, Recall@10 is 0.93 and 0.91.
- **The reranker orders well.** With no cut, Recall@3 is 0.90 and 0.85.
- **The cut is still the largest loss.** It takes Recall@3 down to 0.77 and 0.73. On the
  held-out slices the search without the reranker fails on fewer queries (16) than the
  shipped search (21).
- **The cut is also what makes the result usable.** Without it every query returns 10
  hits, also the 30 queries that nothing answers, and 85% of the hits are noise.
- **The Claude summaries carry the search by meaning.** Without them Recall@10 falls from
  0.78 to 0.63.

The cause of each query that still fails:

| Cause | Benchmark (29) | Held-out (21) | Examples |
| --- | ---: | ---: | --- |
| A. The reranker ranks the wanted document in the top 3 and scores it under the cut | 18 | 11 | `anti money laundering check`, `dividend advice`, `where should his letters go`, `what do we charge him` |
| D. The reranker puts noise above the wanted document | 4 | 2 | `borrowing against the portfolio`, `ragnheidur payslip` |
| E. The wanted document is not among the 10 candidates | 7 | 6 | `Stromrechnung`, `fiche de paie`, `hvem arver sommerhuset`, `passprot` |
| F. The query describes a client, and client search compares letters only | 0 | 2 | `client in the wood trade`, `who used to draw ship plans` |

Cause A in detail. Of the 29 wanted documents, 26 score 0.02 or less. The best document
of a query that nothing answers scores up to 0.02. `anti money laundering check` scores
the screening report 0.005 and ranks it first; `carbon credit registry extract` scores a
document that has nothing to do with it 0.02. The order of the reranker is right and its
score does not say whether the first document is an answer. A lower floor brings these
queries back only together with the noise.

Cause E in detail. 9 of the 13 queries are in another language than the document. The
embedding model (`bge-small-en-v1.5`) and the full-text configuration (`english`) are
English only: a Dutch or French query finds a document only through English words in its
summary. A typo in a document word (`passprot`) finds nothing: only client search has
typo tolerance.

## What the first measurement showed

This section describes the code at commit `99c29ec`, before the three fixes, on the three
benchmark slices. It is the reason for the fixes.

| Run | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed of 149 | Empty for the 18 without answer | p50 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| As shipped then | 0.60 | 0.71 | 0.73 | 0.69 | 0.67 | 0.70 | 39 | 18 | 2368 |
| Reranker orders, drops nothing | 0.70 | 0.88 | 0.93 | 0.84 | 0.83 | 0.15 | 14 | 0 | * |
| No reranker (fusion order) | 0.54 | 0.73 | 0.91 | 0.70 | 0.74 | 0.15 | 36 | 0 | 47 * |
| No summaries (as without a key) | 0.43 | 0.52 | 0.54 | 0.49 | 0.50 | 0.63 | 69 | 18 | * |

\* The three diagnostic runs shared the CPU with each other. Their latency is too high: the
47 ms is an upper limit, and the other two are not shown.

What the runs said:

- **Retrieval was good.** With full-text and vector search alone, Recall@10 was 0.91.
- **The reranker ordered well.** It lifted Recall@3 from 0.73 to 0.88 and MRR from 0.70 to
  0.84.
- **The fixed cut at 0.1 threw most of that away.** With the cut, Recall@3 was 0.71: lower
  than with no reranker at all. For queries by meaning it was 0.39 with the cut and 0.81
  without.
- **The cut was also what kept noise out.** Without it every query returned 10 hits, also the
  18 queries that nothing answers, and precision fell from 0.70 to 0.15.
- **The Claude summaries carry the search by meaning.** Without them Recall@10 fell from 0.73
  to 0.54, and for queries in another language from 0.53 to 0.08.
- **The reranker is 98% of the latency**: 2.4 s p50 with it, 47 ms without.

The cause of each of the 39 failures:

| Cause | Failed queries | Examples | Fix |
| --- | ---: | --- | --- |
| A. The wanted document was a candidate, and the reranker scored it under 0.1 | 25 | `statements`, `tax bills`, `life policy`, `anti money laundering check`, `seguro de vida` | Fix 1 brought back 7 |
| B. The client was found but ranked under the client's own documents | 2 | `holzel`, `aya ben saleem` | Fixes 2 and 3: both answered |
| C. The client was not matched because the query has no accents | 1 | `jurgen bottcher` for Jürgen Böttcher | Fix 2: answered |
| D. The reranker put noise above the wanted document | 4 | `borrowing against the portfolio`, `contrat de location du logement` | Open |
| E. The wanted document was not among the 10 candidates | 7 | `Stromrechnung`, `hypothekenangebot`, `passprot`, `money due from investors` | Open |

Causes B and C in detail. Client scores are trigram similarities (0.5 to 1.0) and document
scores are reranker probabilities, and one sorted list mixed them. A name with a typo scores
the client 0.5 to 0.8, and the documents that contain the correct name score 0.67 to 0.98.
`word_similarity` does not fold accents: `holzel` scored Hölzel exactly 0.50, and
`jurgen bottcher` scored Jürgen Böttcher under 0.5.

Cause E in detail. The embedding model (`bge-small-en-v1.5`) and the full-text configuration
(`english`) are English only. A German or French query finds a document only through English
words in its summary. A typo in a document word (`passprot`) finds nothing: only client search
has typo tolerance.

No fixed cut works. From the scores of the run that drops nothing:

| Cut | Recall@3 | Recall@10 | MRR@10 | Precision | Failed of 149 | Empty for the 18 without answer |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.1 (shipped then) | 0.71 | 0.73 | 0.69 | 0.70 | 39 | 18 |
| 0.05 | 0.74 | 0.75 | 0.72 | 0.64 | 35 | 18 |
| 0.02 | 0.76 | 0.78 | 0.74 | 0.60 | 31 | 17 |
| 0.01 | 0.79 | 0.81 | 0.77 | 0.56 | 26 | 16 |
| 0.005 | 0.82 | 0.85 | 0.79 | 0.53 | 22 | 15 |
| 0.001 | 0.86 | 0.90 | 0.82 | 0.40 | 16 | 10 |
| 0 | 0.88 | 0.93 | 0.84 | 0.15 | 14 | 0 |

Of the wanted documents, 38% scored under 0.1 and 18% under 0.01. Of the noise documents, 10%
scored 0.1 or more. The best document for `carbon credit registry extract`, which nothing
answers, scored 0.02. This is why fix 1 has a floor at 0.03 and why it is relative to the
best document: a lower floor lets the no-answer queries through, and a plain cut at 0.03
keeps weak noise next to a strong match.

## Other findings

- **Equal scores had no fixed order (fixed).** A client whose description names another
  client ties with that client: `henrik lindqvist` scores Henrik Lindqvist 1.0 and also Inês
  Carvalho 1.0, because her description says "Married to Henrik Lindqvist". Before fix 2,
  the client who is only mentioned came first in some runs. Now the name match comes first.
- **Two runs on the same data were not identical.** Before the fixes, a run with live
  summaries and the replay of the same summaries returned 9 of 167 queries in a different
  order, and 4 more with a different document score. After the fixes, two runs of the fable
  slice returned the same hits in the same order for all 56 queries, and one document score
  differed. What remains is the best chunk of a document: full-text ties between chunks have
  no fixed order, so the reranker can read a different chunk of the same document
  (`custody statement` scored the same document 0.52 in two runs and 0.91 in a third).
- **Claude does not keep to the summary prompt.** The prompt asks for at most 60 words: 68 of
  the first 92 summaries are longer (median 66, longest 98). The prompt forbids "he", "she",
  "his", "her": 20 of 92 summaries use one.
- **A summary can get the client's role wrong.** The lease `d-carvalho-porto-lease` says that
  the client lets a flat. The summary says "The client is the tenant, and the document can
  serve as proof of residential address". The prompt does not tell Claude which party the
  client is. Only the Fable slice summaries were read for such errors; this is the one found.
- **Indexing** took 1.2 to 1.3 s p50 per slice and 2.4 s at most per document with the live
  Claude call, and about 0.1 s without it.

## Next fixes, with the expected effect

Nothing here is done.

1. **Use multilingual models.** A multilingual embedding model and a multilingual reranker
   (for example `bge-m3` and `bge-reranker-v2-m3`) and a `simple` or per-language full-text
   configuration. 18 of the 30 queries in another language fail, and this is the largest
   group that no fix here touched. Not measured.
2. **Get a relevance score that separates a weak match from noise.** 29 of the 50 queries that
   still fail have the wanted document in the top 3 of the reranker and under the cut
   (cause A), and no cut on the score of `bge-reranker-base` can tell them from noise.
   Measured ceiling with no cut: 11 and 10 failures, not 29 and 21. Options: a reranker
   with better calibrated scores (`bge-reranker-v2-m3` is the candidate, and it is
   multilingual), or return the best one to three candidates of such a query marked as
   weak matches, so the advisor sees that they are a guess. Choose on new slices.
3. **Cut the latency.** 98% is the reranker on 10 candidates. Skip it when the query is a
   clear client match (55 of the 276 queries here are a name, a part of a name, or an email),
   rerank fewer candidates, or use a smaller or quantized model. Estimate: name queries in
   under 100 ms.
4. **Give the summary prompt the client's name and check its output.** Tell Claude who the
   client is, so the role is right, and reject or retry a summary that is too long. The
   summaries are worth it: they add 0.19 Recall@10.
5. **Find a client by the meaning of the description.** Client search compares letters
   only. `client in the wood trade` and `who used to draw ship plans` find nobody. Embed the
   client description like a document chunk. 2 held-out queries.
6. **Add typo tolerance for document words.** Trigram match on titles and summaries, or spell
   correction against the words of the corpus. `passprot` and `pensoin statement` fail in
   three slices.
7. **Make the best chunk of a document the same on every run.** Add the chunk position as
   the last sort key of the full-text and vector queries.

## Limits of this benchmark

- The data is synthetic and the labels come from models, not from advisors. Three models
  judged every contested label, and people judged none.
- Each slice has about 30 documents in its own database. A real book of clients has thousands,
  and more near-duplicates. Recall and precision will be lower there, and the database part of
  the latency higher. The two-level cut compares a document with the best document of the
  same query: with thousands of documents, more queries have a strong match, and the weak
  level is used less.
- Each query ran once. Latency comes from one laptop that also ran other jobs.
- The label rule for name queries is strict (see the precision note under "Measures").
- The held-out slices come from the same spec and the same models as the first three (see
  "The held-out slices").
- The numbers of the first measurement, the sweep of the cut, and the choice of the two
  numbers of fix 1 use the same 167 queries. Only the held-out column is free of that.

## Smoke eval

Run from the checkout with Docker running. The first run downloads about 1.2 GB of model weights.

```sh
uv run pytest -m slow -s -q tests/evals/test_smoke.py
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
replayed from [clean.json](tests/evals/datasets/smoke/summaries/clean.json), so the run is
repeatable and needs no Anthropic key. Two payment documents have no summary, like documents
stored without a key. The corpus is small: the numbers show that the pipeline works end to end
and where it fails, not how it behaves on a large book of clients.

### Measured on 11 December 2026

The three search fixes did not change these results: a run of the new code gave the same
measures and the same two misses.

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

- `address proof` returned the London bill first, but not the Madrid bill. The Madrid summary
  in the corpus says "evidence of residential address", and the reranker scores that passage
  0.004: under the lowest cut (0.03) and far under the London bill. With the summary worded "proof of the client's
  residential address", the same passage scores 0.18 and is returned. Search quality depends on
  how the summary is worded.
- `investment income payments` returned neither the dividend statement nor the payout notice.
  Both have no summary, and their short texts share no word with the query: the reranker
  scores both under 0.01.

The Spanish query naming Iberdrola found the Madrid bill.

Warm request latency on an idle Apple M1 Pro was **329.4 ms p50** and **457.2 ms p95**. The timer
covers each in-process HTTP request after model warmup and ingestion. It excludes the two HTTP 422
responses. Each of the 13 valid queries ran once. With this sample size, the nearest-rank p95 is
the slowest request. Two more runs produced the same ranking metrics, a p50 of 342 and 344 ms, and
a p95 of 416 and 355 ms.

Every document here is one short chunk, so the reranker reads at most seven short passages.
The 2-6 seconds in the [README](README.md) are for 10 full-size candidates.

### Add a case

Add one line to [queries.jsonl](tests/evals/datasets/smoke/queries.jsonl) and a grade-2
row in [dev.tsv](tests/evals/datasets/smoke/qrels/dev.tsv) for every relevant client or document.
For an invalid or no-match query, set `metadata.expect_empty` to true and omit qrels.
Use `metadata.status` for the HTTP status and `metadata.require_hit` for a required example.
The [eval guide](tests/evals/README.md) describes the file format.
