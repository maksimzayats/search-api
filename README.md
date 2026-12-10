# Search API

A small REST API that lets a wealth advisor search across clients and their documents. The
task is in [TASK.md](TASK.md). Both of its examples work:

- `NevisWealth` returns the client with the email `john.doe@neviswealth.com`.
- `address proof` returns a document that says "utility bill" and never says "address proof".

Stack: Python 3.14, FastAPI, PostgreSQL 18 with pgvector and pg_trgm, two local models through
fastembed (CPU), and Claude through the Anthropic API for the document summaries.

## Quick start

You need Docker and an Anthropic API key. Without the key the API still runs, but documents
get no summary, and then `address proof` does not find the utility bill (see Known limits).

```sh
cp .env.example .env        # then set ANTHROPIC_API_KEY=sk-ant-...
docker compose up --build --wait
```

The first start downloads the two local models (about 1.2 GB), so it takes a few minutes.
`--wait` returns when the API is ready. Swagger UI: <http://127.0.0.1:8000/docs>.

```sh
# 1. Create a client.
curl -s -X POST http://127.0.0.1:8000/clients -H 'content-type: application/json' \
  -d '{"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}'
# 201 {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com",
#      "description": null, "social_links": [], "id": "c4666245-..."}

# 2. Add a document to the client (use the id from step 1).
curl -s -X POST http://127.0.0.1:8000/clients/<client id>/documents \
  -H 'content-type: application/json' \
  -d '{"title": "Scan 2026-11-03", "content": "Attached is the latest utility bill from Iberdrola for the flat at Calle de Serrano 41, Madrid. Electricity for October 2026, 96.15 EUR."}'
# 201 {"title": "Scan 2026-11-03", "content": "Attached is ...", "id": "9e401a7d-...",
#      "client_id": "c4666245-...", "created_at": "2026-12-10T11:43:01.038348Z",
#      "summary": "This is a utility bill from Iberdrola ... The advisor can use it as proof
#                  of the client's residential address ..."}

# 3. Search.
curl -s 'http://127.0.0.1:8000/search?q=NevisWealth'
# [{"type": "client", "score": 1.0, "client": {...John Doe...}, "document": null}]

curl -s 'http://127.0.0.1:8000/search?q=address%20proof'
# [{"type": "document", "score": 0.48658917337674784, "client": {...John Doe, the owner...},
#   "document": {"id": "9e401a7d-...", "title": "Scan 2026-11-03", "summary": "This is ...",
#                "snippet": "Attached is the latest utility bill from Iberdrola ...",
#                "created_at": "2026-12-10T11:43:01.038348Z"}}]

curl -s 'http://127.0.0.1:8000/search?q=xyzzy%20qwerty'
# []
```

To stop: `docker compose down`. The data and the models stay in Docker volumes.

## API

| Method and path | What it does | Status codes |
|---|---|---|
| `POST /clients` | Create a client | 201, 409 email already used (in any letter case), 422 |
| `POST /clients/{id}/documents` | Add a document; Claude writes its `summary` | 201, 404 no such client, 422 |
| `GET /search?q=...` | Search clients and documents | 200, 422 |

The request and response bodies are the ones from TASK.md. `Document` has one more field,
`summary`. `GET /search` returns one JSON array, best match first, with at most 10 clients
and 10 documents. Every hit has the same four fields:

| Field | Meaning |
|---|---|
| `type` | `client` or `document` |
| `score` | Relevance from 0 to 1. Clients and documents are scored in different ways, so compare scores within one type |
| `client` | The matched client, or the owner of the matched document |
| `document` | `id`, `title`, `summary`, `created_at`, and a `snippet` of the part that matched best. Null for a client hit |

## How it works

**Adding a document.** Claude writes one or two sentences: what the document is and what an
advisor can use it for, for example "usable as proof of address". The text is split into
chunks of about 1200 characters. A local model (`bge-small-en-v1.5`) embeds "title + summary +
chunk" for every chunk. Postgres stores the document and its chunks.

**Searching.**

1. **Clients:** pg_trgm `word_similarity` between the query and the name, the email, and the
   description. `NevisWealth` matches `john.doe@neviswealth.com` at 1.0, and the typo
   `NevisWelth` at 0.64. Clients under 0.5 are not a match.
2. **Documents, two retrievers:** Postgres full-text search finds chunks by their words, and
   pgvector finds chunks by their meaning.
3. **Fusion:** reciprocal rank fusion merges the two lists by rank, and the best chunk of each
   document goes on.
4. **Reranking:** a local cross-encoder (`bge-reranker-base`) reads the query together with
   "title + summary + chunk" of the top 10 documents and scores each pair. Documents under
   0.1 are dropped, so a nonsense query returns `[]`.

The summary is what connects "address proof" to a utility bill. The bill does not say "proof
of address", but its summary does, and both local models read the summary.

## Design choices

- **Meaning is added once, when a document arrives.** A search needs no LLM call, so it costs
  nothing per query and gives the same answer every time.
- **Two retrievers, then a reranker.** Full-text search finds exact words such as names and
  numbers. Vector search finds meaning. The reranker is slower but more accurate than both,
  so it reads only their top 10 and makes the final cut.
- **Trigram search for clients, not embeddings.** Names and emails carry little meaning, but
  they have typos and parts, such as "NevisWealth" inside an email.
- **One database.** Postgres holds the data, the full-text index, the vectors, and the
  trigram search. There is no second system to run and keep in sync.
- **Tests use a real Postgres** and replace only Claude and the two models with fakes.

## Known limits

- **Without an API key there are no summaries, and "address proof" does not find the utility
  bill.** In the tests, the reranker gives that pair 0.001 without the summary and 0.36 with
  it.
- Client search scores every client (no index). That is fine for one advisor's clients, not
  for millions of rows.
- The models are English-only, and the reranker runs on the CPU: a search takes a few seconds.
- No authentication, no update or delete routes, no pagination.

## Code

```text
src/search_api/
  __main__.py      builds the app
  container.py     dependency injection: every component, registered by hand
  settings.py      three environment variables
  api.py           the three routes
  schemas.py       request and response bodies
  documents.py     adding a document: summary, chunks, embeddings
  chunking.py      splits a text into chunks
  search.py        the search steps above
  repositories.py  all SQL
  database.py      the three tables and the connection pool
  summarizer.py    Claude
  embedder.py      the embedding model
  reranker.py      the cross-encoder
migrations/        Alembic: one migration creates the tables
tests/             pytest, on a Postgres testcontainer
```

```sh
uv sync
uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests
uv run pytest -m slow                      # the TASK.md examples with the real models
docker compose up -d postgres migrate      # database only, then:
uv run python -m search_api                # the API from the checkout
```
