import ast
import importlib
import inspect
import pkgutil
from pathlib import Path
from types import ModuleType

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute

import search_api
from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.foundation.controller import Controller
from search_api.ioc.container import get_container
from tests._support.unstarted_app_lifespan import unstarted_app_lifespan

MODULES = [
    importlib.import_module(info.name)
    for info in pkgutil.walk_packages(search_api.__path__, prefix="search_api.")
]


def _controllers(*, module: ModuleType) -> list[type[Controller[APIRouter]]]:
    return [
        cls
        for cls in vars(module).values()
        if inspect.isclass(cls)
        and cls.__module__ == module.__name__
        and issubclass(cls, Controller)
        and cls is not Controller
    ]


def _declared_routes(*, cls: type[Controller[APIRouter]]) -> list[APIRoute]:
    """Return the routes that the controller registers on a bare router."""
    router = APIRouter()
    get_container().resolve(cls).register(registry=router)
    return [route for route in router.routes if isinstance(route, APIRoute)]


CONTROLLER_MODULES = [module for module in MODULES if _controllers(module=module)]
CONTROLLERS = [cls for module in CONTROLLER_MODULES for cls in _controllers(module=module)]
PUBLIC_METHODS = [
    (cls, name)
    for cls in CONTROLLERS
    for name in dir(cls)
    if not name.startswith("_") and name not in vars(Controller)
]
DELIVERY_MODULES = [
    module for module in MODULES if module.__name__.startswith("search_api.delivery")
]

CONTROLLER_MODULE_CASES = [
    pytest.param(module, id=module.__name__) for module in CONTROLLER_MODULES
]
CONTROLLER_CASES = [pytest.param(cls, id=cls.__name__) for cls in CONTROLLERS]
PUBLIC_METHOD_CASES = [
    pytest.param(cls, name, id=f"{cls.__name__}.{name}") for cls, name in PUBLIC_METHODS
]
DELIVERY_MODULE_CASES = [pytest.param(module, id=module.__name__) for module in DELIVERY_MODULES]


class TestControllers:
    def test_finds_controllers(self) -> None:
        assert CONTROLLERS

    @pytest.mark.parametrize("module", CONTROLLER_MODULE_CASES)
    def test_one_controller_per_module(self, module: ModuleType) -> None:
        names = [cls.__name__ for cls in _controllers(module=module)]

        assert len(names) == 1, (
            f"{module.__name__} defines {len(names)} controllers {names}; "
            "put each controller in its own file"
        )

    @pytest.mark.parametrize(
        ("cls", "name"),
        PUBLIC_METHOD_CASES,
    )
    def test_public_method_is_endpoint(self, cls: type[Controller[APIRouter]], name: str) -> None:
        endpoints = [route.endpoint.__name__ for route in _declared_routes(cls=cls)]

        assert name in endpoints, (
            f"{cls.__name__}.{name} is public but is not a route; "
            f"register it as a route or make it private (_{name})"
        )

    @pytest.mark.parametrize("cls", CONTROLLER_CASES)
    def test_routes_declare_full_paths(self, cls: type[Controller[APIRouter]]) -> None:
        relative = [
            route.path for route in _declared_routes(cls=cls) if not route.path.startswith("/")
        ]

        assert not relative, f"{cls.__name__} declares paths without a leading '/': {relative}"

    @pytest.mark.parametrize("cls", CONTROLLER_CASES)
    def test_routes_are_served_at_declared_paths(self, cls: type[Controller[APIRouter]]) -> None:
        app = get_container().resolve(FastAPIFactory).create(lifespan=unstarted_app_lifespan)
        declared = [route.path for route in _declared_routes(cls=cls)]
        served = [
            app.url_path_for(route.name, **{name: f"{{{name}}}" for name in route.param_convertors})
            for route in _declared_routes(cls=cls)
        ]

        assert served == declared, (
            f"{cls.__name__} routes are served at {served}, but it declares {declared}; "
            "do not use a router prefix"
        )

    @pytest.mark.parametrize("module", DELIVERY_MODULE_CASES)
    def test_no_router_prefix(self, module: ModuleType) -> None:
        source = Path(inspect.getfile(module)).read_text(encoding="utf-8")
        lines = [
            node.lineno
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.keyword) and node.arg == "prefix"
        ]

        assert not lines, (
            f"{module.__name__} passes prefix= on line(s) {lines}; "
            "declare full paths in controllers"
        )
