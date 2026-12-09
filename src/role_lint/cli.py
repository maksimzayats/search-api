"""`uv run lint`: run the role check with settings from `[tool.role-lint]` in pyproject.toml."""

import sys
import tomllib
from pathlib import Path

from role_lint.checker import RoleChecker


def main() -> int:
    """Run the check from the current directory. Return 1 if there are violations."""
    config = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["tool"]["role-lint"]
    source_root = Path(config["source-root"])
    package: str = config["package"]
    checker = RoleChecker(
        source_root=source_root,
        package_dir=source_root.joinpath(*package.split(".")),
        foundation_package=config["foundation-package"],
    )
    violations = checker.check()
    for violation in violations:
        print(violation)  # noqa: T201
    if violations:
        print(f"Found {len(violations)} role violation(s).")  # noqa: T201
        return 1
    print("Role check passed.")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
