import asyncio
from uuid import UUID, uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.repositories.client_repository import (
    ClientRepository,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory


def _client(*, email: str = "john.doe@neviswealth.com") -> ClientEntity:
    return ClientEntity(
        id=uuid4(),
        first_name="John",
        last_name="Doe",
        email=email,
        description="Retired engineer. Prefers low-risk ETFs.",
        social_links=("https://www.linkedin.com/in/johndoe",),
    )


async def _add_in_own_transaction(
    *,
    client_repository: ClientRepository,
    client: ClientEntity,
    transaction_factory: TransactionFactory,
) -> ClientEntity:
    async with transaction_factory.begin() as transaction:
        return await client_repository.add(client=client, transaction=transaction)


async def test_get_returns_the_added_client(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    client = _client()
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=client, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        stored = await client_repository.get(client_id=client.id, transaction=transaction)

    assert stored == client


async def test_get_returns_none_for_unknown_id(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    async with transaction_factory.begin() as transaction:
        stored = await client_repository.get(client_id=uuid4(), transaction=transaction)

    assert stored is None


async def test_concurrent_adds_with_the_same_email_store_one_client(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    first = _client(email="john.doe@neviswealth.com")
    second = _client(email="John.Doe@NevisWealth.com")

    outcomes = await asyncio.gather(
        _add_in_own_transaction(
            client_repository=client_repository,
            client=first,
            transaction_factory=transaction_factory,
        ),
        _add_in_own_transaction(
            client_repository=client_repository,
            client=second,
            transaction_factory=transaction_factory,
        ),
        return_exceptions=True,
    )

    assert sorted(type(outcome).__name__ for outcome in outcomes) == [
        "ClientEmailAlreadyExistsError",
        "ClientEntity",
    ]


async def test_add_with_same_email_in_other_case_raises_email_exists(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    async with transaction_factory.begin() as transaction:
        await client_repository.add(
            client=_client(email="john.doe@neviswealth.com"), transaction=transaction
        )

    with pytest.raises(ClientEmailAlreadyExistsError) as error:
        async with transaction_factory.begin() as transaction:
            await client_repository.add(
                client=_client(email="JOHN.DOE@neviswealth.com"),
                transaction=transaction,
            )

    assert error.value.email == "JOHN.DOE@neviswealth.com"


async def test_search_scores_the_best_field_and_skips_weak_matches(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    john = _client(email="john.doe@neviswealth.com")
    jane = ClientEntity(id=uuid4(), first_name="Jane", last_name="Roe", email="jr@example.com")
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=john, transaction=transaction)
        await client_repository.add(client=jane, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text="NevisWealth",
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [(match.client, match.matched_field, match.score) for match in matches] == [
        (john, ClientMatchedFieldEnum.EMAIL, 1.0),
    ]


@pytest.mark.parametrize(
    ("text", "matched_field"),
    [
        pytest.param("Doe", ClientMatchedFieldEnum.NAME, id="name-wins-a-tie-with-email"),
        pytest.param("low-risk ETFs", ClientMatchedFieldEnum.DESCRIPTION, id="description"),
    ],
)
async def test_search_reports_the_matched_field(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
    text: str,
    matched_field: ClientMatchedFieldEnum,
) -> None:
    john = _client()
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=john, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text=text,
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [match.matched_field for match in matches] == [matched_field]


async def test_search_returns_nothing_below_min_score(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=_client(), transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text="xqzv blorf",
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert matches == []


@pytest.mark.parametrize(
    ("first_name", "last_name", "text"),
    [
        pytest.param("Jürgen", "Böttcher", "jurgen bottcher", id="query-without-accents"),
        pytest.param("Jurgen", "Bottcher", "Jürgen Böttcher", id="query-with-accents"),
        pytest.param("Łukasz", "Zieliński", "lukasz zielinski", id="polish-letters"),
        pytest.param("Søren", "Bjerregård", "soren bjerregard", id="danish-letters"),
    ],
)
async def test_search_ignores_accents(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
    first_name: str,
    last_name: str,
    text: str,
) -> None:
    client = ClientEntity(
        id=uuid4(), first_name=first_name, last_name=last_name, email="client@example.com"
    )
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=client, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text=text,
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [(match.client, match.matched_field, match.score) for match in matches] == [
        (client, ClientMatchedFieldEnum.NAME, 1.0),
    ]


async def test_search_puts_a_name_match_before_a_description_match_with_the_same_score(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    # The wife has the lower ID, so only the name rule can put Henrik first.
    wife = ClientEntity(
        id=UUID(int=1),
        first_name="Inês",
        last_name="Carvalho",
        email="ines@example.com",
        description="Architect. Married to Henrik Lindqvist.",
    )
    henrik = ClientEntity(
        id=UUID(int=2), first_name="Henrik", last_name="Lindqvist", email="henrik@example.com"
    )
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=wife, transaction=transaction)
        await client_repository.add(client=henrik, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text="henrik lindqvist",
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [(match.client, match.matched_field, match.score) for match in matches] == [
        (henrik, ClientMatchedFieldEnum.NAME, 1.0),
        (wife, ClientMatchedFieldEnum.DESCRIPTION, 1.0),
    ]


async def test_search_orders_equal_name_matches_by_id(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    edie = ClientEntity(
        id=UUID(int=2), first_name="Edie", last_name="Fallow", email="edie@example.com"
    )
    cian = ClientEntity(
        id=UUID(int=1), first_name="Cian", last_name="Fallow", email="cian@example.com"
    )
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=edie, transaction=transaction)
        await client_repository.add(client=cian, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text="fallow",
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [match.client for match in matches] == [cian, edie]


@pytest.mark.parametrize(
    ("text", "is_name_query"),
    [
        pytest.param("john doe", True, id="full-name"),
        pytest.param("Jhon Doe", True, id="transposed-given-name"),
        pytest.param("Jon Doe", True, id="name-with-a-typo"),
        pytest.param("doe", True, id="last-name"),
        pytest.param("  john   d ", True, id="first-name-and-initial-with-spaces"),
        pytest.param("neviswealth", True, id="email-domain"),
        pytest.param("john doe passport", False, id="name-and-a-document-word"),
        pytest.param("low-risk ETFs", False, id="words-of-the-description"),
    ],
)
async def test_search_tells_a_name_query_from_a_query_with_other_words(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
    text: str,
    is_name_query: bool,  # noqa: FBT001  A parametrized expectation.
) -> None:
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=_client(), transaction=transaction)

    async with transaction_factory.begin() as transaction:
        matches = await client_repository.search_by_trigram(
            text=text,
            min_score=0.5,
            limit=10,
            transaction=transaction,
        )

    assert [match.is_name_query for match in matches] == [is_name_query]


async def test_get_many_returns_known_clients_only(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    john = _client()
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=john, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        clients = await client_repository.get_many(
            client_ids=[john.id, uuid4()],
            transaction=transaction,
        )

    assert clients == [john]
