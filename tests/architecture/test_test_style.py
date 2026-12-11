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
CONTAINER = re.compile(
    r"(^|[._])container(\(\))?$"
)  # container, self._container, create_container()


def _tree(*, path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _id(*, path: Path) -> str:
    return str(path.relative_to(TESTS_ROOT.parent))


def _calls_outside_client_factory(*, node: ast.AST, inside: bool = False) -> list[ast.Call]:
    """Return all calls that are not inside the body of `class ApiClientFactory`."""
    if isinstance(node, ast.ClassDef) and node.name == CLIENT_FACTORY_CLASS:
        inside = True
    found = [node] if isinstance(node, ast.Call) and not inside else []
    for child in ast.iter_child_nodes(node):
        found += _calls_outside_client_factory(node=child, inside=inside)
    return found


def _is_forbidden_call(*, call: ast.Call, resolve_allowed: bool) -> bool:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id in CLIENT_BUILDERS
    if isinstance(func, ast.Attribute):
        if func.attr in CLIENT_BUILDERS:
            return True
        on_container = bool(CONTAINER.search(ast.unparse(func.value)))
        return on_container and func.attr in {"resolve", "aresolve"} and not resolve_allowed
    return False


MOCK_MODULES = ("unittest.mock", "mock", "pytest_mock")
MOCK_FIXTURES = {"monkeypatch", "mocker"}


def _mock_imports(*, tree: ast.Module) -> list[str]:
    plain_imports = [
        f"import {alias.name} (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name.startswith(MOCK_MODULES)
    ]
    from_imports = [
        f"from {node.module} import ... (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module and _imports_mock(node=node)
    ]
    return plain_imports + from_imports


def _imports_mock(*, node: ast.ImportFrom) -> bool:
    module = node.module or ""
    from_unittest = module == "unittest" and "mock" in {alias.name for alias in node.names}
    return module.startswith(MOCK_MODULES) or from_unittest


def _mock_fixtures(*, tree: ast.Module) -> list[str]:
    return [
        f"fixture {arg.arg} (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        for arg in node.args.args + node.args.kwonlyargs
        if arg.arg in MOCK_FIXTURES
    ]


def _patching(*, tree: ast.Module) -> list[str]:
    """Return setattr/delattr calls and assignments to attributes of imported names."""
    imported_names = {
        (alias.asname or alias.name).split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    }
    attribute_calls = [
        f"{ast.unparse(node.func)}() (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) in {"setattr", "delattr"}
    ]
    attribute_assignments = [
        f"patching {ast.unparse(target)} (line {node.lineno})"
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Attribute)
        and isinstance(root := _attribute_root(node=target), ast.Name)
        and root.id in imported_names
    ]
    return attribute_calls + attribute_assignments


def _attribute_root(*, node: ast.Attribute) -> ast.expr:
    """Return `a` for `a.b.c`: the expression that the attribute chain starts from."""
    root: ast.expr = node
    while isinstance(root, ast.Attribute):
        root = root.value
    return root


def _is_fixture(*, decorator: ast.expr) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    return ast.unparse(target) in {"pytest.fixture", "fixture"}


TEST_FILE_CASES = [pytest.param(path, id=_id(path=path)) for path in TEST_FILES]


def test_finds_test_files() -> None:
    assert len(TEST_FILES) > 1


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_builds_app_only_in_api_client_factory(path: Path) -> None:
    tree = _tree(path=path)
    fixture_resolves = {
        id(call)
        for function in tree.body
        if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
        and any(_is_fixture(decorator=decorator) for decorator in function.decorator_list)
        for call in ast.walk(function)
        if isinstance(call, ast.Call)
    }
    found = [
        f"TestClient (line {node.lineno})"
        for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and node.id == "TestClient")
        or (isinstance(node, ast.ImportFrom) and "TestClient" in {a.name for a in node.names})
    ] + [
        f"{ast.unparse(call.func)} (line {call.lineno})"
        for call in _calls_outside_client_factory(node=tree)
        if _is_forbidden_call(
            call=call,
            resolve_allowed=path.is_relative_to(RESOLVE_ALLOWED_DIR)
            or id(call) in fixture_resolves,
        )
    ]

    assert not found, (
        f"{_id(path=path)} uses {found}; open the API client only with the "
        "api_client_factory fixture (TestClient is not used at all)"
    )


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_api_client_is_opened_with_async_with(path: Path) -> None:
    tree = _tree(path=path)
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
        f"{_id(path=path)} calls api_client_factory.create() at {found} without "
        "'async with api_client_factory.create() as api_client:'"
    )


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_no_fixture_named_client(path: Path) -> None:
    found = [
        f"line {node.lineno}"
        for node in ast.walk(_tree(path=path))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name == "client"
        and any(_is_fixture(decorator=decorator) for decorator in node.decorator_list)
    ]

    assert not found, (
        f"{_id(path=path)} defines a 'client' fixture at {found}; use api_client_factory"
    )


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_all_tests_are_plain_functions(path: Path) -> None:
    classes = [
        node.name
        for node in ast.walk(_tree(path=path))
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test")
    ]

    assert not classes, f"{_id(path=path)} defines test classes {classes}; use pytest functions"


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_components_come_from_fixtures(path: Path) -> None:
    roles = ("Service", "UseCase", "Controller", "Repository", "Gateway", "Resource", "Factory")
    constructors = [
        f"{call.func.id} at line {call.lineno}"
        for function in _tree(path=path).body
        if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
        and function.name.startswith("test_")
        for call in ast.walk(function)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Name)
        and call.func.id.endswith(roles)
    ]

    assert not constructors, f"Use a fixture for {constructors} in {_id(path=path)}"


@pytest.mark.parametrize("path", TEST_FILE_CASES)
def test_no_mocks_or_patching(path: Path) -> None:
    tree = _tree(path=path)
    found = _mock_imports(tree=tree) + _mock_fixtures(tree=tree) + _patching(tree=tree)

    assert not found, (
        f"{_id(path=path)} uses {found}; no mocks or patching. Write a fake class that "
        "implements the port and register it with "
        "container.add_instance(fake, provides=Port) before you open the API client"
    )
