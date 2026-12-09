from pathlib import Path
from textwrap import dedent

from role_lint.checker import RoleChecker

FOUNDATION = {
    "use_case.py": "class UseCase:\n    pass\n",
    "repository.py": "class Repository:\n    pass\n",
}


def _checker(tmp_path: Path, files: dict[str, str]) -> RoleChecker:
    for relative, source in {
        **{f"app/foundation/{name}": text for name, text in FOUNDATION.items()},
        **files,
    }.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(source), encoding="utf-8")
    return RoleChecker(
        source_root=tmp_path,
        package_dir=tmp_path / "app",
        foundation_package="app.foundation",
    )


class TestRoleChecker:
    def test_accepts_direct_and_indirect_roles(self, tmp_path: Path) -> None:
        checker = _checker(
            tmp_path,
            {
                "app/ports.py": """
                    from app.foundation.repository import Repository

                    class ClientRepository(Repository): ...
                """,
                "app/adapters.py": """
                    from app.ports import ClientRepository

                    class InMemoryClientRepository(ClientRepository): ...
                """,
            },
        )

        assert checker.check() == []

    def test_reports_missing_role_two_roles_and_wrong_suffix(self, tmp_path: Path) -> None:
        checker = _checker(
            tmp_path,
            {
                "app/bad.py": """
                    from app.foundation.repository import Repository
                    from app.foundation.use_case import UseCase

                    class Helper: ...

                    class Mixed(UseCase, Repository): ...

                    class CreateClient(UseCase): ...
                """,
            },
        )

        assert [(v.code, v.line) for v in checker.check()] == [
            ("ROLE001", 5),
            ("ROLE002", 7),
            ("ROLE003", 9),
        ]

    def test_project_source_follows_the_rules(self) -> None:
        checker = RoleChecker(
            source_root=Path("src"),
            package_dir=Path("src/search_api"),
            foundation_package="search_api.foundation",
        )

        assert checker.check() == []
