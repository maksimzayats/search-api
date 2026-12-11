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
the controller and real-model tests. Fixed summaries make indexing repeatable without an
Anthropic key. Two payment documents have no summary. Each query calls `GET /search?q=...&limit=3`
with the real embedding model, full-text and trigram search, vector search, fusion, and reranker.

## Measured on 11 December 2026

| Measure | Result | Cases |
| --- | ---: | --- |
| Recall@3 | 0.8750 | 12 queries with relevant records |
| MRR@3 | 0.9167 | Same 12 queries |
| Correct empty result | 1/1 | Unrelated query |
| HTTP 422 | 2/2 | Empty and whitespace-only input |

Recall averages the fraction of labelled records returned for each positive query. MRR averages
the reciprocal rank of its first relevant hit. A miss scores zero. The London bill ranked first
for `address proof`, but the Madrid bill was missing. The ambiguous query
`investment income payments` missed both the dividend statement and the payout notice.
The Spanish query naming Iberdrola found the Madrid bill.

Warm request latency on an Apple M1 Pro was **329.4 ms p50** and **457.2 ms p95**. The timer
covers each in-process HTTP request after model warmup and ingestion. It excludes the two HTTP
422 responses. Each of the 13 valid queries ran once. With this sample size, the nearest-rank
p95 is the slowest request. A second run produced the same ranking metrics.

## Add a case

Add a row to [queries.json](tests/integration/delivery/evals/queries.json). Give it a case name,
the exact query, all relevant record labels, and the expected HTTP status. Labels come from
[corpus.json](tests/integration/delivery/evals/corpus.json). Use an empty label list for a
no-match or invalid query. For a required product example, set `require_hit` to `true` so
the command fails if all relevant records disappear. Each run prints the ranked labels,
status, and latency for every query.
