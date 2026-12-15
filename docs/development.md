# Development

How the code is organized and checked. The rules, each with its architecture test, are in
[AGENTS.md](../AGENTS.md).

👉 Before every commit, run the full check (Docker must be running):

```sh
uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests tools
```

## 🚀 Run the API from the checkout

1. Install:

   ```sh
   uv sync
   ```

2. Start only the database and run the migrations:

   ```sh
   docker compose up -d postgres migrate
   ```

3. Start the API on <http://127.0.0.1:8000>:

   ```sh
   uv run python -m search_api
   ```

## 🧪 Checks

| Command | What it runs |
|---|---|
| `uv run pytest` | All tests, including the architecture tests |
| `uv run pytest -m slow` | Tests with the real local models, skipped by default (about 1.1 GB download) |
| `uv run pytest -m eval -s -q` | The search benchmark, skipped by default (about 35 min) |
| `uv run ruff check .` | Style |
| `uv run mypy src tests tools` | Types |

Tests need a running Docker: they start one Postgres testcontainer per test session.
The benchmark is described in the [eval guide](../tests/evals/README.md) and its results in
[EVALS.md](../EVALS.md).

## 🗄 Database migrations

Alembic lives in `alembic.ini` and `migrations/`. After you change an ORM model:

1. Generate a migration, then review the file by hand:

   ```sh
   uv run alembic revision --autogenerate -m "describe the change"
   ```

2. Apply it:

   ```sh
   uv run alembic upgrade head
   ```

3. Check that the models and the migrations match (fails if they differ):

   ```sh
   uv run alembic check
   ```

## 🧱 Structure

Every class inherits exactly one **role** from `src/search_api/foundation/`, and its name ends
with that role's name: `CreateClientUseCase(UseCase)`, `ClientsController(Controller)`,
`PostgresClientRepository(ClientRepository)`. `tests/architecture/test_roles.py` enforces it.

Request flow: controller -> use case -> port (repository or gateway) -> implementation.

<details>
<summary>Folder layout</summary>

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

</details>

## 🔌 Dependency injection

[diwire](https://pypi.org/project/diwire/) builds every object. Classes declare their
dependencies as `Injected[...]` dataclass fields. No auto-registration: an unregistered class
fails to resolve. Rules (`tests/architecture/test_dependency_injection.py`):

1. `ioc/container.py` registers every component with `container.add(...)`.
2. A resource that must be closed or loads slowly (the Postgres engine, the Anthropic client,
   the fastembed embedding model and reranker) is a `Resource` class (`AnthropicClientResource`).
   Register it with `container.add_context_manager(..., provides=...)`. Classes inject it as
   `AsyncProvider[T]` and await it on first use.
3. Settings classes (pydantic-settings) use `container.add(SettingsClass, dependencies={})`.
4. If an object needs more than a constructor (for example the FastAPI app), a `Factory` class
   builds it. Register the factory, inject it, and call `create()` explicitly.
5. Only the composition root `search_api/__main__.py` calls `container.resolve` and, in the app
   lifespan at shutdown, `container.aclose()`, which closes these resources.

## ✅ Tests

Repository and HTTP tests run on a real Postgres: one `pgvector/pgvector:pg18` testcontainer
per test session, migrated once with Alembic, with all tables emptied before each test. Fakes
replace only gateways (external systems).

1. Write tests as plain pytest functions.
2. Register gateway overrides before you open the API client.
3. Put the act line inside `async with api_client_factory.create() as api_client:`, then assert after the block.

```python
async def test_invalid_query_returns_422(api_client_factory: ApiClientFactory) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": ""})

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
```

<details>
<summary>How the fixtures fit together</summary>

Unit fixtures resolve services from the app container. Integration fixtures bind that container
to the test database and supply repository ports and the transaction factory. The HTTP client
uses the same container. The container stays open until fixture teardown, so the test can check
stored rows after the HTTP request. For example, the search controller tests use a fixture that
registers the embedding and reranking gateways together.

HTTP tests use the anyio pytest plugin and call FastAPI in process through
`httpx2.ASGITransport`. Local fakes live beside their tests. The real-model suite indexes the
labelled corpus through the public endpoints. The benchmark (`-m eval`) runs 235 queries
on each of three versions of the advisor book and 276 queries across five synthetic books.
Both use the fixtures in `tests/conftest.py`.

</details>

## 🏷 Field types

Entities, DTOs, commands, and HTTP schemas do not use plain `str` or `list[str]`. Each field
uses a type alias from `core/<scope>/field_types.py`:

```python
type FirstName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=NO_NUL_PATTERN),
    Field(description="First name of the client.", examples=["John"]),
]
```

Pydantic validates the value at the HTTP edge (a bad value gives 422) and puts the description,
examples, and format into `/openapi.json`. `tests/architecture/test_openapi.py` fails if a schema
field or parameter has no description or example.
