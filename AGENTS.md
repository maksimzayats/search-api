# Agent Instructions

## Main principle

**As simple as possible.** A reviewer reads every file in one pass. Before you add a class, a
layer, a setting, or a helper, check that the code is worse without it.

## Commands

- Install: `uv sync`
- Run everything (Postgres, migrations, API): `docker compose up --build --wait`
  (Swagger at <http://127.0.0.1:8000/docs>)
- Run the API from the checkout: `docker compose up -d postgres migrate`, then
  `uv run uvicorn search_api.main:app`
- Migrations: `uv run alembic revision --autogenerate -m "..."` (review by hand),
  `uv run alembic upgrade head`, `uv run alembic check`
- Tests need a running Docker (one Postgres testcontainer per session).
- Tests marked `slow` use the real local models and are skipped by default. Run them with
  `uv run pytest -m slow`; the first run downloads the models (about 1.2 GB).
- Check everything before you commit:
  `uv run pytest && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests`

## Rules

- **One module per thing.** The README lists the modules. `api.py` calls `ClientRepository`,
  `AddDocument`, and `Search`. Only `repositories.py` and `database.py` use SQLAlchemy.
- **Three shapes per resource, no more.** `ClientRow` is the table row, `ClientCreate` is the
  request body, `Client` is the response body. Do not add DTOs or entities between them.
- **Dependency injection.** A component is a dataclass with `Injected[...]` fields.
  `container.py` registers every component by hand. A component that needs a slow object (a
  model, the connection pool) creates it in `__post_init__`.
- **An interface only where a test needs a fake.** The three external systems have one:
  `Summarizer`, `Embedder`, `Reranker`. The repositories have none, because tests use the real
  Postgres.
- **No mocks.** Tests replace the external systems through the container:
  `container.add_instance(FakeReranker(...), provides=Reranker)`. The `container` fixture
  already registers a fake for each. No `unittest.mock`, no `monkeypatch`.
- **Transactions.** A repository method is one transaction (`Database.transaction()`). Calls
  to Claude and to the models are never inside one.
- **Constants, not settings.** Thresholds and model names are constants next to the code that
  uses them. `Settings` holds only what differs between machines.
- **Keyword-only parameters** in `src`: `def search(self, *, query: str)`, and
  `search(query=...)` at the call site.
- **Flat code** (ruff, `pyproject.toml`): at most 2 nested blocks, complexity 6, 10 local
  variables, 25 statements per function. If a function hits a limit, split it into private
  methods named after their steps (see `Search`).
- **Docstrings and comments** say what the name cannot say: why, or what the number means.
  No docstring that repeats the name.
- **Tests** read like a book: arrange, act, assert, separated by blank lines. HTTP tests open
  the client around the act line only: `async with open_api_client(container=container)`.
  Arrange stored data with the real repositories.
