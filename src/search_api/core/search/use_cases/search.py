from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import ChunkContent
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.search.dtos.document_candidate_dto import DocumentCandidateDTO
from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import (
    RerankScore,
    RerankText,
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
    _reranker_gateway: Injected[RerankerGateway]
    _rank_fusion_service: Injected[RankFusionService]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Return the search hits for the query, best first."""
        query_embedding = await self._embed_query(text=query.text)

        async with self._transaction_factory.begin() as transaction:
            client_matches = await self._find_clients(query=query, transaction=transaction)
            candidates = await self._find_document_candidates(
                text=query.text,
                query_embedding=query_embedding,
                transaction=transaction,
            )

        client_hits = [self._client_hit(match=match) for match in client_matches]
        document_hits = await self._rank_document_hits(text=query.text, candidates=candidates)
        # sorted() is stable: on equal scores, clients stay before documents, and documents
        # keep their fusion order.
        hits = sorted([*client_hits, *document_hits], key=lambda hit: hit.score, reverse=True)
        return SearchResult(hits=hits[: query.limit])

    async def _embed_query(self, *, text: SearchText) -> Embedding | None:
        """Return the query embedding, or None if vector search is off."""
        if not self._settings.vector_search_enabled:
            return None
        return await self._embedding_gateway.embed_query(text=text)

    async def _find_clients(
        self,
        *,
        query: SearchQuery,
        transaction: Transaction,
    ) -> list[ClientMatchDTO]:
        """Return the clients that match the query, or [] if client search is off."""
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
        """Return the fused document candidates with their documents and owners, best first.

        A candidate whose document or owner is gone (deleted after the chunk query) is left
        out, so one missing row does not fail the whole search.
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
        """Return the ranked chunk list of every active document retriever."""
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
        """Return the document hits to show, with their final scores.

        With reranker scores: drop candidates below `min_rerank_score`; the score is the
        reranker score. Without them (reranker off or timed out): keep all candidates with
        the normalized RRF score.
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
        """Return one reranker score per candidate, or None if the reranker is off or late."""
        if not self._settings.reranker_enabled or not candidates:
            return None
        return await self._reranker_gateway.rerank(
            query=text,
            passages=[
                self._rerank_text(
                    document=candidate.document,
                    chunk=candidate.fused_document.best_chunk.content,
                )
                for candidate in candidates
            ],
        )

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
        candidate: DocumentCandidateDTO,
        score: SearchScore,
    ) -> SearchHitDTO:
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
        """Return the start of the chunk, cut at the last space before the maximum length."""
        text = " ".join(chunk.split())  # One line: no newlines or repeated spaces.
        if len(text) <= SNIPPET_MAX_LENGTH:
            return text
        cut = text[:SNIPPET_MAX_LENGTH].rsplit(" ", 1)[0]
        return f"{cut}..."
