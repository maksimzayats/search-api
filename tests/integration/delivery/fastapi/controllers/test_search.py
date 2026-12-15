from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.search.gateways.decider_gateway import DeciderGateway
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.shared.field_types import (
    Embedding,
    EmbeddingModelName,
    EmbeddingText,
    SearchText,
)
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from tests._support.api_client_factory import ApiClientFactory
from tests._support.stored_data import StoredData, default_search_settings, unit_vector

# With both retrievers on, a first place in each gives the maximum fusion score.
RRF_K = 60
FIRST_RANK_SCORE = 1 / (RRF_K + 1)
SECOND_RANK_SCORE = 1 / (RRF_K + 2)
THIRD_RANK_SCORE = 1 / (RRF_K + 3)
MAX_FUSION_SCORE = 2 * FIRST_RANK_SCORE

# Axes of the fake embedding space. A document's vector mixes them; the query uses one.
ADDRESS_AXIS = 0
INVESTMENT_AXIS = 1
OTHER_AXIS = 2
CREATED_AT = datetime(2026, 3, 14, 9, 30, tzinfo=UTC)
# A query embedding far from every stored document: for tests about client search.
NO_DOCUMENT_MATCH = unit_vector(weights={OTHER_AXIS: 1.0})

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
        early_stop: RerankStopDTO | None = None,
    ) -> list[RerankScore] | None:
        if self.timed_out:
            return None
        scores = []
        for passage in passages:
            self.received_passages.append(passage)
            scores.append(self._score(passage=passage))
            if early_stop is not None and early_stop.reached(scores=scores):
                break
        return scores

    def _score(self, *, passage: RerankText) -> RerankScore:
        for title, score in self.scores_by_title.items():
            if passage.startswith(title):
                return score
        return 0.0


@dataclass(kw_only=True, slots=True)
class FakeDeciderGateway(DeciderGateway):
    scores: list[float] | None
    queries: list[str] = field(default_factory=list)
    passages: list[str] = field(default_factory=list)

    async def decide(self, *, query: SearchText, passages: list[RerankText]) -> list[float] | None:
        self.queries.append(query)
        self.passages.extend(passages)
        return self.scores


@dataclass(frozen=True, slots=True, kw_only=True)
class SearchGatewayFactory:
    """Register the fake embedding and reranker gateways, and search settings, on the container."""

    container: Container

    def override_settings(self, **overrides: object) -> None:
        self.container.add_instance(default_search_settings(**overrides))

    def configure_decider(self, *, scores: list[float] | None) -> FakeDeciderGateway:
        decider = FakeDeciderGateway(scores=scores)
        self.container.add_instance(decider, provides=DeciderGateway)
        return decider

    def configure(
        self,
        *,
        query_embedding: Embedding = NO_DOCUMENT_MATCH,
        scores_by_title: dict[str, RerankScore] | None = None,
        timed_out: bool = False,
    ) -> tuple[FakeEmbeddingGateway, FakeRerankerGateway]:
        embedding = FakeEmbeddingGateway(query_embedding=query_embedding)
        reranker = FakeRerankerGateway(scores_by_title=scores_by_title or {}, timed_out=timed_out)
        self.container.add_instance(embedding, provides=EmbeddingGateway)
        self.container.add_instance(reranker, provides=RerankerGateway)
        return embedding, reranker


@pytest.fixture
def search_gateways(container: Container) -> SearchGatewayFactory:
    return SearchGatewayFactory(container=container)


async def _add_document(  # noqa: PLR0913  One keyword per stored field.
    *,
    stored_data: StoredData,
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
    async with stored_data.transaction_factory.begin() as transaction:
        await stored_data.documents.add(document=document, transaction=transaction)
        await stored_data.chunks.add_many(chunks=[chunk], transaction=transaction)
    return document


async def _store_bill_passport_and_portfolio(
    *,
    stored_data: StoredData,
    client: ClientEntity,
) -> None:
    """Store a utility bill, a passport, and a portfolio review for the client."""
    await _add_document(
        stored_data=stored_data,
        client=client,
        title=UTILITY_BILL_TITLE,
        summary=UTILITY_BILL_SUMMARY,
        content=UTILITY_BILL_CONTENT,
        embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
    )
    await _add_document(
        stored_data=stored_data,
        client=client,
        title=PASSPORT_TITLE,
        summary=PASSPORT_SUMMARY,
        content=PASSPORT_CONTENT,
        embedding=unit_vector(weights={ADDRESS_AXIS: 0.5, OTHER_AXIS: 1.0}),
    )
    await _add_document(
        stored_data=stored_data,
        client=client,
        title=PORTFOLIO_TITLE,
        summary=PORTFOLIO_SUMMARY,
        content=PORTFOLIO_CONTENT,
        embedding=unit_vector(weights={INVESTMENT_AXIS: 1.0}),
    )


@pytest.fixture
async def john_with_documents(stored_data: StoredData) -> ClientEntity:
    """John owns a utility bill, a passport and a portfolio review."""
    john = await stored_data.add_client()
    await _store_bill_passport_and_portfolio(stored_data=stored_data, client=john)
    return john


def _titles(*, hits: list[dict[str, object]]) -> list[object]:
    return [hit["document"]["title"] for hit in hits if isinstance(hit["document"], dict)]


async def test_finds_client_by_email_domain(
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    john = await stored_data.add_client()
    await stored_data.add_client(
        first_name="Jane",
        last_name="Roe",
        email="jane.roe@example.com",
    )
    search_gateways.configure()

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
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
    text: str,
    matched_field: str,
) -> None:
    john = await stored_data.add_client(
        description="Retired engineer. Prefers low-risk ETFs.",
    )
    search_gateways.configure()

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": text})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert [hit["client"]["id"] for hit in hits] == [str(john.id)]
    assert hits[0]["matched_field"] == matched_field
    assert 0.5 <= hits[0]["score"] < 1.0  # noqa: PLR2004  The client threshold.


async def test_limit_keeps_the_best_hits(
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    exact = await stored_data.add_client()
    await stored_data.add_client(
        first_name="Jane",
        last_name="Roe",
        email="jane.roe@neviswelth.com",
    )
    search_gateways.configure()

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "NevisWealth", "limit": 1})

    assert response.status_code == status.HTTP_200_OK
    assert [hit["client"]["id"] for hit in response.json()] == [str(exact.id)]


@pytest.mark.usefixtures("john_with_documents")
async def test_address_proof_finds_utility_bill_first_and_not_portfolio(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    _, reranker_gateway = search_gateways.configure(
        scores_by_title={UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3, PORTFOLIO_TITLE: 0.01},
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
    )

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
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    john = await stored_data.add_client()
    # Vector rank 1, no full-text match.
    await _add_document(
        stored_data=stored_data,
        client=john,
        title="Payout notice",
        summary=None,
        content="Quarterly payout of 1,200 GBP to the client's account.",
        embedding=unit_vector(weights={INVESTMENT_AXIS: 1.0}),
    )
    # Vector rank 2 and full-text rank 1.
    await _add_document(
        stored_data=stored_data,
        client=john,
        title="Dividend statement",
        summary=None,
        content="Dividend paid on the client's equities in March.",
        embedding=unit_vector(weights={INVESTMENT_AXIS: 0.6, OTHER_AXIS: 0.8}),
    )
    search_gateways.override_settings(reranker_enabled=False)
    search_gateways.configure(query_embedding=unit_vector(weights={INVESTMENT_AXIS: 1.0}))

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "dividend"})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert _titles(hits=hits) == ["Dividend statement", "Payout notice"]
    assert [hit["matched_by"] for hit in hits] == [["full_text", "vector"], ["vector"]]
    assert hits[0]["score"] == pytest.approx(
        (FIRST_RANK_SCORE + SECOND_RANK_SCORE) / MAX_FUSION_SCORE
    )
    assert hits[1]["score"] == pytest.approx(0.5)


@pytest.fixture
async def ranked_documents(stored_data: StoredData) -> None:
    """Seven documents in known vector order for the early stop checks."""
    john = await stored_data.add_client()
    for rank in range(7):
        await _add_document(
            stored_data=stored_data,
            client=john,
            title=f"Record {rank}",
            summary=None,
            content="Account details",
            embedding=unit_vector(weights={ADDRESS_AXIS: 1.0, OTHER_AXIS: float(rank)}),
        )


@pytest.mark.usefixtures("ranked_documents")
@pytest.mark.parametrize(
    ("query", "leader", "expected_pairs"),
    [
        pytest.param("address proof", 0.95, 5, id="confident-document"),
        pytest.param("address proof", 0.4, 7, id="uncertain-document"),
        pytest.param("John Doe", 0.4, 5, id="named-client"),
    ],
)
async def test_search_stops_after_a_confident_hit_and_consecutive_misses(
    *,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
    query: str,
    leader: float,
    expected_pairs: int,
) -> None:
    search_gateways.override_settings(full_text_search_enabled=False)
    _, reranker = search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title={"Record 0": leader},
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": query})

    assert response.status_code == status.HTTP_200_OK
    assert _titles(hits=response.json()) == ["Record 0"]
    assert len(reranker.received_passages) == expected_pairs


@pytest.mark.usefixtures("john_with_documents")
async def test_nonsense_query_returns_empty_list(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    _, reranker_gateway = search_gateways.configure()

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "xqzv blorf"})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []
    assert len(reranker_gateway.received_passages) == 3  # noqa: PLR2004  One per document.


@pytest.mark.parametrize(
    ("scores_by_title", "expected_titles"),
    [
        pytest.param(
            {UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3},
            [UTILITY_BILL_TITLE, PASSPORT_TITLE],
            id="two-strong",
        ),
        pytest.param(
            {UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.09},
            [UTILITY_BILL_TITLE],
            id="weak-far-from-a-strong-best",
        ),
        pytest.param(
            {UTILITY_BILL_TITLE: 0.07, PASSPORT_TITLE: 0.04, PORTFOLIO_TITLE: 0.01},
            [UTILITY_BILL_TITLE, PASSPORT_TITLE],
            id="weak-only",
        ),
        pytest.param(
            {UTILITY_BILL_TITLE: 0.028, PASSPORT_TITLE: 0.025},
            [],
            id="ambiguous-leader-even-with-agreement",
        ),
        pytest.param(
            {UTILITY_BILL_TITLE: 0.04, PASSPORT_TITLE: 0.025},
            [UTILITY_BILL_TITLE, PASSPORT_TITLE],
            id="weak-leader-found-by-both-retrievers",
        ),
        pytest.param({UTILITY_BILL_TITLE: 0.019}, [], id="agreement-below-floor"),
        pytest.param({PORTFOLIO_TITLE: 0.02, PASSPORT_TITLE: 0.01}, [], id="nothing-answers"),
    ],
)
@pytest.mark.usefixtures("john_with_documents")
async def test_reranker_cut_keeps_strong_hits_and_weak_hits_close_to_the_best(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
    scores_by_title: dict[str, float],
    expected_titles: list[str],
) -> None:
    search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title=scores_by_title,
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
    assert _titles(hits=response.json()) == expected_titles


@pytest.mark.parametrize(
    ("overrides", "expected_titles"),
    [
        pytest.param({"min_rerank_score": 0.2}, [UTILITY_BILL_TITLE, PASSPORT_TITLE], id="default"),
        pytest.param(
            {"min_rerank_score": 0.5, "min_weak_rerank_score": 0.5},
            [UTILITY_BILL_TITLE],
            id="weak-level-off",
        ),
        pytest.param(
            {"min_rerank_score": 0.5, "min_weak_rerank_ratio": 0.5},
            [UTILITY_BILL_TITLE],
            id="weak-must-be-half-of-the-best",
        ),
    ],
)
@pytest.mark.usefixtures("john_with_documents")
async def test_reranker_cut_follows_the_settings(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
    overrides: dict[str, float],
    expected_titles: list[str],
) -> None:
    search_gateways.override_settings(**overrides)
    search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title={UTILITY_BILL_TITLE: 0.85, PASSPORT_TITLE: 0.3},
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
    assert _titles(hits=response.json()) == expected_titles


@pytest.mark.parametrize(
    ("text", "expected_types"),
    [
        pytest.param("Jon Doe", ["client", "document"], id="name-with-a-typo"),
        pytest.param("neviswealth", ["client", "document"], id="email-domain"),
        pytest.param("John Doe bill", ["document", "client"], id="name-and-a-document-word"),
    ],
)
async def test_client_found_by_name_comes_before_own_documents(
    john_with_documents: ClientEntity,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
    text: str,
    expected_types: list[str],
) -> None:
    # The reranker scores John's passport above any trigram score of John.
    search_gateways.configure(scores_by_title={PASSPORT_TITLE: 1.0})

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": text})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert [hit["type"] for hit in hits] == expected_types
    assert {hit["client"]["id"] for hit in hits} == {str(john_with_documents.id)}
    assert _titles(hits=hits) == [PASSPORT_TITLE]


@pytest.mark.usefixtures("john_with_documents")
async def test_promoting_a_named_client_preserves_both_scores(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.configure(scores_by_title={PASSPORT_TITLE: 1.0})

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "Jon Doe"})

    assert response.status_code == status.HTTP_200_OK
    client_hit, passport_hit = response.json()
    assert client_hit["type"] == "client"
    assert client_hit["score"] < passport_hit["score"]
    assert passport_hit["score"] == 1.0


async def test_named_client_stays_below_a_better_document_of_another_client(
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    john = await stored_data.add_client()
    jane = await stored_data.add_client(
        first_name="Jane", last_name="Roe", email="jane.roe@example.com"
    )
    await _store_bill_passport_and_portfolio(stored_data=stored_data, client=jane)
    search_gateways.configure(scores_by_title={PASSPORT_TITLE: 0.9})

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "Jon Doe"})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert [(hit["type"], hit["client"]["id"]) for hit in hits] == [
        ("document", str(jane.id)),
        ("client", str(john.id)),
    ]


@pytest.mark.usefixtures("john_with_documents")
async def test_reranker_timeout_keeps_rrf_order_and_drops_nothing(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}), timed_out=True
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    # Both retrievers rank the bill first and the passport second. Only vector finds the portfolio.
    assert _titles(hits=hits) == [UTILITY_BILL_TITLE, PASSPORT_TITLE, PORTFOLIO_TITLE]
    assert hits[0]["matched_by"] == ["full_text", "vector"]
    assert [hit["score"] for hit in hits] == pytest.approx(
        [
            (FIRST_RANK_SCORE + FIRST_RANK_SCORE) / MAX_FUSION_SCORE,
            (SECOND_RANK_SCORE + SECOND_RANK_SCORE) / MAX_FUSION_SCORE,
            THIRD_RANK_SCORE / MAX_FUSION_SCORE,
        ],
    )


async def test_document_hit_carries_owner_and_document(
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    jane = await stored_data.add_client(
        first_name="Jane",
        last_name="Roe",
        email="jane.roe@example.com",
    )
    bill = await _add_document(
        stored_data=stored_data,
        client=jane,
        title=UTILITY_BILL_TITLE,
        summary=UTILITY_BILL_SUMMARY,
        content=UTILITY_BILL_CONTENT,
        embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
    )
    search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title={UTILITY_BILL_TITLE: 0.85},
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
    stored_data: StoredData,
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    john = await stored_data.add_client()
    content = "Electricity used at 12 Baker Street,\nLondon. " * 20
    await _add_document(
        stored_data=stored_data,
        client=john,
        title=UTILITY_BILL_TITLE,
        summary=None,
        content=content,
        embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
    )
    search_gateways.override_settings(reranker_enabled=False)
    search_gateways.configure(query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}))

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "electricity"})

    assert response.status_code == status.HTTP_200_OK
    snippet = response.json()[0]["document"]["snippet"]
    assert snippet.startswith("Electricity used at 12 Baker Street, London. Electricity")
    assert snippet.endswith("...")
    assert len(snippet) <= 303  # noqa: PLR2004  300 characters and an ellipsis.
    assert "\n" not in snippet


@pytest.mark.usefixtures("john_with_documents")
async def test_vector_search_off_does_not_embed_the_query(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.override_settings(vector_search_enabled=False, reranker_enabled=False)
    embedding_gateway, _ = search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0})
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert _titles(hits=hits) == [UTILITY_BILL_TITLE, PASSPORT_TITLE]
    assert [hit["matched_by"] for hit in hits] == [["full_text"], ["full_text"]]
    assert hits[0]["score"] == 1.0
    assert embedding_gateway.received_queries == []


@pytest.mark.usefixtures("john_with_documents")
async def test_query_is_cleaned_before_the_models_read_it(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    embedding_gateway, _ = search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title={UTILITY_BILL_TITLE: 0.6},
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": ' "address   proof"!!! 🏠 '})

    assert response.status_code == status.HTTP_200_OK
    assert _titles(hits=response.json()) == [UTILITY_BILL_TITLE]
    assert embedding_gateway.received_queries == ["address proof"]


@pytest.mark.usefixtures("john_with_documents")
async def test_query_with_nothing_searchable_returns_empty_list(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    embedding_gateway, _ = search_gateways.configure()

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "🏠 !!!"})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []
    assert embedding_gateway.received_queries == []


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({}, id="missing"),
        pytest.param({"q": "   "}, id="blank"),
        pytest.param({"q": "John\x00Doe"}, id="nul-in-query"),
        pytest.param({"q": "x", "limit": 0}, id="limit-zero"),
        pytest.param({"q": "x", "limit": 51}, id="limit-too-big"),
    ],
)
async def test_invalid_query_returns_422(
    api_client_factory: ApiClientFactory,
    search_gateways: SearchGatewayFactory,
    params: dict[str, str],
) -> None:
    embedding_gateway, _ = search_gateways.configure()

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params=params)

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert embedding_gateway.received_queries == []


@pytest.mark.usefixtures("john_with_documents")
async def test_decisions_gate_before_blending_and_preserve_retrievers(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.override_settings(decider_enabled=True, full_text_search_enabled=False)
    _, reranker = search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0})
    )
    decider = search_gateways.configure_decider(scores=[0.199, 0.20, 0.9])

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": '"address  proof!"'})

    assert response.status_code == status.HTTP_200_OK
    assert decider.queries == ["address proof"]
    assert UTILITY_BILL_SUMMARY in decider.passages[0]
    assert reranker.received_passages == []
    hits = response.json()
    assert _titles(hits=hits) == [PORTFOLIO_TITLE, PASSPORT_TITLE]
    assert hits[0]["matched_by"] == ["vector"]
    assert hits[0]["score"] == pytest.approx(0.75 * 0.9 + 0.25 / 3**0.5)
    assert hits[1]["score"] == pytest.approx(0.75 * 0.20 + 0.25 / 2**0.5)


@pytest.mark.usefixtures("john_with_documents")
async def test_empty_decision_keeps_trigram_clients_without_local_reranking(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.override_settings(decider_enabled=True)
    _, reranker = search_gateways.configure()
    search_gateways.configure_decider(scores=[0.0, 0.0, 0.0])

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == status.HTTP_200_OK
    assert reranker.received_passages == []
    (hit,) = response.json()
    assert hit["matched_by"] == ["trigram"]
    assert hit["score"] == 1
    assert hit["client"]["email"] == "john.doe@neviswealth.com"


@pytest.mark.usefixtures("john_with_documents")
async def test_decider_failure_restores_local_depth_and_reranker(
    search_gateways: SearchGatewayFactory,
    api_client_factory: ApiClientFactory,
) -> None:
    search_gateways.override_settings(decider_enabled=True, document_candidate_limit=1)
    _, reranker = search_gateways.configure(
        query_embedding=unit_vector(weights={ADDRESS_AXIS: 1.0}),
        scores_by_title={UTILITY_BILL_TITLE: 0.82},
    )
    decider = search_gateways.configure_decider(scores=None)

    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": "address proof"})

    assert response.status_code == status.HTTP_200_OK
    assert [passage.splitlines()[0] for passage in decider.passages] == [
        UTILITY_BILL_TITLE,
        PASSPORT_TITLE,
        PORTFOLIO_TITLE,
    ]
    assert reranker.received_passages == decider.passages[:1]
    (hit,) = response.json()
    assert hit["document"]["title"] == UTILITY_BILL_TITLE
    assert hit["score"] == pytest.approx(0.82)
