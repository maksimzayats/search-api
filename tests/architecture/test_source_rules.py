import ast
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
MODULES = sorted((SOURCE_ROOT / "search_api").rglob("*.py"))
# Module-level functions that may stay functions. Key: "<file relative to src>::<name>".
# Value: the reason. Everything else is a class with a role, registered in the container.
ALLOWED_FUNCTIONS = {
    "search_api/ioc/container.py::create_container": (
        "The composition root builds the container; DI does not exist before it."
    ),
    "search_api/__main__.py::lifespan": "Starlette takes the app lifespan as a function.",
    "search_api/core/shared/infrastructure/postgres/transaction.py::postgres_session": (
        "Pure type check without dependencies, used by every Postgres repository."
    ),
    "search_api/core/shared/infrastructure/postgres/integrity_errors.py::"
    "violated_constraint_name": "Pure function without dependencies.",
}
# Names that say nothing about the thing (wemake-python-styleguide WPS110). `result` and
# `content` stay allowed: they are words of this project (a use case Result, DocumentContent).
VAGUE_NAMES = {
    "data", "value", "values", "item", "items", "obj", "info", "handle", "handler",
    "tmp", "temp", "val", "param", "params",
}  # fmt: skip
# One-letter names that are the standard name of the thing.
SHORT_NAMES = {
    "k": "The RRF constant: named so in the RRF paper and in SEARCH_API_SEARCH_RRF_K.",
    "q": "The search query parameter, named so in TASK.md.",
}
# At most this many noqa comments in src: a new one needs a conscious decision.
NOQA_BUDGET = 5
# Only errors may write their own constructor (to keep the IDs they report).
CONSTRUCTOR_FOLDER = "exceptions"
CONSTRUCTORS = {"__init__", "__post_init__"}


def _tree(*, path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _id(*, path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT))


def _module_functions(*, path: Path) -> list[str]:
    return [
        f"{_id(path=path)}::{node.name}"
        for node in _tree(path=path).body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]


def _bound_names(*, path: Path) -> list[tuple[str, int]]:
    """Return (name, line) of every variable, parameter, and function defined in the file."""
    found: list[tuple[str, int]] = []
    for node in ast.walk(_tree(path=path)):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            found.append((node.id, node.lineno))
        elif isinstance(node, ast.arg):
            found.append((node.arg, node.lineno))
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found.append((node.name, node.lineno))
    return found


def _handwritten_constructors(*, path: Path) -> list[str]:
    return [
        f"{cls.name}.{method.name} (line {method.lineno})"
        for cls in ast.walk(_tree(path=path))
        if isinstance(cls, ast.ClassDef)
        for method in cls.body
        if isinstance(method, ast.FunctionDef) and method.name in CONSTRUCTORS
    ]


MODULE_CASES = [pytest.param(path, id=_id(path=path)) for path in MODULES]


class TestSourceRules:
    def test_finds_source_files(self) -> None:
        assert len(MODULES) > 1

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_no_module_level_functions(self, path: Path) -> None:
        found = [name for name in _module_functions(path=path) if name not in ALLOWED_FUNCTIONS]

        assert not found, (
            f"{found}: write a class with a role and register it in ioc/container.py. A "
            "resource that must be closed is a Resource. If a framework needs a function, add "
            "it to ALLOWED_FUNCTIONS with the reason"
        )

    def test_every_allowed_function_still_exists(self) -> None:
        existing = {name for path in MODULES for name in _module_functions(path=path)}

        stale = sorted(set(ALLOWED_FUNCTIONS) - existing)

        assert not stale, f"ALLOWED_FUNCTIONS lists functions that no longer exist: {stale}"

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_names_say_what_they_hold(self, path: Path) -> None:
        found = [
            f"{name} (line {line})"
            for name, line in _bound_names(path=path)
            if name.lstrip("_") in VAGUE_NAMES or (len(name) == 1 and name not in SHORT_NAMES)
        ]

        assert not found, (
            f"{_id(path=path)} names {found}. Say what the thing is (`description`, "
            "`element`, `child`); see VAGUE_NAMES and SHORT_NAMES"
        )

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_no_del_statements(self, path: Path) -> None:
        lines = [node.lineno for node in ast.walk(_tree(path=path)) if isinstance(node, ast.Delete)]

        assert not lines, (
            f"{_id(path=path)} uses `del` on lines {lines}. It releases nothing that the "
            "garbage collector would not; to mark an unused parameter, drop the parameter"
        )

    def test_noqa_comments_stay_within_budget(self) -> None:
        found = [
            f"{_id(path=path)}:{number}"
            for path in MODULES
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if "# noqa" in line
        ]

        assert len(found) <= NOQA_BUDGET, (
            f"{len(found)} `# noqa` comments in src (budget {NOQA_BUDGET}): {found}. Fix the "
            "code, or raise NOQA_BUDGET with the reason"
        )

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_only_errors_write_constructors(self, path: Path) -> None:
        if CONSTRUCTOR_FOLDER in path.parts:
            return

        found = _handwritten_constructors(path=path)

        assert not found, (
            f"{_id(path=path)} defines {found}. Components are dataclasses: the container "
            "fills their fields, and the constructor does no work. Open resources in a "
            "Resource, and compute in a method"
        )
