from datetime import UTC, datetime
from uuid import uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_model import DocumentModel
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.core.shared.transactions.transaction_factory import TransactionFactory


def _document(*, client: ClientEntity | None) -> DocumentEntity:
    """Return a document of `client`, or of a client ID that does not exist (None)."""
    return DocumentEntity(
        id=uuid4(),
        client_id=client.id if client is not None else uuid4(),
        title="Utility bill, March 2026",
        content="Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP.",
        summary="Electricity bill for a London address; usable as proof of address.",
        created_at=datetime(2026, 3, 14, 9, 30, tzinfo=UTC),
    )


class TestPostgresDocumentRepository:
    async def test_add_stores_the_document(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
        document = _document(client=client)
        async with transaction_factory.begin() as transaction:
            await PostgresClientRepository().add(client=client, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            await PostgresDocumentRepository().add(document=document, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            row = await postgres_session(transaction=transaction).get(DocumentModel, document.id)
        assert row is not None
        assert (row.client_id, row.title, row.content, row.summary, row.created_at) == (
            document.client_id,
            document.title,
            document.content,
            document.summary,
            document.created_at,
        )

    async def test_add_for_missing_client_raises_client_not_found(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        document = _document(client=None)

        with pytest.raises(ClientNotFoundError) as error:
            async with transaction_factory.begin() as transaction:
                await PostgresDocumentRepository().add(document=document, transaction=transaction)

        assert error.value.client_id == document.client_id

    async def test_get_returns_the_document(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
        document = _document(client=client)
        async with transaction_factory.begin() as transaction:
            await PostgresClientRepository().add(client=client, transaction=transaction)
            await PostgresDocumentRepository().add(document=document, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            stored = await PostgresDocumentRepository().get(
                document_id=document.id,
                transaction=transaction,
            )

        assert stored == document

    async def test_get_unknown_document_returns_none(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        async with transaction_factory.begin() as transaction:
            stored = await PostgresDocumentRepository().get(
                document_id=uuid4(),
                transaction=transaction,
            )

        assert stored is None

    async def test_get_many_returns_known_documents_only(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
        document = _document(client=client)
        async with transaction_factory.begin() as transaction:
            await PostgresClientRepository().add(client=client, transaction=transaction)
            await PostgresDocumentRepository().add(document=document, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            documents = await PostgresDocumentRepository().get_many(
                document_ids=[document.id, uuid4()],
                transaction=transaction,
            )

        assert documents == [document]
