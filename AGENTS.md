# Agent Instructions

## Main principle

**More code, but explicit.** Prefer explicit, a bit verbose code over clever or implicit code.
Goal: easy for people and for AI agents to read and review.

In this project that means:

- Explicit `container.add(...)` for every component, and an explicit `resolve` only at the
  composition root. No auto-registration.
- A `Result` per use case instead of reused or bare return shapes.
- Full paths in controllers (`/clients/{id}/documents`), no router prefixes.
- Type aliases with descriptions and examples (`FirstName`, `ClientId`) instead of plain `str`.
- Tests that read like a book: arrange, act, assert, separated by blank lines.

## Commands

- Install: `uv sync`
- Run everything (Postgres, migrations, API): `docker compose up --build --wait`
  (Swagger at <http://127.0.0.1:8000/docs>)
- Run the API from the checkout: `docker compose up -d postgres migrate`, then
  `uv run python -m search_api`
- Migrations: `uv run alembic revision --autogenerate -m "..."` (review by hand),
  `uv run alembic upgrade head`, `uv run alembic check`
- Tests need a running Docker (one Postgres testcontainer per session).
- Tests marked `slow` (the real embedding model) are skipped by default. Run them with
  `uv run pytest -m slow`. The first run downloads the models (about 1.1 GB).
- The search benchmark (marker `eval`, about 35 minutes across the advisor book and five
  synthetic books) is skipped by default. Run it with
  `uv run pytest -m eval -s -q`. It reports quality without a passing threshold.
  See `tests/evals/README.md`.
- Check everything before you commit:
  `uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests tools`

## Test layout

- Shared fixtures live in `tests/conftest.py`. Unit and integration tests live in
  `tests/unit/` and `tests/integration/`. Common application helpers live in `tests/_support/`.
- Search quality lives in `tests/evals/`. Keep datasets in `datasets/`, scoring and API helpers
  in `harness/`, their fast tests in `unit/`, and measured runs in `runs/` there.
  `runs/local/` is ignored. Dataset builders live in `tools/<dataset>/`.
- Run the 15-case smoke check with `uv run pytest -m slow -s -q tests/evals/test_smoke.py`.
  Both suites replay recorded summaries by default.

## Project rules

Each rule has an architecture test in `tests/architecture/`. If a rule blocks you, discuss it
before you change the test.

- **Flat code** (ruff, `pyproject.toml`): at most 2 nested blocks, cyclomatic complexity 6,
  10 local variables, and 25 statements per function. If a function hits a limit, split it
  into private methods named after their steps (see `SearchUseCase.execute`). Only
  `ioc/container.py` may have more statements: it is one flat list of registrations.
- **Roles and suffixes** (`test_roles.py`): every class in `src/search_api` inherits exactly
  one role from `foundation/` and its name ends with that role's name:
  `CreateClientUseCase(UseCase)`, `ClientsController(Controller)`, `CreateClientResult(Result)`.
- **Layers** (`test_imports.py`): imports go only foundation -> core -> delivery -> ioc ->
  `__main__`. `foundation` and `core` never import fastapi, starlette, or uvicorn.
  Inside `core`, scopes import only `shared` -> `clients` -> `search`: `clients` never
  imports `search`, and `shared` imports neither. A type that two scopes need lives in
  `core/shared/field_types.py` (`SearchText`). Import
  project code only as `from search_api.<module> import <Name>`: no plain
  `import search_api...` and no relative imports, so the import checks have no blind spot.
  Only modules in `*/infrastructure/postgres/` (and `migrations/`) import sqlalchemy, asyncpg,
  or pgvector. ORM classes there use the `Model` role (`ClientModel`) and stay separate from
  entities; repositories map between the two.
- **Use cases** (`test_use_cases.py`): the use case file defines its `Command` or `Query` (a
  use case without input, such as `WarmUpModelsUseCase`, takes none) and
  its `Result`, and every public method (`execute`) returns only that `Result`. Put fields
  straight on the Result; extract a `DTO` only for a shape needed a second time. Collections go
  into a Result field (`SearchResult.hits`), never a bare list return.
- **Who calls whom** (`test_calls.py`, checked by imports):
  - `UseCase` = one user action. It orchestrates `Repository`, `Gateway`, `Service`, and
    `Factory`. It never imports another `UseCase` or a `Controller`.
  - `Service` = logic reused by several use cases or worth testing on its own (for example a
    future `RankingService`). No HTTP or FastAPI. It never imports a `UseCase` or a `Controller`.
  - `Repository` / `Gateway` = ports to storage / external systems. They never import a
    `UseCase`, a `Service`, or a `Controller`.
  - `Controller` calls only use cases, never a `Repository`, `Gateway`, or `Service` directly.
- **Transactions** (`test_repositories.py`): every public `Repository` method (ports and
  implementations, reads too) takes `transaction: Transaction` as its last, keyword-only
  parameter. The use case opens the transaction explicitly and passes it to every repository
  call. `begin()` commits on normal exit and rolls back on error. Network calls (gateways) stay
  outside the `async with` block. Gateways never take a transaction.

  ```python
  async with self._transaction_factory.begin() as transaction:
      client = await self._client_repository.add(client=client, transaction=transaction)
  ```
- **Keyword-only parameters** (`test_keyword_only.py`): every function and method in
  `src/search_api`, `tests`, and `migrations` takes only keyword-only parameters, private test
  helpers too. Put `*` right after `self`/`cls`, or first in a plain function. Pass every
  argument by keyword at the call site. Allowed without `*`: dunder methods, and pytest test
  functions and fixtures (pytest passes fixtures by keyword). If a framework calls a function
  positionally (today: the app `lifespan(app)` and the Alembic `run_sync` callback), add it to
  `EXCEPTIONS` in the test with the reason. Give parametrized cases their IDs with
  `pytest.param(..., id="...")`, never `ids=`, so no positional ID callback is needed.

  ```python
  async def get(self, *, client_id: ClientId, transaction: Transaction) -> ClientEntity | None:
      """Return the client with the given ID, or None."""


  client = await self._client_repository.get(client_id=command.client_id, transaction=transaction)
  ```
- **Controllers** (`test_controllers.py`): one controller per file. Every public method is a
  route; helpers are private (`_name`). Each route declares its full path; no prefixes.
- **Dependency injection** (`test_dependency_injection.py`): `ioc/container.py` registers every
  component explicitly and nothing else. It may call only `container.add(...)` and
  `container.add_context_manager(...)`. Use `add_context_manager` only for a resource that must be
  closed or that loads slowly on first use (today: the Postgres engine, the Anthropic client, the
  fastembed embedding model and reranker), and always pass `provides=` explicitly. A resource is
  a `Resource` class (`PostgresEngineResource`): `__aenter__` opens the object, `__aexit__`
  closes it, and the container calls both. A class that needs
  such a resource injects `AsyncProvider[T]` and awaits it on first use, never `Injected[T]`, so
  the app still resolves synchronously. Register a pydantic-settings class with
  `container.add(SettingsClass, dependencies={})`, so the container does not inject
  `BaseSettings` parameters. Only `search_api/__main__.py` may call `container.resolve(...)` and
  `container.aclose()`. It calls `aclose()` in the app lifespan when the app shuts down, and that
  closes every resource. If an object needs more than a constructor, write a `Factory`, register
  it, inject it, and call `create()`.
- **Classes, not functions** (`test_source_rules.py`): `src` has no module-level functions
  except the four in `ALLOWED_FUNCTIONS` (the container builder, the app lifespan, and two pure
  Postgres helpers). No `del`, at most 5 `noqa` comments, and no handwritten `__init__` outside
  `exceptions/`: components are dataclasses whose constructors do no work.
- **Names** (`test_source_rules.py`): no vague names (`data`, `value`, `item`, `info`, ...)
  and no one-letter names except `k` (RRF) and `q` (TASK.md). One thing has one name in code,
  settings, and API: the retrievers are `trigram`, `full_text`, and `vector`
  (`search_by_full_text`), and the cross-encoder is the `reranker` (`RerankerGateway`).
- **API documentation** (`test_openapi.py`): schema fields and parameters use the type aliases in
  `core/<scope>/field_types.py`, so every field has a description and examples in `/openapi.json`.
  FastAPI and pydantic publish the docstrings of routes, schemas, and enums there too. Keep
  such a docstring to what an API user needs, and put an `Example:` for code readers in a
  comment below it.
- **Test style** (`test_test_style.py`): write plain pytest functions. Resolve components in
  fixtures and pass them into tests. HTTP tests are `async def`. Register fakes with
  `container.add_instance(...)` first, then
  `async with api_client_factory.create() as api_client:` around the act line only, then assert
  after the block. Fakes live in the test file that uses them; helpers shared by several
  test files live in `tests/_support`. No `TestClient`, no `client` fixture.
- **Tests run on real Postgres**: repositories and HTTP tests use the real Postgres
  repositories on one testcontainer per test session (Docker must run). Every test starts with
  empty tables. Arrange and assert stored data with the `transaction_factory` fixture and the
  real repositories. Fake only gateways (external systems), never repositories.
- **No mocks, ever** (`test_test_style.py`): tests replace components only through DI. Write a
  fake class that implements the port and register it before you open the API client. Forbidden:
  `unittest.mock` (`Mock`, `MagicMock`, `AsyncMock`, `patch`), pytest-mock / `mocker`,
  `monkeypatch`, `setattr`, and assigning to attributes of modules or objects. This is why every
  component is a class wired through DI.

  ```python
  @dataclass(kw_only=True, slots=True)
  class FakeRerankerGateway(RerankerGateway):
      scores: list[RerankScore]

      async def warm_up(self) -> None:
          return None

      async def rerank(
          self, *, query: SearchText, passages: list[RerankText]
      ) -> list[RerankScore] | None:
          return self.scores


  @pytest.fixture
  def fake_reranker(container: Container) -> FakeRerankerGateway:
      gateway = FakeRerankerGateway(scores=[0.8])
      container.add_instance(gateway, provides=RerankerGateway)
      return gateway


  @pytest.mark.usefixtures("fake_reranker")
  async def test_search(api_client_factory: ApiClientFactory) -> None:
      async with api_client_factory.create() as api_client:
          response = await api_client.get("/search", params={"q": "address proof"})

      assert response.status_code == status.HTTP_200_OK
  ```
