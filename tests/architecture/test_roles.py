import pytest

from tests._support.app_modules import app_modules, defined_classes

FOUNDATION = "search_api.foundation"


def _classes(*, foundation: bool) -> list[type]:
    """Return all classes defined in search_api, inside or outside the foundation package."""
    return [
        cls
        for module in app_modules()
        for cls in defined_classes(module=module)
        if module.__name__.startswith(f"{FOUNDATION}.") == foundation
    ]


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
