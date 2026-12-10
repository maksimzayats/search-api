import inspect
import typing

import pytest

from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase
from tests._support.app_modules import app_modules, defined_classes

USE_CASES = [
    cls
    for module in app_modules()
    for cls in defined_classes(module=module)
    if issubclass(cls, UseCase) and cls is not UseCase
]
PUBLIC_METHODS = [
    (cls, name)
    for cls in USE_CASES
    for name, _ in inspect.getmembers(cls, inspect.isfunction)
    if not name.startswith("_")
]

PUBLIC_METHOD_CASES = [
    pytest.param(cls, name, id=f"{cls.__name__}.{name}") for cls, name in PUBLIC_METHODS
]


class TestUseCases:
    def test_finds_use_cases(self) -> None:
        assert USE_CASES
        assert PUBLIC_METHODS

    @pytest.mark.parametrize(
        ("cls", "name"),
        PUBLIC_METHOD_CASES,
    )
    def test_public_method_returns_own_result(self, cls: type[UseCase], name: str) -> None:
        returned = typing.get_type_hints(getattr(cls, name)).get("return")

        assert inspect.isclass(returned), (
            f"{cls.__name__}.{name} returns {returned!r}; return a Result subclass "
            "(no DTO, list, or plain type)"
        )
        assert issubclass(returned, Result), (
            f"{cls.__name__}.{name} returns {returned.__name__}; return a Result subclass "
            "(no DTO, list, or plain type)"
        )
        assert returned.__module__ == cls.__module__, (
            f"{cls.__name__}.{name} returns {returned.__name__} from {returned.__module__}; "
            "define the Result in the use case file"
        )
