"""Build search hits and order clients alongside their documents."""

from dataclasses import dataclass
from operator import itemgetter

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.field_types import ChunkContent, ClientId
from search_api.core.search.dtos.document_candidate_dto import DocumentCandidateDTO
from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import SearchScore, Snippet
from search_api.foundation.service import Service

SNIPPET_MAX_LENGTH = 300
DECISION_THRESHOLD = 0.20


@dataclass(kw_only=True, slots=True)
class SearchHitService(Service):
    """Keep the score we show separate from the score that decides position."""

    def decision_hits(
        self, *, candidates: list[DocumentCandidateDTO], scores: list[SearchScore]
    ) -> list[SearchHitDTO]:
        """Gate on normalized grade alone, then blend with one-based fusion rank."""
        hits = []
        for rank, (candidate, grade) in enumerate(zip(candidates, scores, strict=True), start=1):
            if grade >= DECISION_THRESHOLD:
                score = 0.75 * grade + 0.25 / rank**0.5
                hits.append(self.document_hit(candidate=candidate, score=score))
        return hits

    def fusion_hits(self, *, candidates: list[DocumentCandidateDTO]) -> list[SearchHitDTO]:
        """Use the normalized fusion scores when the reranker is unavailable."""
        hits = []
        for candidate in candidates:
            score = candidate.fused_document.normalized_rrf_score
            hits.append(self.document_hit(candidate=candidate, score=score))
        return hits

    def document_hit(
        self,
        *,
        candidate: DocumentCandidateDTO,
        score: SearchScore,
    ) -> SearchHitDTO:
        """Show the document owner and a preview of the best chunk."""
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
        """Return a single-line preview of `chunk`, cut at the last space before 300 chars."""
        text = " ".join(chunk.split())
        if len(text) <= SNIPPET_MAX_LENGTH:
            return text
        cut = text[:SNIPPET_MAX_LENGTH].rsplit(" ", 1)[0]
        return f"{cut}..."

    def merge(
        self, *, client_matches: list[ClientMatchDTO], document_hits: list[SearchHitDTO]
    ) -> list[SearchHitDTO]:
        """Place clients found by name or email ahead of their own documents."""
        best_scores = self._best_document_scores(document_hits=document_hits)
        ranked_hits = []
        for match in client_matches:
            # A typo can lower a name match below a document spelling the name correctly.
            position_score = match.score
            if match.is_name_query:
                position_score = max(match.score, best_scores.get(match.client.id, 0.0))
            ranked_hits.append((position_score, self._client_hit(match=match)))

        # Stable sorting keeps clients first on ties and preserves each list's order.
        ranked_hits.extend((hit.score, hit) for hit in document_hits)
        ranked_hits.sort(key=itemgetter(0), reverse=True)
        return [hit for _position_score, hit in ranked_hits]

    def _best_document_scores(
        self, *, document_hits: list[SearchHitDTO]
    ) -> dict[ClientId, SearchScore]:
        best_scores: dict[ClientId, SearchScore] = {}
        for hit in document_hits:
            owner_id = hit.client.id
            best_scores[owner_id] = max(best_scores.get(owner_id, 0.0), hit.score)
        return best_scores

    def _client_hit(self, *, match: ClientMatchDTO) -> SearchHitDTO:
        return SearchHitDTO(
            type=SearchHitTypeEnum.CLIENT,
            score=match.score,
            matched_by=(SearchRetrieverEnum.TRIGRAM,),
            matched_field=match.matched_field,
            client=SearchHitClientDTO.from_entity(entity=match.client),
            document=None,
        )
