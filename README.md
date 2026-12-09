# Search API

Search across advisor clients and their documents. The task is in [TASK.md](TASK.md).

Current state: clients and documents are stored in Postgres. When a document is added, the API
splits it into chunks, asks Claude for a short summary, and stores an embedding per chunk. Search
always returns `[]` (stub) for now.

## Run

With Docker, everything at once (Postgres, migrations, API):

```sh
docker compose up --build
```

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
never logged. Other settings: `SEARCH_API_SUMMARY_MODEL`, `SEARCH_API_SUMMARY_TIMEOUT_SECONDS`,
`SEARCH_API_SUMMARY_MAX_RETRIES`.

**Embedding model.** The model downloads (about 130 MB) on the first document and loads once per
app process. In compose it lives in the `model-cache` volume, so it downloads only once. Outside
Docker, set `SEARCH_API_FASTEMBED_CACHE_DIR` to keep it in a fixed folder.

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
uv run pytest -m slow  # tests with the real embedding model, skipped by default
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
    gateways/              ports to external capabilities, for example search
    infrastructure/<tech>/ implementations of the ports (postgres, stub)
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
  fastembed model) uses `container.add_context_manager(..., provides=...)`; classes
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
    gateway = FakeSearchGateway(results=[...], received_texts=[])
    container.add_instance(gateway, provides=SearchGateway)

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "NevisWealth"})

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
