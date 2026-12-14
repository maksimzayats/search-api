# Search API

A small REST API that lets a wealth advisor search across clients and their documents. It
finds clients by name, email, or description, with typos allowed, and finds documents by their
words or by their meaning. The task is in [TASK.md](TASK.md).

See [SOLUTION.md](SOLUTION.md) for the search pipeline, benchmark results and why searches run locally.

Both examples from the task work:

- `NevisWealth` returns the client with the email `john.doe@neviswealth.com`.
- `address proof` finds a utility bill even though the bill never mentions proof of address.

Stack: Python 3.14, FastAPI, PostgreSQL 18 with pgvector, pg_trgm, and unaccent, local models
through fastembed (CPU), and Claude Haiku through the Anthropic API for document summaries.

## Quick start

Use Docker Compose 2.24+ for the [optional `env_file`](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
and Docker Engine 25+ for the [health check’s `start_interval`](https://docs.docker.com/reference/dockerfile/#healthcheck).
Set an **Anthropic API key** for document summaries. At upload, the API sends the document
title and text to Claude Haiku. Searches run locally.

Copy `.env.example` to `.env`, uncomment `ANTHROPIC_API_KEY` and set it to your key.

```sh
cp -n .env.example .env
# In .env, uncomment ANTHROPIC_API_KEY and set it to your key.
docker compose up --build --wait
```

Without a key the API still runs, but documents get no summary. Meaning-based search
is weaker and `address proof` can miss the utility bill below. If you add a key later,
run `docker compose up --wait` and upload the document again to generate its summary.

`--wait` returns when the API is ready. On the first start the API downloads two local models
(about 1.1 GB), so startup can take a few minutes. Later starts reuse the cached models.
To watch startup, run `docker compose logs -f api` in another terminal.

Swagger UI: <http://127.0.0.1:8000/docs>. Every field has a description and an example.

Try the two examples from the task. The responses below are abbreviated from one
live run. Summary wording and document scores can vary between uploads.

```sh
# 1. Create a client.
curl -si -X POST http://127.0.0.1:8000/clients -H 'content-type: application/json' \
  -d '{"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}'
# HTTP/1.1 201 Created
# location: /clients/413dc259-46e3-43a9-bff0-53f839144d65
# {"id": "413dc259-...", "first_name": "John", "last_name": "Doe",
#  "email": "john.doe@neviswealth.com", "social_links": []}

# 2. Add a document to the client (use the id from step 1).
curl -s -X POST 'http://127.0.0.1:8000/clients/<client id>/documents' \
  -H 'content-type: application/json' \
  -d '{"title": "Scan 2026-11-03", "content": "Attached is the latest utility bill from Iberdrola for the flat at Calle de Serrano 41, Madrid. Electricity for October 2026, 96.15 EUR."}'
# {"id": "...", "client_id": "...", "title": "Scan 2026-11-03", "content": "...",
#  "summary": "This is an electricity bill from Iberdrola for the flat at Calle de Serrano 41,
#              Madrid, covering October 2026 with a charge of 96.15 EUR. The advisor can use it
#              as proof of the client's residential address and as evidence of recent utility payments.",
#  "created_at": "2026-12-14T19:03:11.603404Z"}

# 3. Search.
curl -s 'http://127.0.0.1:8000/search?q=NevisWealth'
# [{"type": "client", "score": 1.0, "matched_by": ["trigram"], "matched_field": "email",
#   "client": {"id": "...", "first_name": "John", "last_name": "Doe",
#              "email": "john.doe@neviswealth.com"},
#   "document": null}]

curl -s 'http://127.0.0.1:8000/search?q=address%20proof'
# [{"type": "document", "score": 0.33960956872605946, "matched_by": ["full_text", "vector"],
#   "matched_field": null,
#   "client": {...the owner of the document...},
#   "document": {"id": "...", "title": "Scan 2026-11-03", "created_at": "...", "summary": "...",
#                "snippet": "Attached is the latest utility bill from Iberdrola ..."}}]

curl -s 'http://127.0.0.1:8000/search?q=xyzzy%20qwerty'
# []
```

To stop: `docker compose down`. The data and the models stay in Docker volumes.

## API

| Method and path | What it does | Status codes |
|---|---|---|
| `POST /clients` | Create a client | 201 with `Location`, 409 email already used (any letter case), 422 |
| `GET /clients/{id}` | Read a client | 200, 404 |
| `POST /clients/{id}/documents` | Add a document. If a key is set, Claude writes its `summary` | 201 with `Location`, 404 client, 422 |
| `GET /clients/{id}/documents/{document_id}` | Read a document with its summary | 200, 404 |
| `GET /search?q=...&limit=10` | Search clients and documents | 200, 422 |

422 means that the request does not match the schema: for example a bad email, an empty or
blank `q`, blank document content, or a malformed ID. The request and response bodies of
`/clients` and `/clients/{id}/documents` are the ones from TASK.md; the document response adds
`summary`.

`GET /search` returns one JSON array, best match first, at most `limit` hits (1 to 50). Each hit
has these fields:

| Field | Meaning |
|---|---|
| `type` | `client` or `document` |
| `score` | Relevance from 0 to 1. Clients and documents use different scores (see below), so compare scores within one type |
| `matched_by` | The retrievers that found the hit: `trigram`, `full_text`, `vector` |
| `matched_field` | For clients: `name`, `email`, or `description`. Null for documents |
| `client` | The matched client, or the owner of the matched document |
| `document` | `id`, `title`, `created_at`, `summary`, and a `snippet` of the best part. Null for clients |

## How it works

**Adding a document.** The API splits the text into chunks of about 1200 characters, at
paragraph and sentence borders, with a small overlap. It asks Claude (`claude-haiku-5-5`) for one
or two sentences: what the document is and what an advisor can use it for, for example "usable
as proof of address". Then it embeds "title + summary + chunk" for every chunk with the local
model [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT)
and stores the document and its chunks in Postgres. E5 uses the prefix `passage: ` for
chunks and `query: ` for searches in every language.

**Upgrading from BGE.** Re-ingest documents into a fresh index before switching traffic.
Both models use 384 dimensions, so the schema stays the same. The coordinates have different
meanings. Vector search skips chunks marked with a different model, while full-text search
still includes them. Rebuilding the HNSW index alone cannot regenerate embeddings.
If your `.env` pins R1 models or thresholds, update those entries from `.env.example`.

**Searching.**

1. **Clients:** pg_trgm `word_similarity` between the query and the name, the email, and the
   description. The best field wins. `NevisWealth` matches `john.doe@neviswealth.com` at 1.0,
   and the typo `NevisWelth` at 0.64. Clients under 0.5 are left out. Accents are ignored:
   `jurgen bottcher` finds Jürgen Böttcher. Equal scores have a fixed order: a match in the
   name comes first, then a match in the email, then the lower ID. A single adjacent letter
   swap in a given name of four or more letters scores at least 0.8 with an exact surname.
2. **Document retrieval.** Postgres ranks chunks using BM25 over the title, summary, body
   and owner profile. Title occurrences count twice, owner notes count a quarter and other
   fields count once. Rare terms get more weight. The length estimate counts distinct body
   lexemes. Migration `0005` stores that count on each chunk, including existing rows.
   GIN indexes find occurrences of the query terms in each field. For one term at a time,
   Postgres `ts_rank_cd` sums the position weights. BM25 counts each matching chunk once
   for document frequency. The second retriever uses pgvector cosine similarity to the
   query embedding.
3. **Fusion:** reciprocal rank fusion (k = 60) merges the two lists per document, so a document
   that both retrievers find ranks higher. The top 15 documents go on.
4. **Reranking:** the local cross-encoder `BAAI/bge-reranker-v2-m3-int8` scores each pair of query
   and "title + summary + best chunk". After at least five pairs it can stop if the last
   three and a majority of scores are below 0.02. This requires a document scoring 0.9
   or more, a client matched by name or email, or a perfect client score. The remaining
   candidates can still include relevant records. Set
   `SEARCH_API_SEARCH_RERANKER_EARLY_STOP_ENABLED=false` to score the whole list.
   The best document needs 0.045 if only vector search
   found it, 0.04 if both retrievers found it, or 0.02 for full-text search alone.
   When another document scores at least half as much, the best needs at least 0.04.
   After that, hits scoring at least 0.15 stay. Weaker hits need at least 0.02 and
   a quarter of the best score. When two or more documents reach 0.15, the required
   share drops to 5%.
5. Clients and documents are merged, sorted by score, and cut at `limit`. One exception: if
   every word of the query matches a client's name or email, that client comes before the
   client's own documents, whatever their scores.

The bill mentions electricity and a Madrid flat. Haiku’s summary adds “proof of the
client's residential address”. Full-text search, the embedding model and the reranker
all use that context.

## Design choices

- **Meaning is added once, when a document arrives, not on every search.** Claude reads each
  document once and writes what it is for. Searches then need no LLM call: they are fast, cost
  nothing per query, give the same answer every time, and work while the Anthropic API is
  down. The trade-off: results depend on how the summary is worded.
- **Hybrid retrieval.** Full-text search finds exact words such as names, numbers, and
  "utility bill". Vector search finds meaning. Reciprocal rank fusion merges the two lists by
  rank, so the two kinds of score never need to be compared.
- **A reranker as the precision filter.** The cross-encoder reads the query and the passage
  together, which is more accurate than comparing two embeddings, and its score can drop weak
  matches. The multilingual [BGE reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3)
  (Apache 2.0) runs with [INT8 ONNX weights](https://huggingface.co/onnx-community/bge-reranker-v2-m3-ONNX).
  The fallback [BGE base](https://huggingface.co/BAAI/bge-reranker-base) (MIT) uses a
  different score distribution. The default cut was calibrated for the primary model.
- **Trigram search for clients, not embeddings.** Names and emails carry little meaning for an
  embedding, but they have typos and parts ("NevisWealth" inside an email).
  `word_similarity` handles both.
- **One database.** PostgreSQL with pgvector and pg_trgm holds the data, the full-text index,
  the vectors, and the trigram search. There is no separate search engine to run and keep in
  sync.
- **Local models, loaded at startup.** Embeddings and reranking run on the CPU inside the API.
  The API loads both models before it accepts requests, so no request waits for a download.
- **It degrades instead of failing.** Without an API key, or if Claude fails, the document is
  stored with `summary: null`. If the reranker takes longer than 15 seconds, documents keep the
  fusion order. If the reranker model does not load, a fallback model loads.
- **REST.** `201 Created` with a `Location` header that you can GET, `404` for a missing
  client or document, `409` for a duplicate email, `422` for invalid input.
- **Explicit code, checked by tests.** Every class has one role (use case, repository, gateway,
  service, resource, controller, and so on) and a matching name suffix. Use cases reach storage
  and models only through ports, and a dependency injection container wires every
  implementation explicitly. Architecture tests check the layers, the import order between
  modules, flat functions, the API documentation, and the test style. Tests run on a real
  Postgres and replace only external systems (Claude and the models), never the database.

## Known limits

- Client search scores every client (no trigram index). This is fine for one advisor's book of
  clients, not for millions of rows.
- BM25 computes corpus size and average chunk length at query time. Postgres can scan the
  length index alone, but the aggregate still scales with the number of chunks.
- At most 15 documents per search, by default. Client search still relies on word similarity.
- The reranker can discard the right document when it scores a weak match like noise.
  It also accounts for most of the CPU time per search.
- No authentication, no update or delete endpoints, no pagination.

## Configuration

`.env.example` lists every setting with its default: the Anthropic key and model, the Postgres
URL, the model cache folder, the reranker, and the `SEARCH_API_SEARCH_*` switches that turn
each retriever and the reranker on or off and set the thresholds.

## Development

```sh
uv sync
uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests tools
uv run pytest -m slow    # also the tests with the real models (downloads about 1.1 GB)
```

Tests need a running Docker: they start a Postgres container. The code structure, dependency
injection, test style, and migrations are in [docs/development.md](docs/development.md). The
rules that the architecture tests enforce are in [AGENTS.md](AGENTS.md).

The advisor book tests 235 queries across 45 clients and 230 documents. On clean text,
R4 found a wanted record in the first three hits for **96 of 108** positive test
queries and returned nothing for **7 of 7** negatives on retest. Recall@10 was **0.816** on
clean text and **0.789** with bad OCR. See the
[results](EVALS.md#r4-validation), [calibration caveat](EVALS.md#r2-validation) and
[the eval guide](tests/evals/README.md)
for the benchmark and smoke commands.
