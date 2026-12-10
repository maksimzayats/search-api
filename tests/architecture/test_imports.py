import ast
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
PACKAGE = "search_api"
MODULES = sorted((SOURCE_ROOT / PACKAGE).rglob("*.py"))
# A layer may import only from itself and the layers before it.
# Top-level modules such as `search_api.__main__` are the composition root (last layer).
LAYERS = ["foundation", "core", "delivery", "ioc"]
COMPOSITION_ROOT = len(LAYERS)
# A scope in core may import only from itself and the scopes before it, so no two scopes
# depend on each other.
SCOPES = ["shared", "clients", "search"]
WEB_FRAMEWORKS = {"fastapi", "starlette", "uvicorn"}
FRAMEWORK_FREE_LAYERS = {"foundation", "core"}
DATABASE_LIBRARIES = {"sqlalchemy", "asyncpg", "pgvector"}
DATABASE_FOLDER = ("infrastructure", "postgres")


def _module_name(*, path: Path) -> str:
    return ".".join(path.relative_to(SOURCE_ROOT).with_suffix("").parts).removesuffix(".__init__")


def _layer(*, module: str) -> int:
    parts = module.split(".")
    return LAYERS.index(parts[1]) if len(parts) > 1 and parts[1] in LAYERS else COMPOSITION_ROOT


def _scope(*, module: str) -> int | None:
    """Return the index of the core scope of a module, or None outside core."""
    parts = module.split(".")
    if len(parts) < 3 or parts[1] != "core":  # noqa: PLR2004  search_api.core.<scope>
        return None
    return SCOPES.index(parts[2])


CORE_MODULES = [path for path in MODULES if _scope(module=_module_name(path=path)) is not None]


FRAMEWORK_FREE_MODULES = [
    path
    for path in MODULES
    if path.relative_to(SOURCE_ROOT / PACKAGE).parts[0] in FRAMEWORK_FREE_LAYERS
]


def _in_database_folder(*, path: Path) -> bool:
    """Return True if the file lies inside an `infrastructure/postgres` folder."""
    parts = path.relative_to(SOURCE_ROOT).parts
    return any(parts[i : i + 2] == DATABASE_FOLDER for i in range(len(parts) - 1))


def _imports(*, path: Path) -> list[tuple[str, int]]:
    """Return (imported module, line) for every absolute import in the file."""
    found: list[tuple[str, int]] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [(alias.name, node.lineno) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.append((node.module, node.lineno))
    return found


def _id(*, path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT))


MODULE_CASES = [pytest.param(path, id=_id(path=path)) for path in MODULES]
CORE_MODULE_CASES = [pytest.param(path, id=_id(path=path)) for path in CORE_MODULES]
FRAMEWORK_FREE_MODULE_CASES = [
    pytest.param(path, id=_id(path=path)) for path in FRAMEWORK_FREE_MODULES
]


class TestImports:
    def test_finds_source_files(self) -> None:
        assert len(MODULES) > 1
        assert FRAMEWORK_FREE_MODULES
        assert any(_in_database_folder(path=path) for path in MODULES)

    @pytest.mark.parametrize("path", CORE_MODULE_CASES)
    def test_core_scopes_import_only_earlier_scopes(self, path: Path) -> None:
        module = _module_name(path=path)
        scope = _scope(module=module)
        found = [
            f"{imported} (line {line})"
            for imported, line in _imports(path=path)
            if (imported_scope := _scope(module=imported)) is not None
            and scope is not None
            and imported_scope > scope
        ]

        assert not found, (
            f"{module} imports {found}; core scopes import only "
            f"{' <- '.join(SCOPES)} (a later scope may import an earlier one)"
        )

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_imports_follow_layer_order(self, path: Path) -> None:
        module = _module_name(path=path)
        found = [
            f"{imported} (line {line})"
            for imported, line in _imports(path=path)
            if imported.split(".")[0] == PACKAGE and _layer(module=imported) > _layer(module=module)
        ]

        assert not found, (
            f"{module} imports {found}; imports go only "
            f"{' -> '.join(LAYERS)} -> __main__ (an outer layer may import an inner one)"
        )

    @pytest.mark.parametrize("path", FRAMEWORK_FREE_MODULE_CASES)
    def test_inner_layers_do_not_import_web_frameworks(self, path: Path) -> None:
        module = _module_name(path=path)
        found = [
            f"{imported} (line {line})"
            for imported, line in _imports(path=path)
            if imported.split(".")[0] in WEB_FRAMEWORKS
        ]

        assert not found, f"{module} imports {found}; foundation and core never import fastapi"

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_only_postgres_infrastructure_imports_database_libraries(self, path: Path) -> None:
        module = _module_name(path=path)
        found = [
            f"{imported} (line {line})"
            for imported, line in _imports(path=path)
            if imported.split(".")[0] in DATABASE_LIBRARIES
        ]
        allowed = _in_database_folder(path=path)

        assert allowed or not found, (
            f"{module} imports {found}; only modules in */infrastructure/postgres/ (and "
            "migrations/) may import sqlalchemy, asyncpg, or pgvector. Entities, use cases, "
            "and ports stay free of the database library"
        )

    @pytest.mark.parametrize("path", MODULE_CASES)
    def test_project_imports_use_from_import(self, path: Path) -> None:
        found: list[str] = []
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found += [
                    f"import {alias.name} (line {node.lineno})"
                    for alias in node.names
                    if alias.name.split(".")[0] == PACKAGE
                ]
            elif isinstance(node, ast.ImportFrom) and node.level:
                found.append(
                    f"relative import from {'.' * node.level}{node.module or ''} "
                    f"(line {node.lineno})"
                )

        assert not found, (
            f"{_module_name(path=path)} uses {found}; import project code only as "
            f"'from {PACKAGE}.<module> import <Name>' so the architecture tests can check it"
        )
