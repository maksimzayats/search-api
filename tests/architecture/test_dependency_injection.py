import ast
from pathlib import Path

import pytest
from diwire.exceptions import DIWireDependencyNotRegisteredError

from search_api.ioc.container import get_container

SOURCE_ROOT = Path("src")
MODULES = sorted((SOURCE_ROOT / "search_api").rglob("*.py"))
# Only the composition root may resolve from the container.
RESOLVE_ALLOWED = {Path("src/search_api/delivery/fastapi/__main__.py")}
# diwire APIs that register, build, or inject in any way other than `container.add(...)`.
FORBIDDEN = {
    "add_instance",
    "add_factory",
    "add_factory_class",
    "add_generator",
    "add_generator_class",
    "add_context_manager",
    "add_context_manager_class",
    "decorate",
    "inject",
    "REGISTER_ROOT",
    "REGISTER_RECURSIVE",
}


def _attributes(path: Path, names: set[str]) -> list[str]:
    """Return `name (line N)` for every `x.name` attribute access in the file."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        f"{node.attr} (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr in names
    ]


def _id(path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT))


class TestDependencyInjection:
    @pytest.mark.parametrize("path", MODULES, ids=_id)
    def test_registers_only_with_add(self, path: Path) -> None:
        found = _attributes(path, FORBIDDEN)

        assert not found, (
            f"{_id(path)} uses {found}; register only with container.add(...) "
            "and build complex objects with an injected Factory"
        )

    @pytest.mark.parametrize("path", MODULES, ids=_id)
    def test_resolves_only_in_composition_root(self, path: Path) -> None:
        found = [] if path in RESOLVE_ALLOWED else _attributes(path, {"resolve", "aresolve"})

        assert not found, (
            f"{_id(path)} uses {found}; inject the dependency instead "
            "(only delivery/fastapi/__main__.py may resolve)"
        )

    def test_container_does_not_register_missing_classes(self) -> None:
        class NotRegistered:
            pass

        with pytest.raises(DIWireDependencyNotRegisteredError):
            get_container().resolve(NotRegistered)
