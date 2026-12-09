import ast
import re
from pathlib import Path

import pytest
from diwire.exceptions import DIWireDependencyNotRegisteredError

from search_api.ioc.container import get_container

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
MODULES = sorted((SOURCE_ROOT / "search_api").rglob("*.py"))
# The only calls on a container that app code may make, per file.
ALLOWED_CONTAINER_CALLS = {
    SOURCE_ROOT / "search_api/ioc/container.py": {"add"},
    SOURCE_ROOT / "search_api/__main__.py": {"resolve"},
}
CONTAINER = re.compile(r"(^|[._])container(\(\))?$")  # container, self._container, get_container()


def _container_calls(path: Path) -> list[tuple[str, int]]:
    """Return (method, line) for every `<container>.<method>(...)` call in the file."""
    return [
        (node.func.attr, node.lineno)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and CONTAINER.search(ast.unparse(node.func.value))
    ]


def _id(path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT))


class TestDependencyInjection:
    def test_finds_source_files(self) -> None:
        assert len(MODULES) > 1
        assert all(path.exists() for path in ALLOWED_CONTAINER_CALLS)

    @pytest.mark.parametrize("path", MODULES, ids=_id)
    def test_container_calls_only_in_composition_root(self, path: Path) -> None:
        allowed = ALLOWED_CONTAINER_CALLS.get(path, set())
        found = [
            f"container.{method} (line {line})"
            for method, line in _container_calls(path)
            if method not in allowed
        ]

        assert not found, (
            f"{_id(path)} calls {found}; only ioc/container.py may call container.add(...) "
            "and only __main__.py may call container.resolve(...). Inject dependencies instead"
        )

    def test_container_does_not_register_missing_classes(self) -> None:
        class NotRegistered:
            pass

        with pytest.raises(DIWireDependencyNotRegisteredError):
            get_container().resolve(NotRegistered)
