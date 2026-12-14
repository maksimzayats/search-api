"""Hybrid search use case combining client trigram search with FTS, vector, RRF, and rerank."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.field_types import ChunkContent, ClientId
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.search.dtos.document_candidate_dto import DocumentCandidateDTO
from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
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
from search_api.core.search.services.query_cleanup_service import QueryCleanupService
from search_api.core.search.services.rank_fusion_service import (
    RankedChunkLists,
    RankFusionService,
)
from search_api.core.search.services.rerank_cut_service import RerankCutService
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
CONFIDENT_DOCUMENT_SCORE = 0.9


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
    0. Clean the query text (`QueryCleanupService`): NFKC, no emoji, exclamation marks, or
       double quotes. If nothing is left, return no hits.
    1. Embed the query (outside any transaction).
    2. In one read transaction: find clients by trigram similarity, find document chunks by
       full-text search and by embedding, fuse the two chunk lists into document candidates
       (RRF, best chunk per document), and load the candidates and their owners.
    3. Rerank the candidates with the cross-encoder (outside the transaction) and drop the
       weak ones (`RerankCutService`). If the reranker is off or times out, keep RRF
       order/score.
    4. Merge clients and documents, sort by score descending (a client found by name stays
       above the client's own documents), and slice to `query.limit`.

    Example:
        `SearchQuery(text="NevisWealth")` -> `[Client hit: john.doe@neviswealth.com (1.0)]`.
        `SearchQuery(text="address proof")` -> `[Document hit: Iberdrola utility bill (0.365)]`.
        `SearchQuery(text="xyzzy qwerty")` -> `[]` (every score is under
        `min_weak_rerank_score=0.02`).
    """

    _settings: Injected[SearchSettings]
    _transaction_factory: Injected[TransactionFactory]
    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _embedding_gateway: Injected[EmbeddingGateway]
    _reranker_gateway: Injected[RerankerGateway]
    _rank_fusion_service: Injected[RankFusionService]
    _rerank_cut_service: Injected[RerankCutService]
    _document_passage_service: Injected[DocumentPassageService]
    _query_cleanup_service: Injected[QueryCleanupService]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Run the full hybrid search pipeline and return at most `query.limit` hits.

        Example:
            `execute(query=SearchQuery(text="address proof", limit=5))` ->
            `SearchResult(hits=[SearchHitDTO(type=DOCUMENT, score=0.365, ...)])`.
        """
        query = SearchQuery(
            text=self._query_cleanup_service.clean(text=query.text), limit=query.limit
        )
        if not query.text:
            return SearchResult(hits=[])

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
        document_hits = await self._rank_document_hits(
            text=query.text,
            candidates=candidates,
            early_stop=self._early_stop(client_matches=client_matches),
        )
        hits = self._merge(
            client_hits=client_hits,
            document_hits=document_hits,
            named_client_ids={match.client.id for match in client_matches if match.is_name_query},
        )
        return SearchResult(hits=hits[: query.limit])

    def _merge(
        self,
        *,
        client_hits: list[SearchHitDTO],
        document_hits: list[SearchHitDTO],
        named_client_ids: set[ClientId],
    ) -> list[SearchHitDTO]:
        """Return clients and documents in one list, best first.

        The order is by score, with one exception. When the query is the name or email of a
        client (`named_client_ids`), that client comes before the client's own documents,
        also when a document scores higher. Client scores (trigram) and document scores
        (reranker) are on different scales: a name with a typo scores the client 0.6, and a
        document that contains the correct name 0.9. The `score` of each hit does not change.

        Example:
            Query `"aya ben saleem"`: client Aya 0.81, her bank statement 0.95 ->
            `[Aya, bank statement]`. Query `"aya bank statement"` is not a name query ->
            `[bank statement, Aya]`.
        """
        best_own_document_scores = self._best_own_document_scores(document_hits=document_hits)
        # sorted() is stable: on equal scores, clients stay before documents, clients keep
        # the order of the repository, and documents keep their fusion order.
        return sorted(
            [*client_hits, *document_hits],
            key=lambda hit: self._position_score(
                hit=hit,
                named_client_ids=named_client_ids,
                best_own_document_scores=best_own_document_scores,
            ),
            reverse=True,
        )

    def _best_own_document_scores(
        self, *, document_hits: list[SearchHitDTO]
    ) -> dict[ClientId, SearchScore]:
        """Return, for every client that owns a document hit, the best score of those hits."""
        best_scores: dict[ClientId, SearchScore] = {}
        for hit in document_hits:
            best_scores[hit.client.id] = max(best_scores.get(hit.client.id, 0.0), hit.score)
        return best_scores

    def _position_score(
        self,
        *,
        hit: SearchHitDTO,
        named_client_ids: set[ClientId],
        best_own_document_scores: dict[ClientId, SearchScore],
    ) -> SearchScore:
        """Return the score that decides the position of the hit in the result.

        It is the hit's own score. For a named client it is at least the best score of the
        client's own documents.

        Example:
            Named client 0.81 with an own document at 0.95 -> 0.95 (and the client stays
            first, because clients come before documents on equal scores).
        """
        if hit.type is SearchHitTypeEnum.CLIENT and hit.client.id in named_client_ids:
            return max(hit.score, best_own_document_scores.get(hit.client.id, 0.0))
        return hit.score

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
        """Retrieve chunks, fuse them into top documents (RRF), and load documents and owners.

        A candidate whose document or owner disappears concurrently after the chunk query is
        skipped, so one deleted row never fails the whole search.

        Example:
            20 full-text chunks + 20 vector chunks -> fused to top 15 `FusedDocumentDTO`s ->
            up to 15 `DocumentCandidateDTO`s, each with its `DocumentEntity` and owner.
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
                embedding_model=self._embedding_gateway.model_name(),
                limit=self._settings.retriever_limit,
                transaction=transaction,
            )
            ranked_lists[SearchRetrieverEnum.VECTOR] = vector_chunks
        return ranked_lists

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
        """Score candidates with the reranker and drop weak matches, or fall back to RRF.

        `RerankCutService` checks the leader and its margin over the runner-up
        before comparing weak scores with the best score.

        Example:
            Candidates `[utility_bill, passport]` with rerank scores `[0.25, 0.008]` ->
            returns `[SearchHitDTO(score=0.25, ...)]` (passport dropped). Scores
            `[0.07, 0.04]` (no strong match) -> returns both. If reranker returns `None`
            (off or timed out) -> returns both with `normalized_rrf_score`.
        """
        rerank_scores = await self._rerank(text=text, candidates=candidates, early_stop=early_stop)
        if rerank_scores is None:
            return [
                self._document_hit(
                    candidate=candidate, score=candidate.fused_document.normalized_rrf_score
                )
                for candidate in candidates
            ]
        # Only the scored prefix participates in the cut. On timeout the full
        # candidate list above still gets its original fusion scores.
        scored_candidates = candidates[: len(rerank_scores)]
        keeps = self._rerank_cut_service.keeps(
            scores=rerank_scores,
            matched_by=[candidate.fused_document.matched_by for candidate in scored_candidates],
            settings=self._settings,
        )
        return [
            self._document_hit(candidate=candidate, score=rerank_score)
            for candidate, rerank_score, keep in zip(
                scored_candidates, rerank_scores, keeps, strict=True
            )
            if keep
        ]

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
        return await self._reranker_gateway.rerank(
            query=text,
            early_stop=early_stop,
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
