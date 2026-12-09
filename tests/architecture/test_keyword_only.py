import ast
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHECKED_FOLDERS = [
    PROJECT_ROOT / "src" / "search_api",
    PROJECT_ROOT / "tests",
    PROJECT_ROOT / "migrations",
]
TESTS_FOLDER = PROJECT_ROOT / "tests"
MODULES = sorted(path for folder in CHECKED_FOLDERS for path in folder.rglob("*.py"))
# Functions whose signature a framework fixes, so they keep positional parameters.
# Key: "<file relative to the project root>::<qualified name>". Value: the reason.
# Always allowed, without an entry here:
# - dunder methods (`__eq__`, `__aexit__`): Python calls them positionally;
# - pytest test functions (`test_*`) and fixtures (`@pytest.fixture`) in tests/: pytest
#   passes every fixture by keyword.
EXCEPTIONS = {
    "src/search_api/__main__.py::lifespan": (
        "Starlette calls the app lifespan positionally: lifespan(app)."
    ),
    "tests/_support/api_client_factory.py::ApiClientFactory._lifespan": (
        "Starlette calls the app lifespan positionally: lifespan(app)."
    ),
    "tests/_support/unstarted_app_lifespan.py::unstarted_app_lifespan": (
        "Starlette calls the app lifespan positionally: lifespan(app)."
    ),
    "migrations/env.py::_run_migrations": (
        "SQLAlchemy's AsyncConnection.run_sync(fn) calls fn(sync_connection) positionally."
    ),
}
RULE = (
    "every function and method takes only keyword-only parameters: put '*' right after "
    "self/cls (or first in a plain function) and pass keywords at the call site, for example "
    "'async def get(self, *, client_id: ClientId, transaction: Transaction)' and "
    "'await self._client_repository.get(client_id=command.client_id, transaction=transaction)'. "
    "If a framework fixes the signature, add the function to EXCEPTIONS in "
    "tests/architecture/test_keyword_only.py with the reason"
)
PARAMETRIZE_RULE = (
    "give each parametrized case its ID with pytest.param(..., id='...'), not with ids=, so "
    "no positional ID callback is needed, for example "
    '\'@pytest.mark.parametrize("params", [pytest.param({}, id="missing")])\''
)

type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


def _functions(
    *,
    node: ast.AST,
    prefix: str,
    in_class: bool,
) -> list[tuple[str, FunctionNode, bool]]:
    """Return (qualified name, function, is a method) for every function inside `node`."""
    found: list[tuple[str, FunctionNode, bool]] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.ClassDef):
            found += _functions(node=child, prefix=f"{prefix}{child.name}.", in_class=True)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = f"{prefix}{child.name}"
            found.append((name, child, in_class))
            found += _functions(node=child, prefix=f"{name}.", in_class=False)
        else:
            found += _functions(node=child, prefix=prefix, in_class=in_class)
    return found


def _positional_parameters(*, function: FunctionNode, is_method: bool) -> list[str]:
    """Return the parameters that a caller can pass by position, without self/cls."""
    names = [argument.arg for argument in function.args.posonlyargs + function.args.args]
    if is_method and names and names[0] in {"self", "cls"}:
        names = names[1:]
    if function.args.vararg is not None:
        names.append(f"*{function.args.vararg.arg}")
    return names


def _is_called_by_pytest(*, path: Path, function: FunctionNode) -> bool:
    """Return True for a pytest test function or fixture: pytest passes fixtures by keyword."""
    if not path.is_relative_to(TESTS_FOLDER):
        return False
    is_test = function.name.startswith("test_")
    is_fixture = any(
        ast.unparse(decorator.func if isinstance(decorator, ast.Call) else decorator)
        in {"pytest.fixture", "fixture"}
        for decorator in function.decorator_list
    )
    return is_test or is_fixture


def _is_dunder(*, function: FunctionNode) -> bool:
    return function.name.startswith("__") and function.name.endswith("__")


def _key(*, path: Path, name: str) -> str:
    return f"{path.relative_to(PROJECT_ROOT)}::{name}"


def _violations(*, path: Path) -> list[str]:
    """Return '<key> (line N): [parameters]' for every function with positional parameters."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    violations: list[str] = []
    for name, function, is_method in _functions(node=tree, prefix="", in_class=False):
        positional = _positional_parameters(function=function, is_method=is_method)
        key = _key(path=path, name=name)
        allowed = (
            _is_dunder(function=function)
            or _is_called_by_pytest(path=path, function=function)
            or key in EXCEPTIONS
        )
        if positional and not allowed:
            violations.append(f"{key} (line {function.lineno}): {positional}")
    return violations


def _functions_with_positional_parameters() -> set[str]:
    return {
        _key(path=path, name=name)
        for path in MODULES
        for name, function, is_method in _functions(
            node=ast.parse(path.read_text(encoding="utf-8")),
            prefix="",
            in_class=False,
        )
        if _positional_parameters(function=function, is_method=is_method)
    }


def _ids_arguments(*, path: Path) -> list[int]:
    """Return the line of every call that passes `ids=`."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and any(keyword.arg == "ids" for keyword in node.keywords)
    ]


MODULE_CASES = [pytest.param(path, id=str(path.relative_to(PROJECT_ROOT))) for path in MODULES]
TEST_MODULE_CASES = [
    pytest.param(path, id=str(path.relative_to(PROJECT_ROOT)))
    for path in MODULES
    if path.is_relative_to(TESTS_FOLDER)
]


class TestKeywordOnly:
    def test_finds_source_files(self) -> None:
        for folder in CHECKED_FOLDERS:
            assert any(path.is_relative_to(folder) for path in MODULES), folder

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_parameters_are_keyword_only(self, path: Path) -> None:
        violations = _violations(path=path)

        assert not violations, f"positional parameters in {violations}; {RULE}"

    def test_every_exception_is_still_needed(self) -> None:
        stale = sorted(set(EXCEPTIONS) - _functions_with_positional_parameters())

        assert not stale, (
            f"EXCEPTIONS lists {stale}, but these functions do not exist or have no positional "
            "parameters; remove them from EXCEPTIONS"
        )

    @pytest.mark.parametrize("path", TEST_MODULE_CASES)
    def test_parametrize_uses_pytest_param_ids(self, path: Path) -> None:
        lines = _ids_arguments(path=path)

        assert not lines, (
            f"{path.relative_to(PROJECT_ROOT)} passes ids= on line(s) {lines}; {PARAMETRIZE_RULE}"
        )
