import importlib
import inspect
import pkgutil

import pytest

import search_api

FOUNDATION = "search_api.foundation"


def _classes(*, foundation: bool) -> list[type]:
    """Return all classes defined in search_api, inside or outside the foundation package."""
    classes: dict[str, type] = {}
    for module_info in pkgutil.walk_packages(search_api.__path__, prefix="search_api."):
        module = importlib.import_module(module_info.name)
        for cls in vars(module).values():
            if inspect.isclass(cls) and cls.__module__ == module.__name__:
                in_foundation = cls.__module__.startswith(f"{FOUNDATION}.")
                if in_foundation == foundation:
                    classes[f"{cls.__module__}.{cls.__qualname__}"] = cls
    return list(classes.values())


ROLES = _classes(foundation=True)
APP_CLASSES = _classes(foundation=False)

APP_CLASS_CASES = [pytest.param(cls, id=cls.__qualname__) for cls in APP_CLASSES]


class TestRoles:
    def test_finds_roles_and_app_classes(self) -> None:
        assert ROLES
        assert APP_CLASSES

    @pytest.mark.parametrize("cls", APP_CLASS_CASES)
    def test_class_has_one_role_and_its_suffix(self, cls: type) -> None:
        roles = [base.__name__ for base in cls.__mro__ if base in ROLES]

        assert len(roles) == 1, (
            f"{cls.__qualname__} must inherit exactly one foundation role, found {roles}"
        )
        assert cls.__name__.endswith(roles[0]), (
            f"{cls.__qualname__} has role {roles[0]}, so its name must end with {roles[0]!r}"
        )
