"""Hybrid search use case combining client trigram search with FTS, vector, RRF, and rerank."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.field_types import ChunkContent
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.search.dtos.document_candidate_dto import DocumentCandidateDTO
from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import (
    RerankScore,
    SearchLimit,
    SearchScore,
    Snippet,
)
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.services.rank_fusion_service import (
    RankedChunkLists,
    RankFusionService,
)
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import Embedding, SearchText
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.transaction import Transaction
from search_api.foundation.use_case import UseCase

# A snippet is the start of the best chunk, cut at a word border near this length.
SNIPPET_MAX_LENGTH = 300


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchQuery(Query):
    """Input for a search across clients and documents.

    Example:
        `SearchQuery(text="address proof", limit=10)`.
    """

    text: SearchText
    limit: SearchLimit = 10


class SearchResult(Result):
    """Output of a search: mixed client and document hits, highest score first.

    Example:
        `SearchResult(hits=[SearchHitDTO(type=DOCUMENT, score=0.365, ...)])` or
        `SearchResult(hits=[])` for a nonsense query.
    """

    hits: list[SearchHitDTO]


@dataclass(kw_only=True, slots=True)
class SearchUseCase(UseCase):
    """Search clients and documents, and return one list sorted by score.

    Pipeline:
    1. Embed the query (outside any transaction).
    2. In one read transaction: find clients by trigram similarity, find document chunks by
       full-text search and by embedding, fuse the two chunk lists into document candidates
       (RRF, best chunk per document), and load the candidates and their owners.
    3. Rerank the candidates with the cross-encoder (outside the transaction) and drop any
       below `min_rerank_score`. If the reranker is off or times out, keep RRF order/score.
    4. Merge clients and documents, sort by score descending, and slice to `query.limit`.

    Example:
        `SearchQuery(text="NevisWealth")` -> `[Client hit: john.doe@neviswealth.com (1.0)]`.
        `SearchQuery(text="address proof")` -> `[Document hit: Iberdrola utility bill (0.365)]`.
        `SearchQuery(text="xyzzy qwerty")` -> `[]` (dropped by `min_rerank_score=0.1`).
    """

    _settings: Injected[SearchSettings]
    _transaction_factory: Injected[TransactionFactory]
    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _embedding_gateway: Injected[EmbeddingGateway]
    _reranker_gateway: Injected[RerankerGateway]
    _rank_fusion_service: Injected[RankFusionService]
    _document_passage_service: Injected[DocumentPassageService]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Run the full hybrid search pipeline and return at most `query.limit` hits.

        Example:
            `execute(query=SearchQuery(text="address proof", limit=5))` ->
            `SearchResult(hits=[SearchHitDTO(type=DOCUMENT, score=0.365, ...)])`.
        """
        # Embedding runs before the DB transaction so CPU inference never holds a connection.
        query_embedding = await self._embed_query(text=query.text)

        async with self._transaction_factory.begin() as transaction:
            client_matches = await self._find_clients(query=query, transaction=transaction)
            candidates = await self._find_document_candidates(
                text=query.text,
                query_embedding=query_embedding,
                transaction=transaction,
            )

        client_hits = [self._client_hit(match=match) for match in client_matches]
        # Reranking also runs outside the DB transaction (can take 2-6 s on CPU).
        document_hits = await self._rank_document_hits(text=query.text, candidates=candidates)
        # sorted() is stable: on equal scores, clients stay before documents, and documents
        # keep their fusion order.
        hits = sorted([*client_hits, *document_hits], key=lambda hit: hit.score, reverse=True)
        return SearchResult(hits=hits[: query.limit])

    async def _embed_query(self, *, text: SearchText) -> Embedding | None:
        """Return the 384-float query embedding, or None when vector search is disabled.

        Example:
            `vector_search_enabled=False` -> `None` (skips loading/running the embedding model).
        """
        if not self._settings.vector_search_enabled:
            return None
        return await self._embedding_gateway.embed_query(text=text)

    async def _find_clients(
        self,
        *,
        query: SearchQuery,
        transaction: Transaction,
    ) -> list[ClientMatchDTO]:
        """Return clients scoring at least `min_client_score`, or `[]` if client search is off.

        Example:
            `query.text="NevisWelth"` -> `[ClientMatchDTO(client=john, score=0.64, ...)]`.
        """
        if not self._settings.client_search_enabled:
            return []
        return await self._client_repository.search_by_trigram(
            text=query.text,
            min_score=self._settings.min_client_score,
            limit=query.limit,
            transaction=transaction,
        )

    async def _find_document_candidates(
        self,
        *,
        text: SearchText,
        query_embedding: Embedding | None,
        transaction: Transaction,
    ) -> list[DocumentCandidateDTO]:
        """Retrieve chunks, fuse into top documents via RRF, and hydrate documents + owners.

        A candidate whose document or owner disappears concurrently after the chunk query is
        skipped, so one deleted row never fails the whole search.

        Example:
            20 full-text chunks + 20 vector chunks -> fused to top 10 `FusedDocumentDTO`s ->
            hydrated into up to 10 `DocumentCandidateDTO`s with full `DocumentEntity` + owner.
        """
        ranked_lists = await self._retrieve_chunks(
            text=text,
            query_embedding=query_embedding,
            transaction=transaction,
        )
        fused_documents = self._rank_fusion_service.fuse(
            ranked_lists=ranked_lists,
            k=self._settings.rrf_k,
            limit=self._settings.document_candidate_limit,
        )
        documents = await self._document_repository.get_many(
            document_ids=[fused.document_id for fused in fused_documents],
            transaction=transaction,
        )
        owners = await self._client_repository.get_many(
            client_ids=list({document.client_id for document in documents}),
            transaction=transaction,
        )
        documents_by_id = {document.id: document for document in documents}
        owners_by_id = {owner.id: owner for owner in owners}
        candidates: list[DocumentCandidateDTO] = []
        for fused in fused_documents:
            document = documents_by_id.get(fused.document_id)
            owner = owners_by_id.get(document.client_id) if document is not None else None
            if document is None or owner is None:
                continue  # Deleted after the chunk query.
            candidates.append(
                DocumentCandidateDTO(fused_document=fused, document=document, owner=owner),
            )
        return candidates

    async def _retrieve_chunks(
        self,
        *,
        text: SearchText,
        query_embedding: Embedding | None,
        transaction: Transaction,
    ) -> RankedChunkLists:
        """Query each active document retriever and return its ranked chunk list.

        Example:
            With both retrievers enabled -> `{FULL_TEXT: [...up to 20], VECTOR: [...up to 20]}`.
        """
        ranked_lists: RankedChunkLists = {}
        if self._settings.full_text_search_enabled:
            full_text_chunks = await self._document_chunk_repository.search_by_full_text(
                text=text,
                limit=self._settings.retriever_limit,
                transaction=transaction,
            )
            ranked_lists[SearchRetrieverEnum.FULL_TEXT] = full_text_chunks
        if query_embedding is not None:
            vector_chunks = await self._document_chunk_repository.search_by_vector(
                embedding=query_embedding,
                limit=self._settings.retriever_limit,
                transaction=transaction,
            )
            ranked_lists[SearchRetrieverEnum.VECTOR] = vector_chunks
        return ranked_lists

    async def _rank_document_hits(
        self,
        *,
        text: SearchText,
        candidates: list[DocumentCandidateDTO],
    ) -> list[SearchHitDTO]:
        """Score candidates with the reranker and drop weak matches, or fall back to RRF.

        Example:
            Candidates `[utility_bill, passport]` with rerank scores `[0.25, 0.008]` and
            `min_rerank_score=0.1` -> returns `[SearchHitDTO(score=0.25, ...)]` (passport
            dropped). If reranker returns `None` (off or timed out) -> returns both with
            `normalized_rrf_score`.
        """
        rerank_scores = await self._rerank(text=text, candidates=candidates)
        if rerank_scores is None:
            return [
                self._document_hit(
                    candidate=candidate, score=candidate.fused_document.normalized_rrf_score
                )
                for candidate in candidates
            ]
        return [
            self._document_hit(candidate=candidate, score=rerank_score)
            for candidate, rerank_score in zip(candidates, rerank_scores, strict=True)
            if rerank_score >= self._settings.min_rerank_score
        ]

    async def _rerank(
        self,
        *,
        text: SearchText,
        candidates: list[DocumentCandidateDTO],
    ) -> list[RerankScore] | None:
        """Build `title + summary + best_chunk` passages and score them via `RerankerGateway`.

        Returns `None` when `reranker_enabled` is False, `candidates` is empty, or the
        reranker times out.
        """
        if not self._settings.reranker_enabled or not candidates:
            return None
        return await self._reranker_gateway.rerank(
            query=text,
            passages=[
                self._document_passage_service.build(
                    title=candidate.document.title,
                    summary=candidate.document.summary,
                    chunk=candidate.fused_document.best_chunk.content,
                )
                for candidate in candidates
            ],
        )

    def _client_hit(self, *, match: ClientMatchDTO) -> SearchHitDTO:
        """Wrap a `ClientMatchDTO` into a `SearchHitDTO` with `type=CLIENT, document=None`."""
        return SearchHitDTO(
            type=SearchHitTypeEnum.CLIENT,
            score=match.score,
            matched_by=(SearchRetrieverEnum.TRIGRAM,),
            matched_field=match.matched_field,
            client=SearchHitClientDTO.from_entity(entity=match.client),
            document=None,
        )

    def _document_hit(
        self,
        *,
        candidate: DocumentCandidateDTO,
        score: SearchScore,
    ) -> SearchHitDTO:
        """Wrap a `DocumentCandidateDTO` and final score into a `SearchHitDTO`."""
        return SearchHitDTO(
            type=SearchHitTypeEnum.DOCUMENT,
            score=score,
            matched_by=candidate.fused_document.matched_by,
            matched_field=None,
            client=SearchHitClientDTO.from_entity(entity=candidate.owner),
            document=SearchHitDocumentDTO(
                id=candidate.document.id,
                title=candidate.document.title,
                created_at=candidate.document.created_at,
                summary=candidate.document.summary,
                snippet=self._snippet(chunk=candidate.fused_document.best_chunk.content),
            ),
        )

    def _snippet(self, *, chunk: ChunkContent) -> Snippet:
        r"""Return a single-line preview of `chunk`, cut at the last space before 300 chars.

        Example:
            `"Bill\n\n  96.15 EUR."` -> `"Bill 96.15 EUR."`.
            A 500-char chunk -> first <=300 chars ending on a whole word plus `"..."`.
        """
        text = " ".join(chunk.split())  # One line: no newlines or repeated spaces.
        if len(text) <= SNIPPET_MAX_LENGTH:
            return text
        cut = text[:SNIPPET_MAX_LENGTH].rsplit(" ", 1)[0]
        return f"{cut}..."
