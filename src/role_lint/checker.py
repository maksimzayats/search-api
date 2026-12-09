"""AST check: every app class inherits exactly one foundation role and ends with its name.

A role is any top-level class in the foundation package. A class "has" a role if the
role is one of its bases, directly or through other project classes. The checker only
reads source code; it never imports it.
"""

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, kw_only=True, slots=True)
class Violation:
    """One lint error, printed as `path:line: CODE message`."""

    path: Path
    line: int
    code: str
    message: str

    def __str__(self) -> str:
        """Format the violation like other linters do."""
        return f"{self.path}:{self.line}: {self.code} {self.message}"


@dataclass(frozen=True, kw_only=True, slots=True)
class _ClassInfo:
    qualname: str
    name: str
    path: Path
    line: int
    bases: tuple[str, ...]


@dataclass(kw_only=True, slots=True)
class RoleChecker:
    """Check role inheritance and name suffixes for all classes under `package_dir`.

    `source_root` is the import root (for `src/search_api` it is `src`).
    `foundation_package` is the dotted name of the package that defines the roles.
    """

    source_root: Path
    package_dir: Path
    foundation_package: str
    _classes: dict[str, _ClassInfo] = field(default_factory=dict[str, _ClassInfo])

    def check(self) -> list[Violation]:
        """Return all violations, sorted by file and line."""
        self._classes = {info.qualname: info for info in self._collect_classes()}
        roles = {
            qualname
            for qualname in self._classes
            if self._is_in_package(qualname.rpartition(".")[0], self.foundation_package)
        }
        violations = [
            violation
            for info in self._classes.values()
            if info.qualname not in roles
            for violation in self._check_class(info=info, roles=roles)
        ]
        return sorted(violations, key=lambda violation: (str(violation.path), violation.line))

    def _check_class(self, *, info: _ClassInfo, roles: set[str]) -> list[Violation]:
        found = sorted(self._roles_of(qualname=info.qualname, roles=roles, seen=set()))
        if not found:
            return [
                Violation(
                    path=info.path,
                    line=info.line,
                    code="ROLE001",
                    message=f"class {info.name!r} does not inherit from a foundation role "
                    f"({', '.join(sorted(r.rpartition('.')[2] for r in roles))})",
                ),
            ]
        names = [role.rpartition(".")[2] for role in found]
        if len(names) > 1:
            return [
                Violation(
                    path=info.path,
                    line=info.line,
                    code="ROLE002",
                    message=f"class {info.name!r} inherits from more than one role: "
                    f"{', '.join(names)}",
                ),
            ]
        if not info.name.endswith(names[0]):
            return [
                Violation(
                    path=info.path,
                    line=info.line,
                    code="ROLE003",
                    message=f"class {info.name!r} has role {names[0]!r}, "
                    f"so its name must end with {names[0]!r}",
                ),
            ]
        return []

    def _roles_of(self, *, qualname: str, roles: set[str], seen: set[str]) -> set[str]:
        if qualname in roles:
            return {qualname}
        info = self._classes.get(qualname)
        if info is None or qualname in seen:
            return set()
        seen.add(qualname)
        result: set[str] = set()
        for base in info.bases:
            result |= self._roles_of(qualname=base, roles=roles, seen=seen)
        return result

    def _collect_classes(self) -> Iterator[_ClassInfo]:
        for path in sorted(self.package_dir.rglob("*.py")):
            module = ".".join(path.relative_to(self.source_root).with_suffix("").parts)
            module = module.removesuffix(".__init__")
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            class_nodes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
            aliases = self._import_aliases(tree=tree, module=module, path=path) | {
                node.name: f"{module}.{node.name}" for node in class_nodes
            }
            for node in class_nodes:
                yield _ClassInfo(
                    qualname=f"{module}.{node.name}",
                    name=node.name,
                    path=path,
                    line=node.lineno,
                    bases=tuple(self._resolve(expr=base, aliases=aliases) for base in node.bases),
                )

    @staticmethod
    def _import_aliases(*, tree: ast.Module, module: str, path: Path) -> dict[str, str]:
        aliases: dict[str, str] = {}
        package = module if path.name == "__init__.py" else module.rpartition(".")[0]
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parent = package.split(".")[: len(package.split(".")) - node.level + 1]
                    base = ".".join([*parent, base] if base else parent)
                for name in node.names:
                    aliases[name.asname or name.name] = f"{base}.{name.name}"
            elif isinstance(node, ast.Import):
                for name in node.names:
                    if name.asname:
                        aliases[name.asname] = name.name
                    else:
                        top = name.name.split(".")[0]
                        aliases[top] = top
        return aliases

    @classmethod
    def _resolve(cls, *, expr: ast.expr, aliases: dict[str, str]) -> str:
        if isinstance(expr, ast.Subscript):  # Generic base, e.g. Controller[APIRouter].
            return cls._resolve(expr=expr.value, aliases=aliases)
        if isinstance(expr, ast.Name):
            return aliases.get(expr.id, expr.id)
        if isinstance(expr, ast.Attribute):
            return f"{cls._resolve(expr=expr.value, aliases=aliases)}.{expr.attr}"
        return ast.unparse(expr)

    @staticmethod
    def _is_in_package(module: str, package: str) -> bool:
        return module == package or module.startswith(f"{package}.")
