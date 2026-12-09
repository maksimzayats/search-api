# Search API

Search across advisor clients and their documents. The task is in [TASK.md](TASK.md).

Current state: skeleton only. Data lives in memory, and search always returns `[]`.

## Run

```sh
uv run python -m search_api.delivery.fastapi
```

Then open Swagger at <http://127.0.0.1:8000/docs>.

## Checks

```sh
uv run pytest          # tests
uv run lint            # role check (see below)
uv run ruff check .    # style
uv run mypy src tests  # types
```

## Structure

Every class inherits exactly one **role** from `src/search_api/foundation/`, and its name ends
with that role's name: `CreateClientUseCase(UseCase)`, `ClientsController(Controller)`,
`InMemoryClientRepository(ClientRepository)`. `uv run lint` enforces this rule.

```text
src/search_api/
  foundation/              role base classes: UseCase, Controller, Repository, Gateway, ...
  core/<scope>/            business code, no FastAPI
    use_cases/             one action per class, with its Command or Query
    repositories/          storage ports (abstract)
    gateways/              ports to external capabilities, for example search
    infrastructure/<tech>/ implementations of the ports (in_memory, stub)
    entities/ dtos/ enums/ exceptions/
  delivery/fastapi/        controllers, schemas, and the app factory
  ioc/container.py         diwire container: binds each port to its implementation
src/role_lint/             the AST checker behind `uv run lint`
```

Request flow: controller -> use case -> port (repository or gateway) -> implementation.

## Dependency injection

[diwire](https://pypi.org/project/diwire/) builds every object. Classes declare their
dependencies as `Injected[...]` dataclass fields. Only ports need an explicit binding in
`ioc/container.py`. Concrete classes register themselves on first use.

To replace any piece in a test, register an override before you build the app:

```python
container = get_container()
container.add_instance(FakeSearchGateway(...), provides=SearchGateway)
client = TestClient(container.resolve(FastAPIFactory)())
```
