# Search API

Search across advisor clients and their documents. The task is in [TASK.md](TASK.md).

Current state: skeleton only. Data lives in memory, and search always returns `[]`.

## Run

```sh
uv run python -m search_api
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
dependencies as `Injected[...]` dataclass fields. Rules (`tests/architecture/test_dependency_injection.py`):

- `ioc/container.py` registers every component with `container.add(...)`. No other diwire
  registration API, and no auto-registration: an unregistered class fails to resolve.
- If an object needs more than a constructor (for example the FastAPI app), a `Factory` class
  builds it. Register the factory, inject it, and call `create()` explicitly.
- Only the composition root `search_api/__main__.py` (and tests) call `container.resolve`.

## Tests

HTTP tests use two fixtures from `tests/conftest.py`: `container` (a fresh app container) and
`api_client_factory`. Register fakes on the container first, open the API client around the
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
