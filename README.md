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
uv run pytest          # tests, including the role check (see below)
uv run ruff check .    # style
uv run mypy src tests  # types
```

## Structure

Every class inherits exactly one **role** from `src/search_api/foundation/`, and its name ends
with that role's name: `CreateClientUseCase(UseCase)`, `ClientsController(Controller)`,
`InMemoryClientRepository(ClientRepository)`. `tests/architecture/test_roles.py` enforces this rule.

```text
src/search_api/
  foundation/              role base classes: UseCase, Controller, Repository, Gateway, ...
  core/<scope>/            business code, no FastAPI
    use_cases/             one action per class, with its Command or Query
    repositories/          storage ports (abstract)
    gateways/              ports to external capabilities, for example search
    infrastructure/<tech>/ implementations of the ports (in_memory, stub)
    field_types.py         one PEP 695 type alias per field (see below)
    entities/ dtos/ enums/ exceptions/
  delivery/fastapi/        controllers, schemas, and the app factory
  ioc/container.py         diwire container: binds each port to its implementation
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
