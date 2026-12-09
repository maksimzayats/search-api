import ast
import re
from pathlib import Path

import pytest

TESTS_ROOT = Path(__file__).resolve().parents[1]
TEST_FILES = sorted(TESTS_ROOT.rglob("*.py"))
CLIENT_FACTORY_CLASS = "ApiClientFactory"
# Only ApiClientFactory may build the app and the HTTP client.
CLIENT_BUILDERS = {"AsyncClient", "ASGITransport", "LifespanManager"}
# Architecture tests inspect the container and app graph directly; they are not HTTP tests.
RESOLVE_ALLOWED_DIR = TESTS_ROOT / "architecture"
CONTAINER = re.compile(r"(^|[._])container(\(\))?$")  # container, self._container, get_container()


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _id(path: Path) -> str:
    return str(path.relative_to(TESTS_ROOT.parent))


def _calls_outside_client_factory(node: ast.AST, *, inside: bool = False) -> list[ast.Call]:
    """Return all calls that are not inside the body of `class ApiClientFactory`."""
    if isinstance(node, ast.ClassDef) and node.name == CLIENT_FACTORY_CLASS:
        inside = True
    found = [node] if isinstance(node, ast.Call) and not inside else []
    for child in ast.iter_child_nodes(node):
        found += _calls_outside_client_factory(child, inside=inside)
    return found


def _is_forbidden_call(call: ast.Call, *, resolve_allowed: bool) -> bool:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id in CLIENT_BUILDERS
    if isinstance(func, ast.Attribute):
        if func.attr in CLIENT_BUILDERS:
            return True
        on_container = bool(CONTAINER.search(ast.unparse(func.value)))
        return on_container and func.attr in {"resolve", "aresolve"} and not resolve_allowed
    return False


def _is_fixture(decorator: ast.expr) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    return ast.unparse(target) in {"pytest.fixture", "fixture"}


class TestTestStyle:
    def test_finds_test_files(self) -> None:
        assert len(TEST_FILES) > 1

    @pytest.mark.parametrize("path", TEST_FILES, ids=_id)
    def test_builds_app_only_in_api_client_factory(self, path: Path) -> None:
        tree = _tree(path)
        resolve_allowed = path.is_relative_to(RESOLVE_ALLOWED_DIR)
        found = [
            f"TestClient (line {node.lineno})"
            for node in ast.walk(tree)
            if (isinstance(node, ast.Name) and node.id == "TestClient")
            or (isinstance(node, ast.ImportFrom) and "TestClient" in {a.name for a in node.names})
        ] + [
            f"{ast.unparse(call.func)} (line {call.lineno})"
            for call in _calls_outside_client_factory(tree)
            if _is_forbidden_call(call, resolve_allowed=resolve_allowed)
        ]

        assert not found, (
            f"{_id(path)} uses {found}; open the API client only with the "
            "api_client_factory fixture (TestClient is not used at all)"
        )

    @pytest.mark.parametrize("path", TEST_FILES, ids=_id)
    def test_api_client_is_opened_with_async_with(self, path: Path) -> None:
        tree = _tree(path)
        allowed = {
            id(item.context_expr)
            for node in ast.walk(tree)
            if isinstance(node, ast.AsyncWith)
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
            f"{_id(path)} calls api_client_factory.create() at {found} without "
            "'async with api_client_factory.create() as api_client:'"
        )

    @pytest.mark.parametrize("path", TEST_FILES, ids=_id)
    def test_no_fixture_named_client(self, path: Path) -> None:
        found = [
            f"line {node.lineno}"
            for node in ast.walk(_tree(path))
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and node.name == "client"
            and any(_is_fixture(decorator) for decorator in node.decorator_list)
        ]

        assert not found, (
            f"{_id(path)} defines a 'client' fixture at {found}; use api_client_factory"
        )

    @pytest.mark.parametrize("path", TEST_FILES, ids=_id)
    def test_test_named_classes_are_test_classes(self, path: Path) -> None:
        found = [
            f"{node.name} (line {node.lineno})"
            for node in ast.walk(_tree(path))
            if isinstance(node, ast.ClassDef)
            and node.name.startswith("Test")
            and not any(
                isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef)
                and item.name.startswith("test_")
                for item in node.body
            )
        ]

        assert not found, (
            f"{_id(path)} defines {found}: a Test* class without test_ methods; pytest tries "
            "to collect it. Rename it (for example Fake*)"
        )
