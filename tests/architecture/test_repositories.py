import importlib
import inspect
import pkgutil
import typing

import pytest

import search_api
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction

REPOSITORIES = [
    cls
    for info in pkgutil.walk_packages(search_api.__path__, prefix="search_api.")
    for cls in vars(importlib.import_module(info.name)).values()
    if inspect.isclass(cls)
    and cls.__module__ == info.name
    and issubclass(cls, Repository)
    and cls is not Repository
]
PUBLIC_METHODS = [
    (cls, name)
    for cls in REPOSITORIES
    for name, _ in inspect.getmembers(cls, inspect.isfunction)
    if not name.startswith("_")
]
RULE = (
    "every public repository method takes 'transaction: Transaction' as its last parameter, "
    "keyword-only, for example "
    "'async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity'"
)

PUBLIC_METHOD_CASES = [
    pytest.param(cls, name, id=f"{cls.__name__}.{name}") for cls, name in PUBLIC_METHODS
]


class TestRepositories:
    def test_finds_repositories(self) -> None:
        assert REPOSITORIES
        assert PUBLIC_METHODS

    @pytest.mark.parametrize(
        ("cls", "name"),
        PUBLIC_METHOD_CASES,
    )
    def test_method_takes_transaction_last(self, cls: type[Repository], name: str) -> None:
        method = getattr(cls, name)
        last = list(inspect.signature(method).parameters.values())[-1]
        annotation = typing.get_type_hints(method).get(last.name)

        assert last.name == "transaction", (
            f"{cls.__name__}.{name} ends with parameter {last.name!r}; {RULE}"
        )
        assert last.kind is inspect.Parameter.KEYWORD_ONLY, (
            f"{cls.__name__}.{name}: 'transaction' is not keyword-only (add '*' before it); {RULE}"
        )
        assert annotation is Transaction, (
            f"{cls.__name__}.{name}: 'transaction' is typed {annotation!r}, not Transaction; {RULE}"
        )
