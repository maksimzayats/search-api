import ast
import importlib
import inspect
import pkgutil
from pathlib import Path
from types import ModuleType

import pytest

import search_api
from search_api.foundation.controller import Controller
from search_api.foundation.gateway import Gateway
from search_api.foundation.repository import Repository
from search_api.foundation.service import Service
from search_api.foundation.use_case import UseCase

FOUNDATION = "search_api.foundation"
# Who calls whom: a module that defines a class of the key role must not import classes
# of the listed roles.
FORBIDDEN_IMPORTS: dict[type, set[type]] = {
    UseCase: {UseCase, Controller},
    Service: {UseCase, Controller},
    Repository: {UseCase, Service, Controller},
    Gateway: {UseCase, Service, Controller},
    Controller: {Repository, Gateway, Service},
}
REASONS: dict[type, str] = {
    UseCase: (
        "a use case is one user action; it uses repositories, gateways, services, and "
        "factories, never another use case or a controller"
    ),
    Service: "a service is reusable logic; it never calls a use case or a controller",
    Repository: (
        "a repository is a storage port; it never calls a use case, service, or controller"
    ),
    Gateway: (
        "a gateway is a port to an external system; it never calls a use case, service, "
        "or controller"
    ),
    Controller: "a controller calls only use cases, never a repository, gateway, or service",
}
MODULES = [
    importlib.import_module(info.name)
    for info in pkgutil.walk_packages(search_api.__path__, prefix="search_api.")
    if not info.name.startswith(FOUNDATION)
]


def _role(*, cls: type) -> type | None:
    """Return the governed role of a class, or None."""
    return next((role for role in FORBIDDEN_IMPORTS if issubclass(cls, role)), None)


def _defined_roles(*, module: ModuleType) -> set[type]:
    return {
        role
        for cls in vars(module).values()
        if inspect.isclass(cls)
        and cls.__module__ == module.__name__
        and (role := _role(cls=cls)) is not None
    }


def _imported_classes(*, module: ModuleType) -> list[tuple[type, int]]:
    """Return (class, line) for every project class imported anywhere in the module."""
    tree = ast.parse(Path(inspect.getfile(module)).read_text(encoding="utf-8"))
    found: list[tuple[type, int]] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.ImportFrom) and node.module and not node.level):
            continue
        if not node.module.startswith("search_api.") or node.module.startswith(FOUNDATION):
            continue
        source = importlib.import_module(node.module)
        found += [
            (imported, node.lineno)
            for alias in node.names
            if inspect.isclass(imported := getattr(source, alias.name, None))
        ]
    return found


CALLER_MODULES = [module for module in MODULES if _defined_roles(module=module)]

CALLER_MODULE_CASES = [pytest.param(module, id=module.__name__) for module in CALLER_MODULES]


class TestCalls:
    def test_finds_caller_modules(self) -> None:
        assert CALLER_MODULES

    @pytest.mark.parametrize("module", CALLER_MODULE_CASES)
    def test_imports_follow_call_rules(self, module: ModuleType) -> None:
        found: list[str] = []
        for role in _defined_roles(module=module):
            for imported, line in _imported_classes(module=module):
                imported_role = _role(cls=imported)
                if imported_role in FORBIDDEN_IMPORTS[role]:
                    found.append(
                        f"{module.__name__} ({role.__name__}) imports {imported.__name__} "
                        f"({imported_role.__name__}) on line {line}: {REASONS[role]}",
                    )

        assert not found, "\n".join(found)
