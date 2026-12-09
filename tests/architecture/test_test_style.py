import ast
from pathlib import Path

import pytest

TESTS_ROOT = Path("tests")
TEST_FILES = sorted(TESTS_ROOT.rglob("*.py"))
CLIENT_FACTORY_CLASS = "ApiClientFactory"
# Architecture tests inspect the container and app graph directly; they are not HTTP tests.
RESOLVE_ALLOWED_DIR = TESTS_ROOT / "architecture"


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _calls_outside_client_factory(node: ast.AST, *, inside: bool = False) -> list[ast.Call]:
    """Return all calls that are not inside the body of `class ApiClientFactory`."""
    if isinstance(node, ast.ClassDef) and node.name == CLIENT_FACTORY_CLASS:
        inside = True
    found = [node] if isinstance(node, ast.Call) and not inside else []
    for child in ast.iter_child_nodes(node):
        found += _calls_outside_client_factory(child, inside=inside)
    return found


def _is_fixture(decorator: ast.expr) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    return ast.unparse(target) in {"pytest.fixture", "fixture"}


class TestTestStyle:
    @pytest.mark.parametrize("path", TEST_FILES, ids=str)
    def test_builds_app_only_in_api_client_factory(self, path: Path) -> None:
        names = {"TestClient"} | (
            set() if path.is_relative_to(RESOLVE_ALLOWED_DIR) else {"resolve", "aresolve"}
        )
        found = [
            f"{ast.unparse(call.func)} (line {call.lineno})"
            for call in _calls_outside_client_factory(_tree(path))
            if (call.func.id if isinstance(call.func, ast.Name) else getattr(call.func, "attr", ""))
            in names
        ]

        assert not found, f"{path} calls {found}; use the api_client_factory fixture instead"

    @pytest.mark.parametrize("path", TEST_FILES, ids=str)
    def test_api_client_is_opened_with_with(self, path: Path) -> None:
        tree = _tree(path)
        allowed = {
            id(item.context_expr)
            for node in ast.walk(tree)
            if isinstance(node, ast.With)
            for item in node.items
            if isinstance(item.optional_vars, ast.Name) and item.optional_vars.id == "api_client"
        }
        found = [
            f"line {node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and ast.unparse(node.func).endswith("api_client_factory.create")
            and id(node) not in allowed
        ]

        assert not found, (
            f"{path} calls api_client_factory.create() at {found} without "
            "'with api_client_factory.create() as api_client:'"
        )

    @pytest.mark.parametrize("path", TEST_FILES, ids=str)
    def test_no_fixture_named_client(self, path: Path) -> None:
        found = [
            f"line {node.lineno}"
            for node in ast.walk(_tree(path))
            if isinstance(node, ast.FunctionDef)
            and node.name == "client"
            and any(_is_fixture(decorator) for decorator in node.decorator_list)
        ]

        assert not found, f"{path} defines a 'client' fixture at {found}; use api_client_factory"

    @pytest.mark.parametrize("path", TEST_FILES, ids=str)
    def test_test_named_classes_are_test_classes(self, path: Path) -> None:
        found = [
            f"{node.name} (line {node.lineno})"
            for node in ast.walk(_tree(path))
            if isinstance(node, ast.ClassDef)
            and node.name.startswith("Test")
            and not any(
                isinstance(item, ast.FunctionDef) and item.name.startswith("test_")
                for item in node.body
            )
        ]

        assert not found, (
            f"{path} defines {found}: a Test* class without test_ methods; pytest tries to "
            "collect it. Rename it (for example Fake*)"
        )
