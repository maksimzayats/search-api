"""Search client profiles and the documents they own."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.field_types import DocumentPassage
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.search.dtos.document_candidate_dto import DocumentCandidateDTO
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import RerankScore, SearchLimit
from search_api.core.search.gateways.decider_gateway import DeciderGateway
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.services.query_cleanup_service import QueryCleanupService
from search_api.core.search.services.rank_fusion_service import (
    RankedChunkLists,
    RankFusionService,
)
from search_api.core.search.services.rerank_cut_service import RerankCutService
from search_api.core.search.services.search_hit_service import SearchHitService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import Embedding, SearchText
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.transaction import Transaction
from search_api.foundation.use_case import UseCase

CONFIDENT_DOCUMENT_SCORE = 0.9
DECISION_CHUNKS = 400
DECISION_DOCUMENTS = 100


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchQuery(Query):
    """Input for a search across clients and documents."""

    text: SearchText
    limit: SearchLimit = 10


class SearchResult(Result):
    """Client and document hits in display order."""

    hits: list[SearchHitDTO]


@dataclass(kw_only=True, slots=True)
class SearchUseCase(UseCase):
    """Find clients and documents in one transaction, then rank the hits."""

    _search_hit_service: Injected[SearchHitService]
    _settings: Injected[SearchSettings]
    _transaction_factory: Injected[TransactionFactory]
    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _embedding_gateway: Injected[EmbeddingGateway]
    _decider_gateway: Injected[DeciderGateway]
    _reranker_gateway: Injected[RerankerGateway]
    _rank_fusion_service: Injected[RankFusionService]
    _rerank_cut_service: Injected[RerankCutService]
    _document_passage_service: Injected[DocumentPassageService]
    _query_cleanup_service: Injected[QueryCleanupService]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Return up to the requested number of hits across both kinds of result."""
        text = self._query_cleanup_service.clean(text=query.text)
        if not text:
            return SearchResult(hits=[])

        # Neither CPU model should hold a database connection. Reranking can take 2-6 s.
        query_embedding = await self._embed_query(text=text)
        async with self._transaction_factory.begin() as transaction:
            client_matches = await self._find_clients(
                text=text, limit=query.limit, transaction=transaction
            )
            candidates = await self._find_document_candidates(
                text=text,
                query_embedding=query_embedding,
                wide=self._settings.decider_enabled,
                transaction=transaction,
            )

        document_hits = await self._rank_documents(
            text=text,
            query_embedding=query_embedding,
            candidates=candidates,
            client_matches=client_matches,
        )
        hits = self._search_hit_service.merge(
            client_matches=client_matches, document_hits=document_hits
        )
        return SearchResult(hits=hits[: query.limit])

    async def _rank_documents(
        self,
        *,
        text: SearchText,
        query_embedding: Embedding | None,
        candidates: list[DocumentCandidateDTO],
        client_matches: list[ClientMatchDTO],
    ) -> list[SearchHitDTO]:
        if not candidates:
            return []
        if self._settings.decider_enabled:
            scores = await self._decider_gateway.decide(
                query=text,
                passages=[self._passage(candidate=candidate) for candidate in candidates],
            )
            if scores is not None:
                return self._search_hit_service.decision_hits(candidates=candidates, scores=scores)
            # Wider retrieval can change RRF order and the winning chunk. Repeat the
            # original retrieval at local depth before running the local cross-encoder.
            async with self._transaction_factory.begin() as transaction:
                candidates = await self._find_document_candidates(
                    text=text, query_embedding=query_embedding, wide=False, transaction=transaction
                )
        return await self._rank_document_hits(
            text=text,
            candidates=candidates,
            early_stop=self._early_stop(client_matches=client_matches),
        )

    async def _embed_query(self, *, text: SearchText) -> Embedding | None:
        """Return the 384-float query embedding, or None when vector search is disabled."""
        if not self._settings.vector_search_enabled:
            return None
        return await self._embedding_gateway.embed_query(text=text)

    async def _find_clients(
        self,
        *,
        text: SearchText,
        limit: SearchLimit,
        transaction: Transaction,
    ) -> list[ClientMatchDTO]:
        """Return clients scoring at least `min_client_score`, or `[]` if client search is off."""
        if not self._settings.client_search_enabled:
            return []
        return await self._client_repository.search_by_trigram(
            text=text,
            min_score=self._settings.min_client_score,
            limit=limit,
            transaction=transaction,
        )

    async def _find_document_candidates(
        self,
        *,
        text: SearchText,
        query_embedding: Embedding | None,
        wide: bool,
        transaction: Transaction,
    ) -> list[DocumentCandidateDTO]:
        ranked_lists = await self._retrieve_chunks(
            text=text,
            query_embedding=query_embedding,
            limit=DECISION_CHUNKS if wide else self._settings.retriever_limit,
            transaction=transaction,
        )
        fused_documents = self._rank_fusion_service.fuse(
            ranked_lists=ranked_lists,
            k=self._settings.rrf_k,
            limit=DECISION_DOCUMENTS if wide else self._settings.document_candidate_limit,
        )
        return await self._load_candidates(fused_documents=fused_documents, transaction=transaction)

    async def _retrieve_chunks(
        self,
        *,
        text: SearchText,
        query_embedding: Embedding | None,
        limit: int,
        transaction: Transaction,
    ) -> RankedChunkLists:
        """Query each active document retriever and return its ranked chunk list."""
        ranked_lists: RankedChunkLists = {}
        if self._settings.full_text_search_enabled:
            full_text_chunks = await self._document_chunk_repository.search_by_full_text(
                text=text,
                limit=limit,
                transaction=transaction,
            )
            ranked_lists[SearchRetrieverEnum.FULL_TEXT] = full_text_chunks
        if query_embedding is not None:
            vector_chunks = await self._document_chunk_repository.search_by_vector(
                embedding=query_embedding,
                embedding_model=self._embedding_gateway.model_name(),
                limit=limit,
                transaction=transaction,
            )
            ranked_lists[SearchRetrieverEnum.VECTOR] = vector_chunks
        return ranked_lists

    async def _load_candidates(
        self, *, fused_documents: list[FusedDocumentDTO], transaction: Transaction
    ) -> list[DocumentCandidateDTO]:
        """Load documents and owners in bulk, then restore fusion order."""
        documents = await self._document_repository.get_many(
            document_ids=[fused.document_id for fused in fused_documents],
            transaction=transaction,
        )
        owner_ids = {document.client_id for document in documents}
        owners = await self._client_repository.get_many(
            client_ids=list(owner_ids),
            transaction=transaction,
        )

        documents_by_id = {document.id: document for document in documents}
        owners_by_id = {owner.id: owner for owner in owners}
        candidates: list[DocumentCandidateDTO] = []
        # A document or its owner can disappear between reads. Skip only that hit.
        for fused in fused_documents:
            document = documents_by_id.get(fused.document_id)
            if document is None:
                continue
            owner = owners_by_id.get(document.client_id)
            if owner is None:
                continue
            candidates.append(
                DocumentCandidateDTO(fused_document=fused, document=document, owner=owner),
            )
        return candidates

    def _early_stop(self, *, client_matches: list[ClientMatchDTO]) -> RerankStopDTO | None:
        """Require a confident document unless the search already found the person."""
        floor = min(self._settings.min_weak_rerank_score, self._settings.min_rerank_score)
        if not self._settings.reranker_early_stop_enabled or floor == 0:
            return None
        found_client = any(match.is_name_query or match.score == 1 for match in client_matches)
        return RerankStopDTO(
            min_leader_score=0.0 if found_client else CONFIDENT_DOCUMENT_SCORE,
            min_hit_score=floor,
        )

    async def _rank_document_hits(
        self,
        *,
        text: SearchText,
        candidates: list[DocumentCandidateDTO],
        early_stop: RerankStopDTO | None,
    ) -> list[SearchHitDTO]:
        scores = await self._rerank(text=text, candidates=candidates, early_stop=early_stop)
        if scores is None:
            # A timeout discards partial scores. Every candidate keeps its fusion score.
            return self._search_hit_service.fusion_hits(candidates=candidates)

        # Only the scored prefix participates in the cut after an early stop.
        scored_candidates = candidates[: len(scores)]
        matched_by = [candidate.fused_document.matched_by for candidate in scored_candidates]
        keeps = self._rerank_cut_service.keeps(
            scores=scores, matched_by=matched_by, settings=self._settings
        )
        hits = []
        for candidate, score, keep in zip(scored_candidates, scores, keeps, strict=True):
            if keep:
                hits.append(self._search_hit_service.document_hit(candidate=candidate, score=score))
        return hits

    async def _rerank(
        self,
        *,
        text: SearchText,
        candidates: list[DocumentCandidateDTO],
        early_stop: RerankStopDTO | None,
    ) -> list[RerankScore] | None:
        """Build `title + summary + best_chunk` passages and score them via `RerankerGateway`.

        Returns `None` when `reranker_enabled` is False, `candidates` is empty, or the
        reranker times out.
        """
        if not self._settings.reranker_enabled or not candidates:
            return None
        passages = [self._passage(candidate=candidate) for candidate in candidates]
        return await self._reranker_gateway.rerank(
            query=text, early_stop=early_stop, passages=passages
        )

    def _passage(self, *, candidate: DocumentCandidateDTO) -> DocumentPassage:
        return self._document_passage_service.build(
            title=candidate.document.title,
            summary=candidate.document.summary,
            chunk=candidate.fused_document.best_chunk.content,
        )
