import ast
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHECKED_FOLDERS = [PROJECT_ROOT / "src" / "search_api", PROJECT_ROOT / "tests" / "_support"]
MODULES = sorted(path for folder in CHECKED_FOLDERS for path in folder.rglob("*.py"))
# Functions whose signature a framework fixes, so they keep positional parameters.
# Key: "<file relative to the project root>::<qualified name>". Value: the reason.
# Dunder methods (`__eq__`, `__aexit__`) are always allowed: Python calls them positionally.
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
}
RULE = (
    "every function and method takes only keyword-only parameters: put '*' right after "
    "self/cls (or first in a plain function) and pass keywords at the call site, for example "
    "'async def get(self, *, client_id: ClientId, transaction: Transaction)' and "
    "'await self._client_repository.get(client_id=command.client_id, transaction=transaction)'. "
    "If a framework fixes the signature, add the function to EXCEPTIONS in "
    "tests/architecture/test_keyword_only.py with the reason"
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


def _key(*, path: Path, name: str) -> str:
    return f"{path.relative_to(PROJECT_ROOT)}::{name}"


def _violations(*, path: Path) -> list[str]:
    """Return '<key> (line N): [parameters]' for every function with positional parameters."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    violations: list[str] = []
    for name, function, is_method in _functions(node=tree, prefix="", in_class=False):
        positional = _positional_parameters(function=function, is_method=is_method)
        is_dunder = function.name.startswith("__") and function.name.endswith("__")
        key = _key(path=path, name=name)
        if positional and not is_dunder and key not in EXCEPTIONS:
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


def _id(path: Path) -> str:
    return str(path.relative_to(PROJECT_ROOT))


class TestKeywordOnly:
    def test_finds_source_files(self) -> None:
        assert any(path.is_relative_to(CHECKED_FOLDERS[0]) for path in MODULES)
        assert any(path.is_relative_to(CHECKED_FOLDERS[1]) for path in MODULES)

    @pytest.mark.parametrize("path", MODULES, ids=_id)
    def test_parameters_are_keyword_only(self, path: Path) -> None:
        violations = _violations(path=path)

        assert not violations, f"positional parameters in {violations}; {RULE}"

    def test_every_exception_is_still_needed(self) -> None:
        stale = sorted(set(EXCEPTIONS) - _functions_with_positional_parameters())

        assert not stale, (
            f"EXCEPTIONS lists {stale}, but these functions do not exist or have no positional "
            "parameters; remove them from EXCEPTIONS"
        )
