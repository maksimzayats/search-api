"""Role base class for Postgres ORM table mappings."""


class Model:
    """Role: ORM table mapping. Lives only in `infrastructure/postgres`.

    A Model is a storage row, not an entity. Repositories map Models to entities and back;
    use cases never see a Model.

    Example:
        `ClientModel` maps the `clients` table (with `social_links: list[str]`) and
        `PostgresClientRepository` converts it to `ClientEntity` (`social_links: tuple[str, ...]`).
    """

    __slots__ = ()
