import importlib
import inspect
import pkgutil
from types import ModuleType

import search_api

# Importing the entry point builds the container and the app. Architecture tests read it as
# a file (AST), so the class walks below skip it.
ENTRY_POINT = "search_api.__main__"


def app_modules() -> list[ModuleType]:
    """Import and return every module of the search_api package, except the entry point."""
    return [
        importlib.import_module(info.name)
        for info in pkgutil.walk_packages(search_api.__path__, prefix="search_api.")
        if info.name != ENTRY_POINT
    ]


def defined_classes(*, module: ModuleType) -> list[type]:
    """Return the classes that the module defines itself (not the ones it imports)."""
    return [
        cls
        for cls in vars(module).values()
        if inspect.isclass(cls) and cls.__module__ == module.__name__
    ]
