import pytest
from diwire import Container
from fastapi import status

from search_api.database import ClientRow
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.reranker import Reranker
from search_api.search import MIN_RERANK_SCORE
from tests.support import (
    CREATED_AT,
    FakeEmbedder,
    FakeReranker,
    add_client,
    add_document,
    open_api_client,
    unit_vector,
)

# Axes of the fake embedding space. A document's vector mixes them; a query uses one.
ADDRESS_AXIS = 0
INVESTMENT_AXIS = 1
OTHER_AXIS = 2

UTILITY_BILL_TITLE = "Utility bill, March 2026"
UTILITY_BILL_SUMMARY = "Electricity bill for a London flat; usable as proof of address."
UTILITY_BILL_CONTENT = (
    "Electricity bill. Supply address: 12 Baker Street, London. Amount due: 84.20 GBP."
)
PASSPORT_TITLE = "Passport copy"
PORTFOLIO_TITLE = "Portfolio review 2026"


async def _add_bill_passport_and_portfolio(
    *,
    documents: DocumentRepository,
    client: ClientRow,
) -> None:
    """Store three documents. By vector, the bill is closest to "address", then the passport."""
    await add_document(
        documents=documents,
        client=client,
        title=UTILITY_BILL_TITLE,
        summary=UTILITY_BILL_SUMMARY,
        content=UTILITY_BILL_CONTENT,
        embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
    )
    await add_document(
        documents=documents,
        client=client,
        title=PASSPORT_TITLE,
        summary="Copy of the client's UK passport; proof of identity.",
        content="Passport number 123456789. Name: John Doe. Nationality: British.",
        embedding=unit_vector(weights={ADDRESS_AXIS: 0.5, OTHER_AXIS: 1.0}),
    )
    await add_document(
        documents=documents,
        client=client,
        title=PORTFOLIO_TITLE,
        summary="Annual review of the client's investments; needed for the risk profile.",
        content="The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%.",
        embedding=unit_vector(weights={INVESTMENT_AXIS: 1.0}),
    )


def _titles(*, hits: list[dict[str, dict[str, str]]]) -> list[str]:
    return [hit["document"]["title"] for hit in hits]


class TestSearchClients:
    async def test_finds_a_client_by_a_part_of_the_email(
        self,
        container: Container,
        clients: ClientRepository,
    ) -> None:
        john = await add_client(clients=clients, email="john.doe@neviswealth.com")
        await add_client(
            clients=clients,
            first_name="Jane",
            last_name="Roe",
            email="jane.roe@example.com",
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "NevisWealth"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [
            {
                "type": "client",
                "client": {
                    "id": str(john.id),
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@neviswealth.com",
                    "description": None,
                    "social_links": [],
                },
                "document": None,
            },
        ]

    @pytest.mark.parametrize(
        "query",
        [
            pytest.param("NevisWelth", id="email-typo"),
            pytest.param("Jon Doe", id="name-typo"),
            pytest.param("enginer", id="description-typo"),
        ],
    )
    async def test_finds_a_client_despite_a_typo(
        self,
        container: Container,
        clients: ClientRepository,
        query: str,
    ) -> None:
        john = await add_client(clients=clients, description="Retired engineer. Likes ETFs.")

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": query})

        assert response.status_code == status.HTTP_200_OK
        assert [hit["client"]["id"] for hit in response.json()] == [str(john.id)]

    async def test_the_better_match_comes_first(
        self,
        container: Container,
        clients: ClientRepository,
    ) -> None:
        typo = await add_client(clients=clients, email="jane.roe@neviswelth.com")
        exact = await add_client(clients=clients, email="john.doe@neviswealth.com")

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "NevisWealth"})

        assert response.status_code == status.HTTP_200_OK
        assert [hit["client"]["id"] for hit in response.json()] == [str(exact.id), str(typo.id)]


class TestSearchDocuments:
    async def test_address_proof_finds_the_utility_bill_and_not_the_portfolio(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        await _add_bill_passport_and_portfolio(documents=documents, client=john)
        reranker = FakeReranker(
            scores_by_title={UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3, PORTFOLIO_TITLE: 0.01},
        )
        container.add_instance(
            FakeEmbedder(query_vector=unit_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=Embedder,
        )
        container.add_instance(reranker, provides=Reranker)

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        assert _titles(hits=response.json()) == [UTILITY_BILL_TITLE, PASSPORT_TITLE]
        # The reranker reads title + summary + chunk, like the embedding model.
        assert reranker.received_passages[0] == (
            f"{UTILITY_BILL_TITLE}\n\n{UTILITY_BILL_SUMMARY}\n\n{UTILITY_BILL_CONTENT}"
        )

    async def test_the_reranker_score_decides_the_order(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        await _add_bill_passport_and_portfolio(documents=documents, client=john)
        container.add_instance(
            FakeEmbedder(query_vector=unit_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=Embedder,
        )
        container.add_instance(
            FakeReranker(scores_by_title={UTILITY_BILL_TITLE: 0.3, PASSPORT_TITLE: 0.85}),
            provides=Reranker,
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        assert _titles(hits=response.json()) == [PASSPORT_TITLE, UTILITY_BILL_TITLE]

    async def test_a_document_hit_has_its_owner_and_a_snippet(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        jane = await add_client(
            clients=clients,
            first_name="Jane",
            last_name="Roe",
            email="jane.roe@example.com",
        )
        bill = await add_document(
            documents=documents,
            client=jane,
            title=UTILITY_BILL_TITLE,
            summary=UTILITY_BILL_SUMMARY,
            content=UTILITY_BILL_CONTENT,
            embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        )
        container.add_instance(
            FakeReranker(scores_by_title={UTILITY_BILL_TITLE: 0.85}),
            provides=Reranker,
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "electricity"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [
            {
                "type": "document",
                "client": {
                    "id": str(jane.id),
                    "first_name": "Jane",
                    "last_name": "Roe",
                    "email": "jane.roe@example.com",
                    "description": None,
                    "social_links": [],
                },
                "document": {
                    "id": str(bill.id),
                    "title": UTILITY_BILL_TITLE,
                    "summary": UTILITY_BILL_SUMMARY,
                    "snippet": UTILITY_BILL_CONTENT,
                    "created_at": CREATED_AT.isoformat().replace("+00:00", "Z"),
                },
            },
        ]

    async def test_the_snippet_is_the_start_of_a_long_chunk(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        await add_document(
            documents=documents,
            client=john,
            title=UTILITY_BILL_TITLE,
            summary=None,
            content="Electricity bill.\n" + "word " * 100,
            embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        )
        container.add_instance(
            FakeReranker(scores_by_title={UTILITY_BILL_TITLE: 0.85}),
            provides=Reranker,
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "electricity"})

        assert response.status_code == status.HTTP_200_OK
        [hit] = response.json()
        assert hit["document"]["snippet"] == "Electricity bill. " + "word " * 55 + "word..."

    async def test_the_reranker_score_decides_which_documents_are_hits(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        await _add_bill_passport_and_portfolio(documents=documents, client=john)
        container.add_instance(
            FakeReranker(
                scores_by_title={
                    UTILITY_BILL_TITLE: MIN_RERANK_SCORE,
                    PASSPORT_TITLE: MIN_RERANK_SCORE - 0.01,
                },
            ),
            provides=Reranker,
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        assert _titles(hits=response.json()) == [UTILITY_BILL_TITLE]

    async def test_a_nonsense_query_returns_an_empty_list(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        await _add_bill_passport_and_portfolio(documents=documents, client=john)
        reranker = FakeReranker()  # Every passage scores 0.
        container.add_instance(reranker, provides=Reranker)

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "xqzv blorf"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []
        # Vector search always returns the closest chunks, so the reranker makes the cut.
        assert len(reranker.received_passages) == 3  # noqa: PLR2004  The three documents.

    async def test_without_documents_the_reranker_is_not_called(
        self,
        container: Container,
    ) -> None:
        reranker = FakeReranker()
        container.add_instance(reranker, provides=Reranker)

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []
        assert reranker.received_passages == []


class TestSearchClientsAndDocuments:
    async def test_clients_come_first_then_documents(
        self,
        container: Container,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients, description="Sent a utility bill in March.")
        await add_document(
            documents=documents,
            client=john,
            title=UTILITY_BILL_TITLE,
            summary=UTILITY_BILL_SUMMARY,
            content=UTILITY_BILL_CONTENT,
            embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        )
        container.add_instance(
            FakeReranker(scores_by_title={UTILITY_BILL_TITLE: 0.85}),
            provides=Reranker,
        )

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "utility bill"})

        assert response.status_code == status.HTTP_200_OK
        assert [hit["type"] for hit in response.json()] == ["client", "document"]


class TestSearchValidation:
    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({}, id="no-q"),
            pytest.param({"q": ""}, id="empty-q"),
            pytest.param({"q": "  "}, id="blank-q"),
            pytest.param({"q": "x" * 501}, id="q-too-long"),
        ],
    )
    async def test_invalid_query_returns_422(
        self,
        container: Container,
        params: dict[str, str],
    ) -> None:
        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params=params)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
