# Development

How the code is organized and checked. The rules for contributors and coding agents, each
with its architecture test, are in [AGENTS.md](../AGENTS.md). Commands:

```sh
uv sync                                   # install
docker compose up -d postgres migrate     # database only
uv run python -m search_api               # API from the checkout, on http://127.0.0.1:8000
```

## Database migrations

Alembic lives in `alembic.ini` and `migrations/`. After you change an ORM model:

```sh
uv run alembic revision --autogenerate -m "describe the change"  # review the file by hand
uv run alembic upgrade head
uv run alembic check   # fails if the models and the migrations differ
```

## Checks

The full check before every commit:

```sh
uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests tools
```


Tests need a running Docker: they start one Postgres testcontainer per test session.

```sh
uv run pytest          # tests, including the role check (see below)
uv run pytest -m slow  # tests with the real local models, skipped by default (about 1.1 GB)
uv run pytest -m eval -s -q  # the search benchmark, skipped by default (about 35 min)
uv run ruff check .    # style
uv run mypy src tests tools  # types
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

Write tests as pytest functions. Unit fixtures resolve services from the app container.
Integration fixtures bind that container to the test database and supply repository ports and
the transaction factory. The HTTP client uses the same container. The container stays open
until fixture teardown, so the test can check stored rows after the HTTP request.

Register gateway overrides before opening the API client. For example, the search controller
tests use a fixture that registers the embedding and reranking gateways together.

```python
async def test_invalid_query_returns_422(api_client_factory: ApiClientFactory) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": ""})

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
```

HTTP tests use the anyio pytest plugin and call FastAPI in process through
`httpx2.ASGITransport`. Local fakes live beside their tests. The real-model suite indexes the
labelled corpus through the public endpoints. The benchmark (`-m eval`) runs 235 queries
on each of three versions of the advisor book and 276 queries across five synthetic books.
Both use the fixtures in
`tests/conftest.py`. See the [eval guide](../tests/evals/README.md) and [results](../EVALS.md).

## Field types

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
