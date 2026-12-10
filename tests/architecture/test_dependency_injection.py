import ast
import re
from pathlib import Path

import pytest
from diwire.exceptions import DIWireDependencyNotRegisteredError

from search_api.ioc.container import create_container

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
MODULES = sorted((SOURCE_ROOT / "search_api").rglob("*.py"))
# The only calls on a container that app code may make, per file.
ALLOWED_CONTAINER_CALLS = {
    SOURCE_ROOT / "search_api/ioc/container.py": {"add", "add_context_manager"},
    SOURCE_ROOT / "search_api/__main__.py": {"resolve", "aclose"},
}
CONTAINER = re.compile(
    r"(^|[._])container(\(\))?$"
)  # container, self._container, create_container()


def _container_calls(*, path: Path) -> list[tuple[str, int]]:
    """Return (method, line) for every `<container>.<method>(...)` call in the file."""
    return [
        (node.func.attr, node.lineno)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and CONTAINER.search(ast.unparse(node.func.value))
    ]


def _context_manager_calls_without_provides(*, path: Path) -> list[int]:
    """Return the line of every `container.add_context_manager(...)` call without `provides=`."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "add_context_manager"
        and CONTAINER.search(ast.unparse(node.func.value))
        and not any(keyword.arg == "provides" for keyword in node.keywords)
    ]


def _context_manager_providers(*, path: Path) -> list[tuple[str, int]]:
    """Return (first argument, line) of every `container.add_context_manager(...)` call."""
    return [
        (ast.unparse(node.args[0]), node.lineno)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "add_context_manager"
        and node.args
    ]


def _id(*, path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT))


MODULE_CASES = [pytest.param(path, id=_id(path=path)) for path in MODULES]


class TestDependencyInjection:
    def test_finds_source_files(self) -> None:
        assert len(MODULES) > 1
        assert all(path.exists() for path in ALLOWED_CONTAINER_CALLS)

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_container_calls_only_in_composition_root(self, path: Path) -> None:
        allowed = ALLOWED_CONTAINER_CALLS.get(path, set())
        found = [
            f"container.{method} (line {line})"
            for method, line in _container_calls(path=path)
            if method not in allowed
        ]

        assert not found, (
            f"{_id(path=path)} calls {found}; only ioc/container.py may call container.add(...) "
            "and container.add_context_manager(...), and only __main__.py may call "
            "container.resolve(...) and container.aclose(). Inject dependencies instead"
        )

    def test_context_managers_declare_what_they_provide(self) -> None:
        path = SOURCE_ROOT / "search_api/ioc/container.py"

        lines = _context_manager_calls_without_provides(path=path)

        assert not lines, (
            f"ioc/container.py calls container.add_context_manager(...) without provides= "
            f"on lines {lines}; always say which type the resource provides"
        )

    def test_context_managers_are_resource_classes(self) -> None:
        path = SOURCE_ROOT / "search_api/ioc/container.py"

        providers = _context_manager_providers(path=path)

        assert providers
        found = [
            f"{name} (line {line})" for name, line in providers if not name.endswith("Resource")
        ]
        assert not found, (
            f"ioc/container.py registers {found} with add_context_manager(...); register only "
            "Resource classes there (test_roles.py checks that they inherit the role)"
        )

    def test_container_does_not_register_missing_classes(self) -> None:
        class NotRegistered:
            pass

        with pytest.raises(DIWireDependencyNotRegisteredError):
            create_container().resolve(NotRegistered)
