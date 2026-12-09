from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import ChunkContent, ClientId, DocumentId
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import (
    RerankText,
    SearchLimit,
    SearchScore,
    SearchText,
    Snippet,
)
from search_api.core.search.gateways.rerank_gateway import RerankGateway
from search_api.core.search.services.rank_fusion_service import RankFusionService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase

# A snippet is the start of the best chunk, cut at a word border near this length.
SNIPPET_MAX_LENGTH = 300


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchQuery(Query):
    """Input for a search across clients and documents."""

    text: SearchText
    limit: SearchLimit = 10


class SearchResult(Result):
    """Output of a search: the hits, best match first."""

    hits: list[SearchHitDTO]


@dataclass(kw_only=True, slots=True)
class SearchUseCase(UseCase):
    """Search clients and documents, and return one list sorted by score.

    Steps:
    1. Embed the query (outside any transaction).
    2. In one read transaction: find clients by trigram similarity, find document chunks by
       full-text search and by embedding, fuse the two chunk lists into document candidates
       (RRF, best chunk per document), and load the candidates and their owners.
    3. Rerank the candidates with the cross-encoder (outside the transaction) and drop the
       ones below `min_rerank_score`. If the reranker is off or times out, the candidates
       keep their RRF order and score.
    4. Merge clients and documents, sort by score, and cut at the limit.
    """

    _settings: Injected[SearchSettings]
    _transaction_factory: Injected[TransactionFactory]
    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _embedding_gateway: Injected[EmbeddingGateway]
    _rerank_gateway: Injected[RerankGateway]
    _rank_fusion_service: Injected[RankFusionService]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Return the search hits for the query, best first."""
        query_embedding = None
        if self._settings.vector_search_enabled:
            query_embedding = await self._embedding_gateway.embed_query(text=query.text)

        async with self._transaction_factory.begin() as transaction:
            client_matches: list[ClientMatchDTO] = []
            if self._settings.client_search_enabled:
                client_matches = await self._client_repository.search(
                    text=query.text,
                    min_score=self._settings.min_client_score,
                    limit=query.limit,
                    transaction=transaction,
                )

            ranked_lists: dict[SearchRetrieverEnum, list[DocumentChunkMatchDTO]] = {}
            if self._settings.full_text_search_enabled:
                ranked_lists[
                    SearchRetrieverEnum.FULL_TEXT
                ] = await self._document_chunk_repository.search_by_keywords(
                    text=query.text,
                    limit=self._settings.retriever_limit,
                    transaction=transaction,
                )
            if query_embedding is not None:
                ranked_lists[
                    SearchRetrieverEnum.VECTOR
                ] = await self._document_chunk_repository.search_by_embedding(
                    embedding=query_embedding,
                    limit=self._settings.retriever_limit,
                    transaction=transaction,
                )
            candidates = self._rank_fusion_service.fuse(
                ranked_lists=ranked_lists,
                k=self._settings.rrf_k,
                limit=self._settings.document_candidates,
            )

            documents = await self._document_repository.get_many(
                document_ids=[candidate.document_id for candidate in candidates],
                transaction=transaction,
            )
            owners = await self._client_repository.get_many(
                client_ids=list({candidate.client_id for candidate in candidates}),
                transaction=transaction,
            )

        documents_by_id: dict[DocumentId, DocumentEntity] = {
            document.id: document for document in documents
        }
        owners_by_id: dict[ClientId, ClientEntity] = {owner.id: owner for owner in owners}
        scored_candidates = await self._score_candidates(
            text=query.text,
            candidates=candidates,
            documents_by_id=documents_by_id,
        )

        hits = [self._client_hit(match=match) for match in client_matches] + [
            self._document_hit(
                candidate=candidate,
                score=score,
                document=documents_by_id[candidate.document_id],
                owner=owners_by_id[candidate.client_id],
            )
            for candidate, score in scored_candidates
        ]
        # sorted() is stable: on equal scores, clients stay before documents.
        hits = sorted(hits, key=lambda hit: hit.score, reverse=True)
        return SearchResult(hits=hits[: query.limit])

    async def _score_candidates(
        self,
        *,
        text: SearchText,
        candidates: list[FusedDocumentDTO],
        documents_by_id: dict[DocumentId, DocumentEntity],
    ) -> list[tuple[FusedDocumentDTO, SearchScore]]:
        """Return the candidates to show, with their final scores, best first.

        With reranker scores: drop candidates below `min_rerank_score` and sort by the
        reranker score. Without them (reranker off or timed out): keep all candidates in RRF
        order with the normalized RRF score.
        """
        rrf_scored = [(candidate, candidate.score) for candidate in candidates]
        if not self._settings.reranker_enabled or not candidates:
            return rrf_scored

        rerank_scores = await self._rerank_gateway.rerank(
            query=text,
            passages=[
                self._rerank_text(
                    document=documents_by_id[candidate.document_id],
                    chunk=candidate.best_chunk.content,
                )
                for candidate in candidates
            ],
        )
        if rerank_scores is None:
            return rrf_scored

        reranked = [
            (candidate, rerank_score)
            for candidate, rerank_score in zip(candidates, rerank_scores, strict=True)
            if rerank_score >= self._settings.min_rerank_score
        ]
        return sorted(reranked, key=lambda candidate_score: candidate_score[1], reverse=True)

    def _rerank_text(self, *, document: DocumentEntity, chunk: ChunkContent) -> RerankText:
        """Return the reranker passage: title, summary (if any), and the best chunk.

        The summary says what the document is for ("usable as proof of address"), so the
        reranker matches queries that the chunk's own words do not contain.
        """
        parts = [document.title, document.summary, chunk]
        return "\n\n".join(part for part in parts if part is not None)

    def _client_hit(self, *, match: ClientMatchDTO) -> SearchHitDTO:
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
        candidate: FusedDocumentDTO,
        score: SearchScore,
        document: DocumentEntity,
        owner: ClientEntity,
    ) -> SearchHitDTO:
        return SearchHitDTO(
            type=SearchHitTypeEnum.DOCUMENT,
            score=score,
            matched_by=candidate.matched_by,
            matched_field=None,
            client=SearchHitClientDTO.from_entity(entity=owner),
            document=SearchHitDocumentDTO(
                id=document.id,
                title=document.title,
                created_at=document.created_at,
                summary=document.summary,
                snippet=self._snippet(chunk=candidate.best_chunk.content),
            ),
        )

    def _snippet(self, *, chunk: ChunkContent) -> Snippet:
        """Return the start of the chunk, cut at the last space before the maximum length."""
        text = " ".join(chunk.split())  # One line: no newlines or repeated spaces.
        if len(text) <= SNIPPET_MAX_LENGTH:
            return text
        cut = text[:SNIPPET_MAX_LENGTH].rsplit(" ", 1)[0]
        return f"{cut}..."
