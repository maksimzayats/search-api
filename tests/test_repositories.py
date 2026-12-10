import asyncio
from uuid import uuid4

import pytest

from search_api.database import ClientRow, Database
from search_api.repositories import ClientRepository, DocumentRepository, EmailAlreadyExistsError
from tests.support import add_client, add_document, unit_vector


class WriteFailedError(Exception):
    pass


async def _add_then_fail(*, database: Database, client: ClientRow) -> None:
    async with database.transaction() as session:
        session.add(client)
        await session.flush()
        raise WriteFailedError


class TestDatabase:
    async def test_an_error_rolls_the_transaction_back(self, database: Database) -> None:
        client = ClientRow(
            id=uuid4(),
            first_name="John",
            last_name="Doe",
            email="john.doe@neviswealth.com",
            social_links=[],
        )

        with pytest.raises(WriteFailedError):
            await _add_then_fail(database=database, client=client)

        async with database.transaction() as session:
            assert await session.get(ClientRow, client.id) is None


class TestClientRepository:
    async def test_exists_only_for_a_stored_client(self, clients: ClientRepository) -> None:
        john = await add_client(clients=clients)

        assert await clients.exists(client_id=john.id)
        assert not await clients.exists(client_id=uuid4())

    async def test_two_adds_with_the_same_email_at_once_store_one_client(
        self,
        clients: ClientRepository,
    ) -> None:
        outcomes = await asyncio.gather(
            add_client(clients=clients, email="john.doe@neviswealth.com"),
            add_client(clients=clients, email="John.Doe@NevisWealth.com"),
            return_exceptions=True,
        )

        assert sorted(type(outcome) is EmailAlreadyExistsError for outcome in outcomes) == [
            False,
            True,
        ]

    async def test_search_scores_the_best_field_and_skips_weak_matches(
        self,
        clients: ClientRepository,
    ) -> None:
        john = await add_client(clients=clients, email="john.doe@neviswealth.com")
        await add_client(
            clients=clients, first_name="Jane", last_name="Roe", email="jr@example.com"
        )

        matches = await clients.search(query="NevisWealth", limit=10)

        assert [(client.id, similarity) for client, similarity in matches] == [(john.id, 1.0)]

    @pytest.mark.parametrize(
        "query",
        [
            pytest.param("Doe", id="name"),
            pytest.param("neviswealth.com", id="email"),
            pytest.param("low-risk ETFs", id="description"),
        ],
    )
    async def test_search_reads_the_name_the_email_and_the_description(
        self,
        clients: ClientRepository,
        query: str,
    ) -> None:
        john = await add_client(clients=clients, description="Retired. Prefers low-risk ETFs.")

        matches = await clients.search(query=query, limit=10)

        assert [(client.id, similarity) for client, similarity in matches] == [(john.id, 1.0)]

    async def test_search_returns_at_most_the_limit(self, clients: ClientRepository) -> None:
        await add_client(clients=clients, email="john.doe@neviswealth.com")
        await add_client(clients=clients, email="jane.doe@neviswealth.com")

        matches = await clients.search(query="NevisWealth", limit=1)

        assert len(matches) == 1


class TestDocumentRepository:
    async def test_full_text_search_needs_one_query_word_and_puts_more_matches_first(
        self,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        contents = [
            "Billing address: 12 Baker Street.",
            "Proof of address: utility bills.",
            "Portfolio of equities and bonds.",
        ]
        for content in contents:
            await add_document(
                documents=documents,
                client=john,
                title="Note",
                summary=None,
                content=content,
                embedding=unit_vector(weights={0: 1.0}),
            )

        chunks = await documents.search_by_full_text(query="address proof", limit=10)

        assert [chunk.content for chunk in chunks] == [
            "Proof of address: utility bills.",
            "Billing address: 12 Baker Street.",
        ]

    @pytest.mark.parametrize(
        "query",
        [pytest.param("the of and", id="only-stop-words"), pytest.param("!!!", id="no-words")],
    )
    async def test_full_text_search_without_a_real_word_finds_nothing(
        self,
        clients: ClientRepository,
        documents: DocumentRepository,
        query: str,
    ) -> None:
        john = await add_client(clients=clients)
        await add_document(
            documents=documents,
            client=john,
            title="Note",
            summary=None,
            content="The proof of the address.",
            embedding=unit_vector(weights={0: 1.0}),
        )

        chunks = await documents.search_by_full_text(query=query, limit=10)

        assert chunks == []

    async def test_vector_search_returns_the_closest_chunks_first(
        self,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        embeddings = {
            "Far.": unit_vector(weights={1: 1.0}),
            "Close.": unit_vector(weights={0: 0.6, 1: 0.8}),
            "Closest.": unit_vector(weights={0: 1.0}),
        }
        for content, embedding in embeddings.items():
            await add_document(
                documents=documents,
                client=john,
                title="Note",
                summary=None,
                content=content,
                embedding=embedding,
            )

        chunks = await documents.search_by_vector(embedding=unit_vector(weights={0: 1.0}), limit=2)

        assert [chunk.content for chunk in chunks] == ["Closest.", "Close."]

    async def test_a_found_chunk_has_its_document_and_the_owner(
        self,
        clients: ClientRepository,
        documents: DocumentRepository,
    ) -> None:
        john = await add_client(clients=clients)
        bill = await add_document(
            documents=documents,
            client=john,
            title="Utility bill",
            summary=None,
            content="Electricity bill.",
            embedding=unit_vector(weights={0: 1.0}),
        )

        [chunk] = await documents.search_by_full_text(query="electricity", limit=10)

        assert (chunk.document.id, chunk.document.client.id) == (bill.id, john.id)
