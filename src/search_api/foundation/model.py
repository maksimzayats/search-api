class Model:
    """Role: ORM table mapping. Lives only in `infrastructure/postgres`.

    A Model is a storage row, not an entity. Repositories map Models to entities and back;
    use cases never see a Model.
    """

    __slots__ = ()
