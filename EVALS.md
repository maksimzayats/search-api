# Search quality

Run from the checkout with Docker running. The first run downloads about 1.2 GB of model weights.

```sh
uv run pytest -m slow -s -q tests/integration/delivery/evals
```

If Docker Desktop uses a per-user socket, set `DOCKER_HOST` to the active Docker endpoint first.

```sh
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
```

The eval indexes three clients and seven documents through the public POST endpoints in a fresh
Postgres database. The records come from the project examples in the [README](README.md) and
the controller and real-model tests. Each query calls `GET /search?q=...&limit=3`
with the real embedding model, full-text and trigram search, vector search, fusion, and reranker.

Only the summaries are not live. They are hand-written in the style of the summary prompt and
replayed from [corpus.json](tests/integration/delivery/evals/corpus.json), so the run is
repeatable and needs no Anthropic key. Two payment documents have no summary, like documents
stored without a key. The corpus is small: the numbers show that the pipeline works end to end
and where it fails, not how it behaves on a large book of clients.

## Measured on 11 December 2026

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

## Add a case

Add a row to [queries.json](tests/integration/delivery/evals/queries.json). Give it a case name,
the exact query, all relevant record labels, and the expected HTTP status. Labels come from
[corpus.json](tests/integration/delivery/evals/corpus.json). Use an empty label list for a
no-match or invalid query. For a required product example, set `require_hit` to `true` so
the command fails if all relevant records disappear. Each run prints the ranked labels,
status, and latency for every query.
