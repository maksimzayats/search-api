# Search API

Search across advisor clients and their documents. The task is in [TASK.md](TASK.md).

Current state: clients and documents are stored in Postgres. When a document is added, the API
splits it into chunks, asks Claude for a short summary, and stores an embedding per chunk.
`GET /search` finds clients by name, email, or description (typos allowed) and documents by
content or meaning, and reranks the documents with a local cross-encoder.

## Run

With Docker, everything at once (Postgres, migrations, API):

```sh
docker compose up --build --wait
```

`--wait` returns when the API is ready. At startup the API loads two local models (an embedding
model and a reranker). The first start downloads them (about 1.2 GB), so it takes a few
minutes; later starts take about 10 seconds. Watch it with `docker compose logs -f api`.

Then open Swagger at <http://127.0.0.1:8000/docs>. Try it:

```sh
curl -X POST http://127.0.0.1:8000/clients -H 'content-type: application/json' \
  -d '{"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}'
```

Add a document to the client (use the `id` from the response above):

```sh
curl -X POST http://127.0.0.1:8000/clients/<client id>/documents -H 'content-type: application/json' \
  -d '{"title": "Utility bill, March 2026", "content": "Electricity bill for 12 Baker Street, London."}'
```

`compose.yaml` starts three services: `postgres` (`pgvector/pgvector:pg18`, published on
127.0.0.1:5433), `migrate` (runs `alembic upgrade head` once, then exits), and `api`.

Without the API container (Postgres from compose, API from your checkout):

```sh
docker compose up -d postgres migrate
uv run python -m search_api
```

The API reads `SEARCH_API_POSTGRES_URL`; the default points at the compose Postgres on port 5433.

## Endpoints

| Method and path | What it does | Codes |
|---|---|---|
| `POST /clients` | Create a client | 201 (with `Location`), 409 email taken, 422 |
| `GET /clients/{id}` | Read a client | 200, 404 |
| `POST /clients/{id}/documents` | Add a document; Claude writes its `summary` | 201 (with `Location`), 404 client, 422 |
| `GET /clients/{id}/documents/{document_id}` | Read a document with its summary | 200, 404 |
| `GET /search?q=...&limit=10` | Search clients and documents | 200, 422 |

422 means the request does not match the schema (for example a bad email, an empty `q`, or a
malformed ID). Swagger at `/docs` shows every field with a description and an example.

## Document ingest

`POST /clients/{id}/documents` does this:

1. Checks that the client exists (404 if not).
2. Splits the text into chunks of about 1200 characters, at paragraph and then sentence
   borders, with up to 200 characters of overlap (`ChunkingService`).
3. Asks Claude (`claude-haiku-5-5` by default) for 1-2 sentences: what the document is and what
   an advisor uses it for, for example "usable as proof of address" (`SummaryGateway`).
4. Embeds "title + summary + chunk" for every chunk with the local model
   `BAAI/bge-small-en-v1.5` (fastembed, 384 dimensions, CPU) (`EmbeddingGateway`).
5. Stores the document (with `summary`) and its chunks (`document_chunks`: text, generated
   `tsvector` with a GIN index, `vector(384)` with an HNSW cosine index).

The LLM and the embedding model run outside database transactions.

**Summary key.** Copy `.env.example` to `.env` (git and Docker ignore `.env`) and set your
Anthropic API key. `.env.example` lists every setting with its default:

```sh
cp .env.example .env
# then edit: ANTHROPIC_API_KEY=sk-ant-...
```

`docker compose` and `uv run python -m search_api` both read it. Without a key, or if the
Anthropic API call fails, the document is still stored and its `summary` is `null`. The key is
never logged. Other settings: `SEARCH_API_SUMMARY_MODEL`, `SEARCH_API_ANTHROPIC_TIMEOUT_SECONDS`,
`SEARCH_API_ANTHROPIC_MAX_RETRIES`.

**Embedding model.** The model downloads (about 130 MB) on the first start and loads once, when
the app starts (`WarmUpModelsUseCase`), so no request waits for it. In compose it lives in the `model-cache` volume, so it downloads only once. Outside
Docker, set `SEARCH_API_FASTEMBED_CACHE_DIR` to keep it in a fixed folder.

## Search

`GET /search?q=...&limit=10` returns one JSON array, sorted by `score` (0 to 1). No match: `[]`.

```sh
curl 'http://127.0.0.1:8000/search?q=NevisWealth'
curl 'http://127.0.0.1:8000/search?q=address%20proof'
```

Each hit has `type` (`client` or `document`), `score`, `matched_by` (the retrievers that found
it), `matched_field` (`name`, `email`, or `description` for clients; null for documents),
`client` (the matched client, or the owner of the document), and `document` (`id`, `title`,
`created_at`, `summary`, `snippet`; null for clients).

How it works (`SearchUseCase`):

1. **Clients:** pg_trgm `word_similarity` between the query and the name, the email, and the
   description. The best field wins. "NevisWealth" matches `john.doe@neviswealth.com` at 1.0,
   the typo "NevisWelth" at 0.64. Clients below `min_client_score` (0.5) are left out.
2. **Documents, retrieval:** two lists of the top 20 chunks: Postgres full-text search on the
   chunk text (query words OR-ed) and pgvector cosine similarity of the query embedding to the
   chunk embeddings (which include the title and the summary).
3. **Fusion:** reciprocal rank fusion (k=60) per document, so a document that both lists find
   ranks higher. Each document keeps its best chunk. The top 10 documents are the candidates
   (`RankFusionService`).
4. **Reranking:** the local cross-encoder `BAAI/bge-reranker-base` (fastembed, CPU) scores
   (query, title + summary + best chunk). The score is sigmoid(logit). Documents below
   `min_rerank_score` (0.1) are dropped, so a nonsense query returns `[]`. The summary is what
   makes "address proof" find a utility bill: the bill's text does not say "proof of address",
   but its summary does.
5. Clients and documents are merged, sorted by score, and cut at `limit` (at most 50).

If the reranker does not answer within `SEARCH_API_RERANKER_TIMEOUT_SECONDS` (15 s), documents
keep the RRF order and score (normalized to 0..1), and nothing is dropped. If the reranker model
fails to load, the app loads `SEARCH_API_RERANKER_FALLBACK_MODEL`
(`BAAI/bge-reranker-v2-m3-int8`). The reranker downloads (about 1 GB) on the first start and
loads when the app starts. In compose it lives in the `model-cache` volume too.

The reranker runs on the CPU. It scores 10 candidates of full chunk size in about 2-3 s on an
Apple M-series CPU, and slower in Docker (6 s on a busy machine), so the timeout is 15 s.
Smaller fastembed rerankers (`jinaai/jina-reranker-v1-turbo-en`,
`Xenova/ms-marco-MiniLM-L-12-v2`) are 4-5 times faster, but on our test documents they scored
nonsense queries almost as high as real matches, so they cannot filter with one threshold.

`SearchSettings` (`SEARCH_API_SEARCH_*`) switches each retriever and the reranker on or off and
holds the thresholds, so evals can compare variants. `.env.example` lists every setting.

Known limits: client search scores every client (no trigram index); full-text search covers the
chunk text only, not the title or the summary; at most 10 documents per search.

## Database migrations

Alembic lives in `alembic.ini` and `migrations/`. After you change an ORM model:

```sh
uv run alembic revision --autogenerate -m "describe the change"  # review the file by hand
uv run alembic upgrade head
uv run alembic check   # fails if the models and the migrations differ
```

## Checks

Tests need a running Docker: they start one Postgres testcontainer per test session.

```sh
uv run pytest          # tests, including the role check (see below)
uv run pytest -m slow  # tests with the real local models, skipped by default (about 1.2 GB)
uv run ruff check .    # style
uv run mypy src tests  # types
```

## Structure

Every class inherits exactly one **role** from `src/search_api/foundation/`, and its name ends
with that role's name: `CreateClientUseCase(UseCase)`, `ClientsController(Controller)`,
`PostgresClientRepository(ClientRepository)`. `tests/architecture/test_roles.py` enforces this rule.

```text
src/search_api/
  foundation/              role base classes: UseCase, Controller, Repository, Gateway, ...
  core/<scope>/            business code, no FastAPI
    use_cases/             one action per class, with its Command or Query
    repositories/          storage ports (abstract)
    gateways/              ports to external capabilities, for example the reranker
    services/              logic reused by use cases or tested on its own (RankFusionService)
    infrastructure/<tech>/ implementations of the ports (postgres, anthropic, fastembed)
    field_types.py         one PEP 695 type alias per field (see below)
    entities/ dtos/ enums/ exceptions/
  delivery/fastapi/        controllers, schemas, and the app factory
  ioc/container.py         diwire container: binds each port to its implementation
migrations/                Alembic migrations
```

Only `*/infrastructure/postgres/` and `migrations/` import SQLAlchemy. ORM classes there use the
`Model` role (`ClientModel`) and are not entities: repositories map rows to entities and back.

Request flow: controller -> use case -> port (repository or gateway) -> implementation.

## Dependency injection

[diwire](https://pypi.org/project/diwire/) builds every object. Classes declare their
dependencies as `Injected[...]` dataclass fields. Rules (`tests/architecture/test_dependency_injection.py`):

- `ioc/container.py` registers every component with `container.add(...)`. A resource that must
  be closed or that loads slowly on first use (the Postgres engine, the Anthropic client, the
  fastembed embedding model and reranker) is a `Resource` class (`AnthropicClientResource`), registered
  with `container.add_context_manager(..., provides=...)`; classes
  inject it as `AsyncProvider[T]` and await it on first use. No auto-registration: an
  unregistered class fails to resolve.
- Settings classes (pydantic-settings) use `container.add(SettingsClass, dependencies={})`.
- If an object needs more than a constructor (for example the FastAPI app), a `Factory` class
  builds it. Register the factory, inject it, and call `create()` explicitly.
- Only the composition root `search_api/__main__.py` calls `container.resolve` and, in the app
  lifespan at shutdown, `container.aclose()`, which closes these resources.

## Tests

Repository and HTTP tests run on a real Postgres: one `pgvector/pgvector:pg18` testcontainer
per test session, migrated once with Alembic, with all tables emptied before each test. Fakes
replace only gateways (external systems).

HTTP tests use fixtures from `tests/conftest.py`: `container` (a fresh app container on the test
database), `api_client_factory`, and `transaction_factory` (to arrange and check stored data
with the real repositories). Register fakes on the container first, open the API client around the
act line only, and assert after the block:

```python
async def test_search(self, container: Container, api_client_factory: ApiClientFactory) -> None:
    container.add_instance(FakeEmbeddingGateway(query_embedding=...), provides=EmbeddingGateway)
    container.add_instance(FakeRerankerGateway(scores_by_title={...}), provides=RerankerGateway)

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
```

Tests are `async def` and run with the anyio pytest plugin in auto mode (no marker per test).
`api_client_factory.create()` runs the app lifespan (asgi-lifespan) and calls the app in process
through `httpx2.ASGITransport`. Fakes live in the test file that uses them. `tests/architecture/test_test_style.py` enforces
the pattern.

## Field types

Entities, DTOs, commands, and HTTP schemas do not use plain `str` or `list[str]`. Each field
uses a type alias from `core/<scope>/field_types.py`:

```python
type FirstName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    Field(description="First name of the client.", examples=["John"]),
]
```

Pydantic validates the value at the HTTP edge (a bad value gives 422) and puts the description,
examples, and format into `/openapi.json`. `tests/architecture/test_openapi.py` fails if a schema
field or parameter has no description or example.
