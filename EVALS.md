# Search quality

The [advisor book](tests/evals/datasets/advisor_book/README.md) tests search across
45 clients in 43 households and 230 documents. Level 1 asks about people and short notes.
Level 2 asks about tables and clauses in longer records. Level 3 repeats the same
queries with damaged text. Every run indexes the whole book.

Of 235 queries, 120 are dev and 115 are test. Paraphrases stay together, as do queries
targeting a single household. Product examples stay in dev.

Three LLM agents wrote and graded the benchmark. Fable wrote the queries and
graded the clean records. Astra independently graded pooled candidates. They agreed on
92.8% of 4,102 pairs (Cohen’s κ = 0.83). Neon settled the 297 disputes. We froze the
[same grades](tests/evals/datasets/advisor_book/README.md#labelling) for all parses
before this measurement.

## R4 validation

Across 220 positive clean searches, median latency fell **23%**, from 1,777 to
**1,368 ms**. The 95th percentile fell from 2,852 to 2,752 ms. The same searches
still failed the top-three check on each advisor split. More supporting hits improved
average nDCG@10, with some loss of precision and a risk of missing later answers.

### Advisor book

We ran the [API benchmark](tests/evals/README.md) on the same M3 Pro on 14 December
2026. The baseline recordings at `7ef9f1b` match the application and harness on main
at `06c5b5e`. The new recordings at `06da724` use the R4 defaults. Each run warmed
the models and replayed recorded summaries. All 746 advisor and synthetic requests
completed without reranker timeouts. We skipped mild OCR.

Failures count positive searches without a grade 2 hit in the first three. Precision
averages the fraction of grade 1 or 2 hits over nonempty positive results. Latency
is in milliseconds for positive searches. The last column uses the decision-model
experiment's extended judgments at `0544751` on the same responses. Other quality
columns use the original judgments.

| Corpus | Split | Revision | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 | Extended nDCG@10 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | dev | [Main](tests/evals/runs/advisor_book/clean__default@7ef9f1b.json) | 0.8080 | 0.7821 | 0.8322 | 13/112 | 0.7101 | 8/8 | 1856 | 3062 | 0.8008 |
| clean | dev | [R4](tests/evals/runs/advisor_book/clean__default@06da724.json) | 0.8118 | 0.7840 | 0.8347 | 13/112 | 0.7127 | 8/8 | 1458 | 2899 | 0.8046 |
| clean | test | [Main](tests/evals/runs/advisor_book/clean__default@7ef9f1b.json) | 0.7947 | 0.7504 | 0.8053 | 12/108 | 0.7823 | 7/7 | 1747 | 2427 | 0.7902 |
| clean | test | [R4](tests/evals/runs/advisor_book/clean__default@06da724.json) | 0.8027 | 0.7504 | 0.8160 | 12/108 | 0.7698 | 7/7 | 1300 | 2293 | 0.7982 |
| ocr_bad | dev | [Main](tests/evals/runs/advisor_book/ocr_bad__default@7ef9f1b.json) | 0.8038 | 0.7928 | 0.8370 | 13/112 | 0.6969 | 8/8 | 1810 | 2969 | 0.7962 |
| ocr_bad | dev | [R4](tests/evals/runs/advisor_book/ocr_bad__default@06da724.json) | 0.8056 | 0.7947 | 0.8317 | 13/112 | 0.6901 | 8/8 | 1516 | 2946 | 0.7987 |
| ocr_bad | test | [Main](tests/evals/runs/advisor_book/ocr_bad__default@7ef9f1b.json) | 0.7759 | 0.7305 | 0.7827 | 14/108 | 0.7689 | 7/7 | 1699 | 2297 | 0.7712 |
| ocr_bad | test | [R4](tests/evals/runs/advisor_book/ocr_bad__default@06da724.json) | 0.7801 | 0.7340 | 0.7886 | 14/108 | 0.7494 | 7/7 | 1315 | 2286 | 0.7754 |

Two-sided paired t-tests on per-query nDCG@10 gave p = 0.0444 on clean dev and
0.6908 on bad OCR dev. The test values were 0.0958 and 0.5268 respectively.
With extended judgments the corresponding dev values were 0.0444 and 0.5772.
Both test values stayed the same. The dev splits informed calibration. The small
bad OCR dev gain varied between the earlier dev run and this independent run.

The 0.05 precision tolerance held across the full splits. On near-duplicates alone,
bad OCR dev precision fell from 0.6286 to 0.5700 across 13 queries. The three
near-duplicate test queries also lost precision, from 0.3889 to 0.3333 on clean
and to 0.2778 on bad OCR. Their nDCG@10 stayed unchanged.

**Early stopping can omit wanted documents.** We scored complete lists for a
targeted check of 101 document searches per advisor corpus, including cases with
a confident hit or a wanted candidate absent from the response. We applied the R4
cut and merge to both the full list and its stopped prefix. Stopping changed six
clean lists and five bad OCR lists. One bad OCR table lookup lost five grade 2
documents that full reranking kept. Running both modes on those same candidates
confirmed the loss. A wanted result still ranked in the top three. No other
checked advisor list lost a grade 2 document. Set
`SEARCH_API_SEARCH_RERANKER_EARLY_STOP_ENABLED=false` to score every candidate.

The same check covered 101 synthetic lists across the five books. Two lists
changed and neither lost a grade 2 document.

### Synthetic v1 and smoke

We weighted each positive search across the [five synthetic books](tests/evals/runs/synthetic_v1/)
equally. Each book kept all six negative searches empty. The number of
top-three failures stayed at 44 of 246. All five individual books stayed within
the precision tolerance.

| Split | Positives | Main nDCG@10 | R4 nDCG@10 | Paired p | Main precision | R4 precision | Correct empty on both |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dev | 149 | 0.7796 | 0.7838 | 0.0211 | 0.6715 | 0.6566 | 18/18 |
| Holdout | 97 | 0.7603 | 0.7610 | 0.3198 | 0.7262 | 0.7090 | 12/12 |
| Pooled | 246 | 0.7720 | 0.7748 | 0.0134 | 0.6924 | 0.6766 | 30/30 |

[Main](tests/evals/runs/smoke/clean__default@7ef9f1b.json) and
[R4](tests/evals/runs/smoke/clean__default@06da724.json) passed the 15 smoke cases.
Both achieved Recall@3 of 0.8750, MRR@3 of 0.9167 and perfect precision on 11 hits.

We reran the 40 additional clean negative probes on both revisions. All result
lists matched, including the two wrong document types. Each version returned
38 empty lists. These probes are separate from the benchmark negatives.

### Repeat measurements

We repeated the full clean book on each revision with fresh databases and the
same harness. The [repeat runs](tests/evals/runs/r4_repeat/advisor_book/) used
main source and migrations from `06c5b5e` and R4 at `06da724`. Both passes ran
one job at a time. Across 220 positives, p50/p95 moved from 1,775/2,896 ms to
1,351/2,777 ms. Clean dev p50 moved from 1,847 to 1,433 ms and test p50 from
1,742 to 1,294 ms. The first pass remains the quality comparison above.

The [SQL timings](tests/evals/runs/r4_repeat/scaling.tsv) use both prepared queries
in one Postgres 18 testcontainer. We alternated which version ran first and used
the [same 12 probes](tests/evals/runs/r4_dev/scaling.tsv) three times per size
after warm-up and vacuum analysis. Embeddings were placeholders. All 108 paired
top-20 lists and scores rounded to eight decimals matched on those probes.

| Copies | Chunks | Main p50 ms | Main p95 ms | R4 p50 ms | R4 p95 ms |
|---|---:|---:|---:|---:|---:|
| 1 | 484 | 5.69 | 20.18 | 0.82 | 1.63 |
| 10 | 4,840 | 59.14 | 225.92 | 3.13 | 10.18 |
| 50 | 24,200 | 295.61 | 1,222.41 | 13.08 | 52.20 |

We also compared the SQL on all 235 advisor searches on one copy of each corpus,
using fixed IDs. The top-20 sets matched and no chunk score differed at eight
decimals. Floating-point differences below 1e-14 reordered ties in two clean
and five bad OCR searches. A separate stress case with a token repeated 300
times in each body changed the leader. The old concatenated vector capped positions
across fields. R4 can still count occurrences in other fields once the body
reaches its position limit.

Migration `0005` backfilled all 484 existing clean chunks with lengths equal to
`length(content_tsv)`. Updates recalculated lengths, including zero for stop words.
Downgrading and upgrading preserved the rows, vectors and IDs. Alembic detected
no outstanding schema changes.

## R4 development measurements

I ran the [API harness](tests/evals/README.md) at `608b2f9` on the M3 Pro on 14 December
2026, using recorded summaries, warm models and dev requests only. I rescored the dev
responses from the checked-in R2 runs at `7ef9f1b` for comparison. Main at `06c5b5e` has the
same application code. The [R4 recordings](tests/evals/runs/r4_dev/) cover 407 requests.
No reranker timed out. The independent runs above include test and holdout.

### Quality and search latency

Failures count positive queries without a grade 2 result in the first three hits.
Precision averages the fraction of grade 1 or 2 hits over nonempty positive results.
Latency is in milliseconds on positive requests. Each advisor run has 112 positives.
The three synthetic dev books contribute 149 positives, pooled by query.

| Corpus | Revision | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Clean | R2 | 0.8080 | 0.7821 | 0.8322 | 13 | 0.7101 | 8/8 | 1856 | 3062 |
| Clean | R4 | 0.8120 | 0.7840 | 0.8347 | 13 | 0.7127 | 8/8 | 1443 | 2895 |
| Bad OCR | R2 | 0.8038 | 0.7928 | 0.8370 | 13 | 0.6969 | 8/8 | 1810 | 2969 |
| Bad OCR | R4 | 0.8095 | 0.7947 | 0.8407 | 13 | 0.6912 | 8/8 | 1518 | 2927 |
| Synthetic | R2 | 0.7796 | 0.8003 | 0.8154 | 25 | 0.6715 | 18/18 | 2028 | 2678 |
| Synthetic | R4 | 0.7838 | 0.8003 | 0.8177 | 25 | 0.6566 | 18/18 | 1458 | 2519 |

The decision-model experiment’s extended dev judgments change only ranking credit for
related documents and precision. Two-sided paired t-tests compare per-query nDCG@10
with R2. These are descriptive because dev guided the choices.

| Corpus | Original p | Extended R2 nDCG@10 | Extended R4 nDCG@10 | Extended R2 precision | Extended R4 precision | Extended p |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 0.0327 | 0.8008 | 0.8049 | 0.7149 | 0.7175 | 0.0327 |
| Bad OCR | 0.0138 | 0.7962 | 0.8026 | 0.6998 | 0.6950 | 0.0078 |

The paired p-value on synthetic dev was 0.0211. The
[smoke run](tests/evals/runs/r4_dev/smoke/clean__default@608b2f9.json) passed all
15 checks with Recall@3 of 0.8750, MRR@3 of 0.9167 and precision of 1.0000 on 11 hits.

The gains came outside the two targeted families. On both revisions the 14 semantic
queries scored 0.6260 on clean and 0.6664 on bad OCR. The 13 near-duplicate queries
scored 0.7131 and 0.6381 respectively. Bad OCR near-duplicate precision fell from
0.6286 to 0.5700, a larger drop than the 0.05 tolerance applied to the full split.

### Where the time went

The [stage timings](tests/evals/runs/r4_dev/profile.tsv) cover the same 36 clean positive
dev queries before and after. I sampled them with Python `Random(42).sample` on main and
selected those IDs from the complete dev run on R4. Python monitoring timed function
entry to return, including awaited work. Other time includes loading documents and owners,
merging, and request overhead. Percentiles are per column and do not add up.

| Stage (ms) | Main p50 | Main p95 | R4 p50 | R4 p95 |
|---|---:|---:|---:|---:|
| Query embedding | 3.953 | 5.343 | 3.821 | 5.699 |
| Client trigram | 5.525 | 9.526 | 5.329 | 12.085 |
| Full text | 16.421 | 54.681 | 5.516 | 9.950 |
| Vector | 3.357 | 5.266 | 4.742 | 5.372 |
| Fusion | 0.056 | 0.073 | 0.051 | 0.069 |
| Reranking | 1911.577 | 3046.837 | 1213.590 | 2973.047 |
| Cut | 0.010 | 0.019 | 0.009 | 0.017 |
| Response serialization | 0.035 | 0.058 | 0.032 | 0.067 |
| Other | 2.657 | 3.593 | 2.945 | 3.882 |
| HTTP total | 1968.706 | 3068.281 | 1236.511 | 2992.285 |

R4 stopped early on 44 of 112 clean positives. The eight slowest requests still scored
all 15 candidates. The full-run and sample percentiles differ because the sample has a
different mix of searches. The 36 baseline queries ran in sample order and R4 used
manifest order.

### Lexical scaling

The [SQL probe](tests/evals/runs/r4_dev/scaling.tsv) ran both prepared queries on
the same Postgres 18 testcontainer after `VACUUM ANALYZE` at each size. Each copy had
45 clients with distinct emails, 230 documents, recorded clean summaries, 484 chunks from
the application chunker and fixed 384-dimensional placeholder embeddings. I timed fetching
up to 20 matches after one warm-up, repeating 12 queries three times per version. The top
IDs and scores rounded to eight decimals matched throughout. Times exclude embedding,
trigram search, vector search and reranking.

| Copies | Chunks | Main p50 ms | Main p95 ms | R4 p50 ms | R4 p95 ms |
|---|---:|---:|---:|---:|---:|
| 1 | 484 | 5.69 | 19.74 | 0.88 | 1.58 |
| 10 | 4,840 | 56.94 | 226.80 | 2.71 | 9.26 |
| 50 | 24,200 | 294.09 | 1228.18 | 12.76 | 50.01 |

For “proof of address” at 50× the median fell from 1,184 to 50 ms. The new SQL sums
only matching positions in each field. Migration `0005` stores and indexes the count of
distinct body terms. The 50× plan used an index-only scan with zero heap fetches for
the average. This still reads one index entry per chunk. Common terms also require
scoring many matches. Replicating a book preserves the term distribution artificially.

### Calibration and limits

I recorded the complete reranker scores with the SQL rewrite before storing lengths.
On clean, bad OCR and synthetic dev the original cut gave nDCG@10 of 0.8084, 0.8034 and
0.7796. Replaying early stopping alone preserved all three scores. Mean pairs per
positive fell from 14.62 to 11.71, 14.52 to 11.88 and 13.53 to 10.00 respectively.
Stopping with a 0.15 leader missed two wanted statements on clean dev. The selected
rule requires a document scoring at least 0.9 or a client with a name match, email
match or perfect score. It checks at least five pairs and stops only when the last
three and a majority of all scores are below 0.02. A relevant document can still
appear late.

Allowing weak hits at 5% of the leader on every query reduced synthetic dev precision
to 0.6196 in replay. R4 uses 5% only after two strong hits and retains the 0.02 weak
floor and the R2 admission checks. On 40 additional clean negative probes written from
the corpus, 38 returned nothing. An employment contract for an inspector and a parking
unit sale contract matched requests for other document types. Both leaders cleared
the original floors. All 40 scored the full candidate list.

I tried increasing the weight of earlier fusion ranks and giving extra credit for
agreement after reranking. Neither reliably improved semantic or near-duplicate ranking.
A 20% bonus for agreement dropped clean near-duplicate nDCG from 0.7133 to 0.6847 in
a replay of the returned top ten. Pair batches of two were slower than individual
scoring on four clean dev queries at six threads. I kept ONNX defaults after a small
thread sweep, since gains depended on workload. No paid model calls were made.

## R2 validation

R2 found a wanted record in the top three for **96 of 108** clean test queries, up from
90 on R1. With bad OCR it found 94, up from 87. On clean multilingual test queries the
failure count fell from nine to four out of 15. The cost was higher latency. Across the
220 clean positives, p50 rose from 1,309 to **1,777 ms** and p95 from 2,038 to **2,852 ms**.

**Calibration caveat.** The revised cut passed the aggregate checks on a second evaluation.
The first evaluation had already revealed the approximate score range of two false hits.
Two calibration probes also repeated test query text. Treat the revised negative counts
as retest results. The [threshold analysis](#r2-threshold-analysis) shows the overlap and
the results at lower floors.

The [harness](tests/evals/README.md) ran on the same Apple M3 Pro on 14 December 2026.
Main at `d0830fe` shares its application and harness with the recorded R1 baseline
`cc129a5`. We reused those runs and rebuilt each book at `7ef9f1b` with multilingual
E5-small and the INT8 BGE M3 reranker. All 746 advisor and synthetic requests completed
with recorded summaries and no reranker timeouts. We did not rerun mild OCR.

### Advisor book

Failures count positives without a grade 2 record in the top three. Precision averages
the grade 1 or 2 fraction over nonempty positive results. Latency covers warm positive
searches in milliseconds. The last column rescores the same responses with the extended
judgments from `0544751` in the decision-model experiment. These add 44 dev and 50 test
grade 1 pairs. All other columns use the original judgments.

| Corpus | Split | Revision | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 | Extended nDCG@10 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | dev | [R1](tests/evals/runs/advisor_book/clean__default@cc129a5.json) | 0.7683 | 0.7644 | 0.7964 | 16/112 | 0.7006 | 8/8 | 1350 | 2080 | 0.7607 |
| clean | dev | [R2](tests/evals/runs/advisor_book/clean__default@7ef9f1b.json) | 0.8080 | 0.7821 | 0.8322 | 13/112 | 0.7101 | 8/8 | 1856 | 3062 | 0.8008 |
| clean | test | [R1](tests/evals/runs/advisor_book/clean__default@cc129a5.json) | 0.7495 | 0.7133 | 0.7676 | 18/108 | 0.7668 | 7/7 | 1242 | 1827 | 0.7459 |
| clean | test | [R2](tests/evals/runs/advisor_book/clean__default@7ef9f1b.json) | 0.7947 | 0.7504 | 0.8053 | 12/108 | 0.7823 | 7/7 | 1747 | 2427 | 0.7902 |
| ocr_bad | dev | [R1](tests/evals/runs/advisor_book/ocr_bad__default@cc129a5.json) | 0.7656 | 0.7572 | 0.8080 | 18/112 | 0.7069 | 8/8 | 1374 | 2160 | 0.7581 |
| ocr_bad | dev | [R2](tests/evals/runs/advisor_book/ocr_bad__default@7ef9f1b.json) | 0.8038 | 0.7928 | 0.8370 | 13/112 | 0.6969 | 8/8 | 1810 | 2969 | 0.7962 |
| ocr_bad | test | [R1](tests/evals/runs/advisor_book/ocr_bad__default@cc129a5.json) | 0.7285 | 0.6909 | 0.7367 | 21/108 | 0.7434 | 7/7 | 1251 | 1805 | 0.7247 |
| ocr_bad | test | [R2](tests/evals/runs/advisor_book/ocr_bad__default@7ef9f1b.json) | 0.7759 | 0.7305 | 0.7827 | 14/108 | 0.7689 | 7/7 | 1699 | 2297 | 0.7712 |

Two-sided paired t-tests on original nDCG@10 gave p = 0.0112 on clean dev and 0.0669
on bad OCR dev. Test p-values were 0.0335 and 0.0411 respectively. Dev guided the cut.

### Synthetic v1 and smoke

The [five-slice report](tests/evals/runs/synthetic_v1/REPORT@7ef9f1b.md) lists the failures.
Each positive query has equal weight. Precision rose in both pools. On Neon alone it fell
from 0.7419 to 0.6902, a drop of 0.0517. The 0.05 tolerance holds for the pooled benchmark
and both splits, but would fail on that individual slice.

| Split | Positives | R1 nDCG@10 | R2 nDCG@10 | Paired p | R1 precision | R2 precision | Correct empty on both |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dev | 149 | 0.7589 | 0.7796 | 0.1681 | 0.6639 | 0.6715 | 18/18 |
| Holdout | 97 | 0.7457 | 0.7603 | 0.5280 | 0.7038 | 0.7262 | 12/12 |
| Pooled | 246 | 0.7537 | 0.7720 | 0.1540 | 0.6795 | 0.6924 | 30/30 |

[R1](tests/evals/runs/smoke/clean__default@cc129a5.json) and
[R2](tests/evals/runs/smoke/clean__default@7ef9f1b.json) passed the 15-case smoke check.
Both scored 0.8750 Recall@3, 0.9167 MRR@3 and 1.0000 precision across 11 returned hits.
The negative returned nothing and both invalid requests returned HTTP 422.

### R2 threshold analysis

The first R2 run at `046f2f2` returned a passport note for “birth certificate” on both
[clean](tests/evals/runs/advisor_book/clean__default@046f2f2.json) and
[bad OCR](tests/evals/runs/advisor_book/ocr_bad__default@046f2f2.json). It also returned
a screening document for “driving licence” in
[holdout Fable](tests/evals/runs/synthetic_v1/holdout_fable/clean__default@046f2f2.json).
The feedback before revision described scores around 0.02 to 0.04 without naming the queries.
The 40 subsequent probes included “birth certificate” on the same advisor book and
“driving licence” on dev Fable, a different book. The latter text also occurs in advisor dev.

The [unfiltered leader scores](tests/evals/runs/r2_dev/negative_leaders.tsv) cover all
34 dev negative requests and 56 probe requests including 16 bad OCR repeats. We ran the
`no_threshold` pipeline on the original books with recorded summaries at `7ef9f1b`.
Replaying the revised cut returned no hits for all 90 requests.

- The largest vector-only negative scored 0.01691 on dev. Excluding both overlapping
  probe texts, the probe maximum was 0.01486. The existing 0.020 floor clears both.
  Including all probes raises the maximum to 0.02023595 on the bad OCR repeat of
  “birth certificate”. On a 0.001 grid, floors from 0.021 through 0.024 preserve the
  weakest wanted vector-only dev leader at 0.024068. A floor of 0.023 or 0.024 also removes
  an irrelevant dev leader at 0.02256.
- A separate probe with both retrievers scored 0.03658. A 0.040 agreement floor clears
  it. Requiring at least that much evidence from vector alone also supports 0.040.
  An extra 0.005 margin is a conservative choice. Dev cannot distinguish 0.040 from
  0.045 here. Both lose wanted vector-only matches at 0.02407, 0.02682, 0.03325 and
  0.03859. The next wanted one scores 0.04870.

The table replays only the admission rule on the complete `046f2f2` responses, keeping
the agreement floor at 0.040 and full-text floor at 0.020. The earlier cut admitted a
superset of these documents. Rejection removes all documents and preserves client order.
The numeric ranking columns show nDCG@10. Rebuilding the index can change candidate order,
so these figures differ slightly from the fresh runs above.

| Vector floor | Clean dev | Clean test | Bad OCR dev | Bad OCR test | Test empty per advisor corpus | Synthetic pooled | Synthetic empty |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.020 | 0.8148 | 0.7948 | 0.8110 | 0.7759 | 6/7 | 0.7833 | 29/30 |
| 0.021 | 0.8148 | 0.7948 | 0.8110 | 0.7759 | 7/7 | 0.7833 | 29/30 |
| 0.025 | 0.8148 | 0.7948 | 0.8110 | 0.7759 | 7/7 | 0.7793 | 29/30 |
| 0.040 | 0.8074 | 0.7948 | 0.8036 | 0.7759 | 7/7 | 0.7720 | 30/30 |
| 0.045 | 0.8074 | 0.7948 | 0.8036 | 0.7759 | 7/7 | 0.7720 | 30/30 |

### Revised thresholds on the original dev recordings

The first R2 candidate passed the dev negative checks but failed independent validation
on negatives. I changed only the admission rule for the leading document. Vector-only
leaders now need 0.045. When both retrievers agree the minimum is 0.04, since a nearby
document of the wrong type can share some words with the query. Full-text-only leaders
still need 0.02. The close-score check and thresholds for subsequent hits are unchanged.

I replayed the new cut on the [first R2 dev responses](tests/evals/runs/r2_dev/candidate/)
with the original dev judgments. The stricter rule only removed complete groups of document
hits. No affected response contained a client. These are replay scores, with no new latency
measurement. The original measurements below describe the earlier cut.

| Dev corpus | nDCG@10 | Failed | Precision | Correct empty |
|---|---:|---:|---:|---:|
| Advisor clean | 0.8085 | 13/112 | 0.7111 | 8/8 |
| Advisor bad OCR | 0.8036 | 13/112 | 0.6969 | 8/8 |
| Synthetic pooled | 0.7796 | 25/149 | 0.6715 | 18/18 |

## Initial R2 multilingual models on dev (superseded cut)

On the M3 Pro, R2 recovered four more multilingual searches in the top three on each
advisor corpus. It still missed `justificatif de domicile` and `Tilgungsplan` on both.
The clean median increased by 498 ms to **1,848 ms**. Clean p95 increased by 953 ms.

I rescored the checked-in R1 runs at `cc129a5` and measured two configurations on
14 December 2026. Each used recorded summaries, all documents, and the same HTTP fixtures
as the [evaluation harness](tests/evals/README.md). I filtered advisor requests to the
120 dev queries per corpus and used only the three synthetic dev books. No reranker timed out.
The [E5-only](tests/evals/runs/r2_dev/e5_only/) and [R2](tests/evals/runs/r2_dev/candidate/)
records retain the original harness metadata (`d0830fe`, dirty working tree). They were
measured before committing the combined change as `c304b1f`. The validation above uses fresh runs
of both R2 cuts.

- E5 alone kept the R1 reranker and cut. It returned a reference letter for the negative
  query “work permit” with bad OCR, so I did not keep this configuration.
- R2 uses multilingual E5-small and BGE reranker v2 M3 INT8 on 15 candidates. I replayed
  unfiltered scores from both advisor corpora and all three synthetic dev slices to choose
  the cut. A leader needs 0.02, or 0.04 if the runner-up scores at least half as much.
  Documents scoring at least 0.15 stay. Weaker hits need 0.02 and a quarter of the best score.

### Advisor dev

Each corpus has 112 positives and eight negatives. The last two columns show nDCG@10 for
the 12 multilingual and 14 semantic positives. Latency is in milliseconds on warm positive
queries. Failures count searches without a grade 2 hit in the top three.

| Corpus | Step | nDCG@10 | R@3 | R@10 | Failed | Precision | Empty | p50 | p95 | Multilingual | Semantic |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | R1 | 0.7683 | 0.7644 | 0.7964 | 16 | 0.7006 | 8/8 | 1350 | 2080 | 0.4811 | 0.5157 |
| clean | E5 alone | 0.7745 | 0.7644 | 0.8016 | 14 | 0.6984 | 8/8 | 1370 | 2163 | 0.5208 | 0.5091 |
| clean | R2 | 0.8158 | 0.7910 | 0.8414 | 12 | 0.7138 | 8/8 | 1848 | 3033 | 0.6488 | 0.6309 |
| ocr_bad | R1 | 0.7656 | 0.7572 | 0.8080 | 18 | 0.7069 | 8/8 | 1374 | 2160 | 0.4795 | 0.5863 |
| ocr_bad | E5 alone | 0.7684 | 0.7526 | 0.7954 | 18 | 0.7069 | 7/8 | 1373 | 2148 | 0.5208 | 0.5318 |
| ocr_bad | R2 | 0.8110 | 0.8017 | 0.8460 | 12 | 0.6998 | 8/8 | 1800 | 2962 | 0.6389 | 0.6633 |

Two-sided paired t-tests on positive nDCG@10 for R2 versus R1 gave p = 0.00598 on clean
and 0.0391 on bad OCR. Treat these as descriptive because dev guided the cut.

### Advisor dev with extended judgments

I rescored the same responses with the decision-model experiment’s `qrels_extended/dev.tsv`.
The extra grade 1 judgments leave recall, failures, empties and latency unchanged.

| Corpus | Step | nDCG@10 | Precision | Multilingual | Semantic |
|---|---|---:|---:|---:|---:|
| clean | R1 | 0.7607 | 0.7036 | 0.4809 | 0.5110 |
| clean | E5 alone | 0.7680 | 0.7033 | 0.5207 | 0.5070 |
| clean | R2 | 0.8085 | 0.7176 | 0.6479 | 0.6262 |
| ocr_bad | R1 | 0.7581 | 0.7079 | 0.4793 | 0.5812 |
| ocr_bad | E5 alone | 0.7599 | 0.7078 | 0.5207 | 0.5267 |
| ocr_bad | R2 | 0.8034 | 0.7026 | 0.6380 | 0.6586 |

### Synthetic dev and smoke

The pooled synthetic dev results cover 149 positives and 18 negatives across Fable, Astra
and Neon. R2 improved multilingual ranking but lost one top-three success among the
32 semantic queries. The paired nDCG@10 comparison with R1 gave p = 0.0165.

| Step | nDCG@10 | Precision | Empty | Multilingual | Semantic |
|---|---:|---:|---:|---:|---:|
| R1 | 0.7589 | 0.6639 | 18/18 | 0.5172 | 0.5192 |
| E5 alone | 0.7540 | 0.6574 | 18/18 | 0.5172 | 0.4881 |
| R2 | 0.8013 | 0.6713 | 18/18 | 0.7932 | 0.4975 |

Smoke passed all required checks. Recall@3 was 0.8750 and micro precision was 1.0000.
The ambiguous income query returned nothing and address proof returned one of two bills.

## R1 validation

On clean test queries, R1 found a wanted record in the top three for **90 of 108** searches,
up from 81. All nine gains came without losing a previous top-three success. With bad OCR,
R1 recovered six searches and lost one. Both versions returned nothing for all seven test
negatives on each corpus. Multilingual queries still accounted for nine of the 18 clean failures.

The [harness](tests/evals/README.md) measured main (`e57a2f7`) and R1 (`cc129a5`) separately
on the same Apple M3 Pro on 14 December 2026. We reused the fresh main run from the first
validation. Both revisions used local BGE models and recorded summaries. All 746 advisor and
synthetic requests per revision succeeded with no reranker timeouts. We did not rerun mild OCR.

R1 uses field-weighted BM25, recognizes adjacent swaps in first names and reranks up to 15
documents individually. The first cut returned hits on two of 30 synthetic negatives.
The revised cut requires the best document to score at least 0.025 when both retrievers find
it and 0.03 otherwise. Strong hits start at 0.125. Other hits need at least 0.025 and one
fifth of the best score. Calibration used advisor and synthetic dev queries.

### Advisor book

Each revision links to its recorded responses. A failure means no grade 2 record in the first
three hits. Precision averages the fraction of grade 1 or 2 hits over nonempty positive results.
Latency covers warm positive searches in milliseconds. The extended column rescores the same
responses with `experiments/decision_model/qrels_extended/{dev,test}.tsv` from `0544751`.
These add 44 dev and 50 test grade 1 pairs. All other columns use the repository judgments.

| Corpus | Split | Revision | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 | Extended nDCG@10 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | dev | [main](tests/evals/runs/advisor_book/clean__default@e57a2f7.json) | 0.6956 | 0.7054 | 0.7254 | 23/112 | 0.6823 | 8/8 | 1652 | 1875 | 0.6887 |
| clean | dev | [R1](tests/evals/runs/advisor_book/clean__default@cc129a5.json) | 0.7683 | 0.7644 | 0.7964 | 16/112 | 0.7006 | 8/8 | 1350 | 2080 | 0.7607 |
| clean | test | [main](tests/evals/runs/advisor_book/clean__default@e57a2f7.json) | 0.6701 | 0.6390 | 0.6826 | 27/108 | 0.7398 | 7/7 | 1520 | 1878 | 0.6665 |
| clean | test | [R1](tests/evals/runs/advisor_book/clean__default@cc129a5.json) | 0.7495 | 0.7133 | 0.7676 | 18/108 | 0.7668 | 7/7 | 1242 | 1827 | 0.7459 |
| ocr_bad | dev | [main](tests/evals/runs/advisor_book/ocr_bad__default@e57a2f7.json) | 0.6648 | 0.6664 | 0.6951 | 28/112 | 0.6742 | 8/8 | 1655 | 1873 | 0.6597 |
| ocr_bad | dev | [R1](tests/evals/runs/advisor_book/ocr_bad__default@cc129a5.json) | 0.7656 | 0.7572 | 0.8080 | 18/112 | 0.7069 | 8/8 | 1374 | 2160 | 0.7581 |
| ocr_bad | test | [main](tests/evals/runs/advisor_book/ocr_bad__default@e57a2f7.json) | 0.6814 | 0.6483 | 0.6819 | 26/108 | 0.7439 | 7/7 | 1543 | 1878 | 0.6784 |
| ocr_bad | test | [R1](tests/evals/runs/advisor_book/ocr_bad__default@cc129a5.json) | 0.7285 | 0.6909 | 0.7367 | 21/108 | 0.7434 | 7/7 | 1251 | 1805 | 0.7247 |

Two-sided paired t-tests on positive queries’ original nDCG@10 gave p = 0.000407 on clean
dev and 0.0000193 on bad OCR dev. On test, p = 0.000757 and 0.0284 respectively. The dev
comparisons are descriptive because dev guided calibration. Across both clean splits, median
latency fell from 1,619 to 1,309 ms while p95 rose from 1,876 to 2,038 ms.

### Synthetic v1 and smoke

The [five-slice report](tests/evals/runs/synthetic_v1/REPORT@cc129a5.md) lists R1 failures.
The comparison below pairs each positive query with its response on main. Pooling weights
queries equally. Holdout precision fell by 0.0225 and both previous false positives cleared.

| Split | Positive queries | Main nDCG@10 | R1 nDCG@10 | Paired p | Main precision | R1 precision | Correct empty on both |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dev | 149 | 0.7452 | 0.7589 | 0.04975 | 0.6749 | 0.6639 | 18/18 |
| Holdout | 97 | 0.7294 | 0.7457 | 0.13339 | 0.7263 | 0.7038 | 12/12 |
| Pooled | 246 | 0.7390 | 0.7537 | 0.01416 | 0.6947 | 0.6795 | 30/30 |

[Main](tests/evals/runs/smoke/clean__default@e57a2f7.json) and
[R1](tests/evals/runs/smoke/clean__default@cc129a5.json) passed the 15-case smoke check.
Both scored 0.8750 Recall@3, 0.9167 MRR@3 and 1.0000 precision across 11 returned hits.
The negative returned nothing and both invalid requests returned HTTP 422.

## Earlier R1 experiments on dev

The [clean](tests/evals/runs/advisor_book/clean__default@8cc14f0.json) and [bad
OCR](tests/evals/runs/advisor_book/ocr_bad__default@8cc14f0.json) runs used the frozen defaults at
`8cc14f0`, both original BGE models and the recorded summaries. Each step below includes all
earlier changes. The intermediate runs used the same API fixtures with only the 120 dev queries.
The last rows use the dev portion of the full runs. Before freezing, the same cut measured .7909
on clean and .7793 on bad OCR. Reindexing can change ranks, including ties broken by generated
IDs. The “Refitted cut” rows show the earlier cut that failed the synthetic negative check.

Each corpus has 112 positive queries and eight negatives. Latency covers positive queries, in
milliseconds. The extended rows rescore the same responses with the decision-model experiment’s
`qrels_extended/dev.tsv`. The extended file adds 44 grade 1 pairs.

### Original judgments

| Step | Corpus | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Recorded baseline | clean | 0.6951 | 0.7056 | 0.7235 | 22 | 0.6809 | 8/8 | 1722 | 2020 |
| Recorded baseline | ocr_bad | 0.6746 | 0.6754 | 0.7108 | 28 | 0.6644 | 8/8 | 1735 | 2094 |
| Name transpositions | clean | 0.7035 | 0.7145 | 0.7402 | 21 | 0.6909 | 8/8 | 1698 | 1992 |
| Name transpositions | ocr_bad | 0.6858 | 0.6932 | 0.7255 | 25 | 0.6778 | 8/8 | 1692 | 1992 |
| Field-weighted BM25 | clean | 0.7425 | 0.7461 | 0.7754 | 18 | 0.6935 | 8/8 | 1790 | 2096 |
| Field-weighted BM25 | ocr_bad | 0.7469 | 0.7300 | 0.7793 | 21 | 0.7028 | 8/8 | 1882 | 2482 |
| BGE on 15 candidates | clean | 0.7575 | 0.7550 | 0.7870 | 17 | 0.6804 | 8/8 | 1373 | 2138 |
| BGE on 15 candidates | ocr_bad | 0.7546 | 0.7479 | 0.7972 | 19 | 0.6927 | 8/8 | 1384 | 2156 |
| Refitted cut | clean | 0.7892 | 0.7785 | 0.8105 | 13 | 0.6948 | 8/8 | 1377 | 2145 |
| Refitted cut | ocr_bad | 0.7785 | 0.7647 | 0.8153 | 16 | 0.6901 | 8/8 | 1391 | 2181 |

Paired two-sided t-tests on per-query nDCG against the recorded `17c8bbb` baseline gave p =
5.43e-05 on clean and p = 1.83e-05 on bad OCR.

### Extended judgments

| Step | Corpus | nDCG@10 | R@3 | R@10 | Failed | Precision | Correct empty | p50 | p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Recorded baseline | clean | 0.6875 | 0.7056 | 0.7235 | 22 | 0.6856 | 8/8 | 1722 | 2020 |
| Recorded baseline | ocr_bad | 0.6687 | 0.6754 | 0.7108 | 28 | 0.6675 | 8/8 | 1735 | 2094 |
| Name transpositions | clean | 0.6954 | 0.7145 | 0.7402 | 21 | 0.6931 | 8/8 | 1698 | 1992 |
| Name transpositions | ocr_bad | 0.6793 | 0.6932 | 0.7255 | 25 | 0.6830 | 8/8 | 1692 | 1992 |
| Field-weighted BM25 | clean | 0.7343 | 0.7461 | 0.7754 | 18 | 0.6955 | 8/8 | 1790 | 2096 |
| Field-weighted BM25 | ocr_bad | 0.7384 | 0.7300 | 0.7793 | 21 | 0.7038 | 8/8 | 1882 | 2482 |
| BGE on 15 candidates | clean | 0.7499 | 0.7550 | 0.7870 | 17 | 0.6835 | 8/8 | 1373 | 2138 |
| BGE on 15 candidates | ocr_bad | 0.7471 | 0.7479 | 0.7972 | 19 | 0.6937 | 8/8 | 1384 | 2156 |
| Refitted cut | clean | 0.7817 | 0.7785 | 0.8105 | 13 | 0.6977 | 8/8 | 1377 | 2145 |
| Refitted cut | ocr_bad | 0.7707 | 0.7647 | 0.8153 | 16 | 0.6911 | 8/8 | 1391 | 2181 |

Paired two-sided t-tests on per-query nDCG against the recorded `17c8bbb` baseline gave p =
5.02e-05 on clean and p = 2.02e-05 on bad OCR.

These comparisons are descriptive because dev guided the choices.
Using MiniLM to reduce 30 documents to ten for BGE lost quality on
bad OCR compared with BM25 on ten. With 100 chunks per retriever, it reached .7580 on clean and
.7310 on bad OCR, where one negative also returned a document. Scoring 15 candidates individually
with BGE avoids padding every passage to the length of the longest one. No paid API calls were
made.

## Historical test results before R1

The [harness](tests/evals/README.md) ran the API at `17c8bbb` on 13 December 2026 with
local `bge-small-en-v1.5`, local `bge-reranker-base` and recorded Claude Haiku 5.5 summaries.
All 940 search requests succeeded across the four runs, with no reranker timeouts.
[Full report and runs](tests/evals/runs/advisor_book/REPORT.md).

| Corpus / diagnostic | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | Correct empty | p50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 0.573 | 0.638 | 0.683 | 0.738 | 0.671 | 0.741 | 26/108 | 7/7 | 1601 |
| ocr_mild | 0.556 | 0.626 | 0.668 | 0.725 | 0.659 | 0.711 | 28/108 | 7/7 | 1626 |
| ocr_bad | 0.593 | 0.652 | 0.685 | 0.755 | 0.685 | 0.735 | 25/108 | 7/7 | 1673 |
| clean · `no_reranker` | 0.537 | 0.663 | 0.805 | 0.731 | 0.719 | 0.205 | 24/108 | 0/7 | 14 |

A **failure** means no wanted (grade 2) record in the first three hits. Recall averages the fraction
of wanted records found per positive query. MRR uses the first such hit. nDCG gives
grade 2 a gain of 3 and grade 1 (related) a gain of 1. Precision averages the share of grade 1 or 2
hits over nonempty positive results. We score in API order. Correct empty counts negatives
separately. The median latency covers warm positive requests on an Apple M3 Pro.

### Clean test results by level and type

The last three columns show `ocr_bad` minus clean, so a negative number means a drop.
Level 3 changes extraction across both levels. The negative row shows latency for the
seven queries that should return nothing.

| Level or type | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | Correct empty | p50 ms | ΔR@3 | ΔR@10 | ΔnDCG |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **L1** | 0.618 | 0.690 | 0.719 | 0.759 | 0.703 | 0.666 | 12/56 | 7/7 | 1523 | +0.002 | +0.002 | +0.005 |
| **L2** | 0.526 | 0.582 | 0.643 | 0.716 | 0.636 | 0.827 | 14/52 | — | 1831 | +0.028 | +0.003 | +0.024 |
| exact_name | 1.000 | 1.000 | 1.000 | 1.000 | 0.967 | 0.353 | 0/4 | — | 1770 | 0 | 0 | +0.005 |
| partial | 1.000 | 1.000 | 1.000 | 1.000 | 0.970 | 0.557 | 0/7 | — | 1556 | 0 | 0 | +0.005 |
| typo | 0.875 | 0.875 | 0.875 | 0.875 | 0.866 | 0.295 | 1/8 | — | 1579 | 0 | 0 | -0.005 |
| email_domain | 0.700 | 0.800 | 0.800 | 0.800 | 0.776 | 1.000 | 1/5 | — | 1815 | 0 | 0 | 0 |
| description | 0.800 | 1.000 | 1.000 | 0.900 | 0.802 | 0.867 | 0/5 | — | 1399 | 0 | 0 | +0.024 |
| semantic | 0.329 | 0.373 | 0.385 | 0.594 | 0.417 | 0.919 | 6/16 | — | 1605 | +0.052 | +0.052 | +0.057 |
| multilingual | 0.114 | 0.144 | 0.144 | 0.267 | 0.188 | 0.829 | 11/15 | — | 1515 | +0.008 | +0.008 | +0.007 |
| document_type | 0.234 | 0.487 | 0.823 | 0.929 | 0.825 | 0.935 | 0/7 | — | 1347 | 0 | 0 | 0 |
| scoped | 0.875 | 0.875 | 0.875 | 0.875 | 0.853 | 0.567 | 1/8 | — | 1498 | 0 | 0 | 0 |
| ambiguous | 0.133 | 0.369 | 0.583 | 0.625 | 0.674 | 0.800 | 1/4 | — | 1469 | +0.023 | +0.023 | +0.048 |
| identifier | 0.611 | 0.611 | 0.611 | 0.667 | 0.604 | 1.000 | 3/9 | — | 1848 | 0 | 0 | 0 |
| near_duplicate | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.344 | 0/3 | — | 1647 | 0 | 0 | 0 |
| long | 0.773 | 0.864 | 0.955 | 0.886 | 0.838 | 0.836 | 1/11 | — | 1548 | +0.045 | -0.045 | +0.040 |
| table | 0.549 | 0.646 | 0.715 | 0.833 | 0.753 | 0.833 | 1/6 | — | 1901 | 0 | -0.049 | -0.038 |
| negative | — | — | — | — | — | — | — | 7/7 | 1619 | — | — | — |

### Dev results

| Corpus / diagnostic | Recall@1 | Recall@3 | Recall@10 | MRR@10 | nDCG@10 | Precision | Failed | Correct empty | p50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 0.630 | 0.706 | 0.723 | 0.791 | 0.695 | 0.681 | 22/112 | 8/8 | 1722 |
| ocr_mild | 0.634 | 0.700 | 0.729 | 0.791 | 0.698 | 0.688 | 23/112 | 8/8 | 1663 |
| ocr_bad | 0.593 | 0.675 | 0.711 | 0.741 | 0.675 | 0.664 | 28/112 | 8/8 | 1735 |
| clean · `no_reranker` | 0.472 | 0.627 | 0.767 | 0.659 | 0.648 | 0.213 | 31/112 | 0/8 | 14 |

## What failed before R1 and why

On clean, **82 of 108** positive test queries found a wanted record in the first three.
Of the 26 failures, 18 returned nothing, seven returned only related or irrelevant hits
and one ranked the answer fourth. [Twenty cases](tests/evals/runs/advisor_book/REPORT.md#twenty-test-failures)
show the requested records, hits and likely causes.

- **People and documents.** All 11 exact and partial name queries put the client first.
  The extra paperwork hurts precision. For `lisa küster`, only one of eight hits counts.
  For Léa’s notice period, her tax certificate, loan schedule and profile pushed the
  contract to fourth.
- **Language and meaning.** Eleven of 15 multilingual and six of 16 semantic queries
  failed. Client search compares spelling, so `Patenkinder` missed “godchildren”.
  For `proof of income`, the first result was a related income voucher. Neither clean
  run found any of the seven wanted payslips.
- **Reranking.** On clean, turning on the reranker and its cutoff moved eight positives
  into the top three and ten out. It raised precision from 0.205 to 0.741 and rejected
  all seven negatives. Recall@10 fell from 0.805 to 0.683 and median latency rose from 14 to
  1,601 ms. Of 25 complete misses, 14 had a wanted hit in the diagnostic top ten.
  Pugh’s university reserve ranked second there. Even its best passage scored 0.023
  on replay for the child’s education query, below the 0.03 floor.

## What noise cost before R1

Mild OCR replaces 97 PDF extracts. Bad OCR uses poorer scans and a column-wise
parse of 53 Office files. The 80 short records and all profiles stay fixed.

**Test quality did not fall consistently.** Mild OCR lost three top-three answers and
gained one. Bad OCR lost two (jewellery cover and the employer stock restriction) and
gained three (loans, home office permission and Léa’s notice period). On dev, bad OCR
increased failures from 22 to 28.

From clean to bad, Recall@10 fell most for table queries (−0.049) and long documents (−0.045).
The earrings and the ban on Geekol purchases survive in the bad text. Even the unchanged
lease for `rent 1640` lost to a card ending in 1640 on mild. Extraction affects competing
records, chunk boundaries and recorded summaries. Fresh ingests can also break ties
differently. These runs cannot isolate recognition errors.

### What the summaries do for noisy text

Each cell shows **nDCG@10 / Recall@10 / failed** for the same 108 positive test queries.
The p-values compare clean and bad OCR on nDCG@10 with the harness’s paired t-test.

| Pipeline | Clean | Bad OCR | p |
|---|---:|---:|---:|
| Without summaries | 0.620 / 0.614 / 34 | 0.624 / 0.618 / 33 | 0.729 |
| With summaries | 0.671 / 0.683 / 26 | 0.685 / 0.685 / 25 | 0.279 |

**Summaries helped both versions.** They added 0.051 nDCG on clean (p = 0.027) and
0.061 on bad OCR (p = 0.013). The extra gain on noisy text was 0.010 (paired p = 0.574).
Even without summaries, bad OCR held up. These runs give little support to the idea
that summaries explain why.

In [six recovered searches for noisy records](tests/evals/runs/advisor_book/REPORT.md#checking-the-recovered-queries),
no summary restored a missing query word from the clean text. Several supplied English
terms or context from another chunk. One reconnected a rent amount to its label.
See the [paired comparisons by level and type](tests/evals/runs/advisor_book/REPORT.md#summary-comparison).

## Limits

This is one synthetic book of fictional people, LLM-written and rendered documents,
and [adapted Sinabis statements](tests/evals/datasets/advisor_book/sources/ATTRIBUTION.md)
under CC BY 4.0. English accounts for 196 of 230 documents. Only two households have
twelve monthly statements. The `near_duplicate` result is anecdotal on test (three
queries, all successful). Seven of 13 failed on clean dev. Only macOS Vision read the
simulated scans.

**The review pool favours the default pipeline.** Astra’s pool included default hits.
On positive test queries, 736 of 1,048 hits without reranking fell outside that pool,
compared with 2 of 267 on clean with reranking. Fable omitted these pairs and Astra
never graded them. All score zero, so the precision gap may be overstated.

## History

The [synthetic_v1 report](tests/evals/runs/synthetic_v1/REPORT.md) covers five separate
books and 276 queries. These are the published 11 December 2026 results before and after
three fixes. They introduced a two-level reranker cutoff, made client matching accent
insensitive with a stable order, and put a named client before their own documents.
The first three books informed the fixes. The other two were held out.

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
