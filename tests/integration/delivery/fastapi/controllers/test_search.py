import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    EMBEDDING_DIMENSIONS,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_repository import (
    PostgresDocumentChunkRepository,
)
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import (
    Embedding,
    EmbeddingModelName,
    EmbeddingText,
    SearchText,
)
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from tests._support.api_client_factory import ApiClientFactory

K = 60
# Axes of the fake embedding space. A document's vector mixes them; the query uses one.
ADDRESS_AXIS = 0
INVESTMENT_AXIS = 1
OTHER_AXIS = 2
CREATED_AT = datetime(2026, 3, 14, 9, 30, tzinfo=UTC)

UTILITY_BILL_TITLE = "Utility bill, March 2026"
UTILITY_BILL_SUMMARY = "Electricity bill for a London flat; usable as proof of address."
UTILITY_BILL_CONTENT = (
    "Electricity bill. Supply address: 12 Baker Street, London. Amount due: 84.20 GBP."
)
PASSPORT_TITLE = "Passport copy"
PASSPORT_SUMMARY = "Copy of the client's UK passport; proof of identity."
PASSPORT_CONTENT = "Passport number 123456789. Name: John Doe. Nationality: British."
PORTFOLIO_TITLE = "Portfolio review 2026"
PORTFOLIO_SUMMARY = "Annual review of the client's investments; needed for the risk profile."
PORTFOLIO_CONTENT = "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%."


def _vector(*, weights: dict[int, float]) -> Embedding:
    """Return a 384-dimension unit vector with the given weights on the given axes."""
    length = math.sqrt(sum(weight * weight for weight in weights.values()))
    return tuple(weights.get(axis, 0.0) / length for axis in range(EMBEDDING_DIMENSIONS))


@dataclass(kw_only=True, slots=True)
class FakeEmbeddingGateway(EmbeddingGateway):
    query_embedding: Embedding
    received_queries: list[EmbeddingText] = field(default_factory=list)

    async def warm_up(self) -> None:
        return None

    def model_name(self) -> EmbeddingModelName:
        return "fake-embedding-model"

    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        return [self.query_embedding for _ in texts]

    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        self.received_queries.append(text)
        return self.query_embedding


@dataclass(kw_only=True, slots=True)
class FakeRerankerGateway(RerankerGateway):
    """Scores a passage by the title it starts with; unknown titles score 0."""

    scores_by_title: dict[str, RerankScore] = field(default_factory=dict)
    timed_out: bool = False
    received_passages: list[RerankText] = field(default_factory=list)

    async def warm_up(self) -> None:
        return None

    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
    ) -> list[RerankScore] | None:
        del query
        self.received_passages.extend(passages)
        if self.timed_out:
            return None
        return [self._score(passage=passage) for passage in passages]

    def _score(self, *, passage: RerankText) -> RerankScore:
        for title, score in self.scores_by_title.items():
            if passage.startswith(title):
                return score
        return 0.0


async def _add_client(
    *,
    transaction_factory: TransactionFactory,
    first_name: str = "John",
    last_name: str = "Doe",
    email: str = "john.doe@neviswealth.com",
    description: str | None = None,
) -> ClientEntity:
    client = ClientEntity(
        id=uuid4(),
        first_name=first_name,
        last_name=last_name,
        email=email,
        description=description,
    )
    async with transaction_factory.begin() as transaction:
        await PostgresClientRepository().add(client=client, transaction=transaction)
    return client


async def _add_document(  # noqa: PLR0913  One keyword per stored field reads best here.
    *,
    transaction_factory: TransactionFactory,
    client: ClientEntity,
    title: str,
    summary: str | None,
    content: str,
    embedding: Embedding,
) -> DocumentEntity:
    """Store a document with one chunk (its whole content) and the given chunk embedding."""
    document = DocumentEntity(
        id=uuid4(),
        client_id=client.id,
        title=title,
        content=content,
        summary=summary,
        created_at=CREATED_AT,
    )
    chunk = DocumentChunkEntity(
        id=uuid4(),
        document_id=document.id,
        client_id=client.id,
        chunk_index=0,
        content=content,
        embedding=embedding,
        embedding_model="fake-embedding-model",
    )
    async with transaction_factory.begin() as transaction:
        await PostgresDocumentRepository().add(document=document, transaction=transaction)
        await PostgresDocumentChunkRepository().add_many(chunks=[chunk], transaction=transaction)
    return document


async def _add_identity_documents(
    *,
    transaction_factory: TransactionFactory,
    client: ClientEntity,
) -> None:
    """Store a utility bill, a passport, and a portfolio review for the client."""
    await _add_document(
        transaction_factory=transaction_factory,
        client=client,
        title=UTILITY_BILL_TITLE,
        summary=UTILITY_BILL_SUMMARY,
        content=UTILITY_BILL_CONTENT,
        embedding=_vector(weights={ADDRESS_AXIS: 1.0}),
    )
    await _add_document(
        transaction_factory=transaction_factory,
        client=client,
        title=PASSPORT_TITLE,
        summary=PASSPORT_SUMMARY,
        content=PASSPORT_CONTENT,
        embedding=_vector(weights={ADDRESS_AXIS: 0.5, OTHER_AXIS: 1.0}),
    )
    await _add_document(
        transaction_factory=transaction_factory,
        client=client,
        title=PORTFOLIO_TITLE,
        summary=PORTFOLIO_SUMMARY,
        content=PORTFOLIO_CONTENT,
        embedding=_vector(weights={INVESTMENT_AXIS: 1.0}),
    )


def _titles(*, hits: list[dict[str, object]]) -> list[object]:
    return [hit["document"]["title"] for hit in hits if isinstance(hit["document"], dict)]


class TestSearchClients:
    async def test_finds_client_by_email_domain(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_client(
            transaction_factory=transaction_factory,
            first_name="Jane",
            last_name="Roe",
            email="jane.roe@example.com",
        )
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={OTHER_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "NevisWealth"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [
            {
                "type": "client",
                "score": 1.0,
                "matched_by": ["trigram"],
                "matched_field": "email",
                "client": {
                    "id": str(john.id),
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@neviswealth.com",
                },
                "document": None,
            },
        ]

    @pytest.mark.parametrize(
        ("text", "matched_field"),
        [
            pytest.param("NevisWelth", "email", id="email-typo"),
            pytest.param("Jon Doe", "name", id="name-typo"),
            pytest.param("enginer", "description", id="description-typo"),
        ],
    )
    async def test_finds_client_despite_a_typo(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
        text: str,
        matched_field: str,
    ) -> None:
        john = await _add_client(
            transaction_factory=transaction_factory,
            description="Retired engineer. Prefers low-risk ETFs.",
        )
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={OTHER_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": text})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        assert [hit["client"]["id"] for hit in hits] == [str(john.id)]
        assert hits[0]["matched_field"] == matched_field
        assert 0.5 <= hits[0]["score"] < 1.0  # noqa: PLR2004  min_client_score is 0.5.

    async def test_limit_keeps_the_best_hits(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        exact = await _add_client(transaction_factory=transaction_factory)
        await _add_client(
            transaction_factory=transaction_factory,
            first_name="Jane",
            last_name="Roe",
            email="jane.roe@neviswelth.com",
        )
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={OTHER_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "NevisWealth", "limit": 1})

        assert response.status_code == status.HTTP_200_OK
        assert [hit["client"]["id"] for hit in response.json()] == [str(exact.id)]


class TestSearchDocuments:
    async def test_address_proof_finds_utility_bill_first_and_not_portfolio(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_identity_documents(transaction_factory=transaction_factory, client=john)
        reranker_gateway = FakeRerankerGateway(
            scores_by_title={UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3, PORTFOLIO_TITLE: 0.01},
        )
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(reranker_gateway, provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        assert [hit["type"] for hit in hits] == ["document", "document"]
        assert _titles(hits=hits) == [UTILITY_BILL_TITLE, PASSPORT_TITLE]
        assert [hit["score"] for hit in hits] == [0.85, 0.3]
        assert (
            f"{UTILITY_BILL_TITLE}\n\n{UTILITY_BILL_SUMMARY}\n\n{UTILITY_BILL_CONTENT}"
            in reranker_gateway.received_passages
        )

    async def test_document_found_by_both_retrievers_ranks_higher(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        # Vector rank 1, no full-text match.
        await _add_document(
            transaction_factory=transaction_factory,
            client=john,
            title="Payout notice",
            summary=None,
            content="Quarterly payout of 1,200 GBP to the client's account.",
            embedding=_vector(weights={INVESTMENT_AXIS: 1.0}),
        )
        # Vector rank 2 and full-text rank 1.
        await _add_document(
            transaction_factory=transaction_factory,
            client=john,
            title="Dividend statement",
            summary=None,
            content="Dividend paid on the client's equities in March.",
            embedding=_vector(weights={INVESTMENT_AXIS: 0.6, OTHER_AXIS: 0.8}),
        )
        container.add_instance(SearchSettings.model_construct(reranker_enabled=False))
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={INVESTMENT_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "dividend"})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        assert _titles(hits=hits) == ["Dividend statement", "Payout notice"]
        assert [hit["matched_by"] for hit in hits] == [["full_text", "vector"], ["vector"]]
        assert hits[0]["score"] == pytest.approx((1 / (K + 1) + 1 / (K + 2)) * (K + 1) / 2)
        assert hits[1]["score"] == pytest.approx(0.5)

    async def test_nonsense_query_returns_empty_list(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_identity_documents(transaction_factory=transaction_factory, client=john)
        reranker_gateway = FakeRerankerGateway()  # The reranker gives every passage 0.
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={OTHER_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(reranker_gateway, provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "xqzv blorf"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []
        assert len(reranker_gateway.received_passages) == 3  # noqa: PLR2004  The vector list.

    @pytest.mark.parametrize(
        ("min_rerank_score", "expected_titles"),
        [
            pytest.param(0.2, [UTILITY_BILL_TITLE, PASSPORT_TITLE], id="below-cut"),
            pytest.param(0.5, [UTILITY_BILL_TITLE], id="above-cut"),
        ],
    )
    async def test_reranker_cut_removes_weak_hits(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
        min_rerank_score: float,
        expected_titles: list[str],
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_identity_documents(transaction_factory=transaction_factory, client=john)
        container.add_instance(SearchSettings.model_construct(min_rerank_score=min_rerank_score))
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(
            FakeRerankerGateway(scores_by_title={UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3}),
            provides=RerankerGateway,
        )

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        assert _titles(hits=response.json()) == expected_titles

    async def test_reranker_timeout_keeps_rrf_order_and_drops_nothing(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_identity_documents(transaction_factory=transaction_factory, client=john)
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(timed_out=True), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        # Full-text: only the bill contains "address". Vector: bill, passport, portfolio.
        assert _titles(hits=hits) == [UTILITY_BILL_TITLE, PASSPORT_TITLE, PORTFOLIO_TITLE]
        assert hits[0]["matched_by"] == ["full_text", "vector"]
        assert [hit["score"] for hit in hits] == pytest.approx(
            [
                (1 / (K + 1) + 1 / (K + 1)) * (K + 1) / 2,
                (1 / (K + 2)) * (K + 1) / 2,
                (1 / (K + 3)) * (K + 1) / 2,
            ],
        )

    async def test_document_hit_carries_owner_and_document(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        jane = await _add_client(
            transaction_factory=transaction_factory,
            first_name="Jane",
            last_name="Roe",
            email="jane.roe@example.com",
        )
        bill = await _add_document(
            transaction_factory=transaction_factory,
            client=jane,
            title=UTILITY_BILL_TITLE,
            summary=UTILITY_BILL_SUMMARY,
            content=UTILITY_BILL_CONTENT,
            embedding=_vector(weights={ADDRESS_AXIS: 1.0}),
        )
        container.add_instance(SearchSettings.model_construct())
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(
            FakeRerankerGateway(scores_by_title={UTILITY_BILL_TITLE: 0.85}),
            provides=RerankerGateway,
        )

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "electricity"})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [
            {
                "type": "document",
                "score": 0.85,
                "matched_by": ["full_text", "vector"],
                "matched_field": None,
                "client": {
                    "id": str(jane.id),
                    "first_name": "Jane",
                    "last_name": "Roe",
                    "email": "jane.roe@example.com",
                },
                "document": {
                    "id": str(bill.id),
                    "title": UTILITY_BILL_TITLE,
                    "created_at": "2026-03-14T09:30:00Z",
                    "summary": UTILITY_BILL_SUMMARY,
                    "snippet": UTILITY_BILL_CONTENT,
                },
            },
        ]

    async def test_snippet_is_the_start_of_a_long_chunk(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        content = "Electricity used at 12 Baker Street,\nLondon. " * 20
        await _add_document(
            transaction_factory=transaction_factory,
            client=john,
            title=UTILITY_BILL_TITLE,
            summary=None,
            content=content,
            embedding=_vector(weights={ADDRESS_AXIS: 1.0}),
        )
        container.add_instance(SearchSettings.model_construct(reranker_enabled=False))
        container.add_instance(
            FakeEmbeddingGateway(query_embedding=_vector(weights={ADDRESS_AXIS: 1.0})),
            provides=EmbeddingGateway,
        )
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "electricity"})

        assert response.status_code == status.HTTP_200_OK
        snippet = response.json()[0]["document"]["snippet"]
        assert snippet.startswith("Electricity used at 12 Baker Street, London. Electricity")
        assert snippet.endswith("...")
        assert len(snippet) <= 303  # noqa: PLR2004  300 characters and "...".
        assert "\n" not in snippet

    async def test_vector_search_off_does_not_embed_the_query(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        john = await _add_client(transaction_factory=transaction_factory)
        await _add_identity_documents(transaction_factory=transaction_factory, client=john)
        embedding_gateway = FakeEmbeddingGateway(query_embedding=_vector(weights={0: 1.0}))
        container.add_instance(
            SearchSettings.model_construct(vector_search_enabled=False, reranker_enabled=False),
        )
        container.add_instance(embedding_gateway, provides=EmbeddingGateway)
        container.add_instance(FakeRerankerGateway(), provides=RerankerGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        assert _titles(hits=hits) == [UTILITY_BILL_TITLE]
        assert hits[0]["matched_by"] == ["full_text"]
        assert hits[0]["score"] == 1.0
        assert embedding_gateway.received_queries == []


class TestSearchValidation:
    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({}, id="missing"),
            pytest.param({"q": "   "}, id="blank"),
            pytest.param({"q": "x", "limit": 0}, id="limit-zero"),
            pytest.param({"q": "x", "limit": 51}, id="limit-too-big"),
        ],
    )
    async def test_invalid_query_returns_422(
        self,
        api_client_factory: ApiClientFactory,
        params: dict[str, str],
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params=params)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
