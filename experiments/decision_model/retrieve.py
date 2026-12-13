"""Freeze live pre-rerank candidates and time the missing bad-OCR control."""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime

from testcontainers.community.postgres import PostgresContainer

from experiments.decision_model.judge import BOOK, ROOT
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.core.search.services.rank_fusion_service import RankedChunkLists, RankFusionService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.ioc.container import create_container
from tests._support.api_client_factory import ApiClientFactory
from tests._support.postgres_test_database import PostgresTestDatabase
from tests.evals.harness.dataset import Dataset, RecordedSummaries
from tests.evals.harness.run import (
    SEARCH_SETTINGS,
    ReplaySummaryGateway,
    Revision,
    Run,
    index,
    search,
)


@dataclass
class Capture(RankFusionService):
    chunks: dict[str, int] = field(default_factory=dict)

    def fuse(self, *, ranked_lists: RankedChunkLists, k: int, limit: int) -> list[FusedDocumentDTO]:
        fused = super().fuse(ranked_lists=ranked_lists, k=k, limit=limit)
        self.chunks = {str(doc.document_id): doc.best_chunk.chunk_index for doc in fused}
        return fused


async def collect(database: PostgresTestDatabase, variant: str, *, control: bool) -> None:
    book = Dataset.load_unjudged(root=BOOK, variant=variant)
    recorded = RecordedSummaries.load(dataset=book)
    settings = (
        SEARCH_SETTINGS["no_reranker"]
        if control
        else SearchSettings.model_construct(
            reranker_enabled=False, retriever_limit=100, document_candidate_limit=30
        )
    )
    capture = Capture()
    container = create_container()
    container.add_instance(database.settings(), provides=PostgresSettings)
    container.add_instance(settings)
    container.add_instance(capture, provides=RankFusionService)
    container.add_instance(
        ReplaySummaryGateway.for_dataset(dataset=book, recorded=recorded), provides=SummaryGateway
    )
    try:
        await database.empty_tables(engine=await container.aresolve(PostgresEngine))
        models = await container.resolve(WarmUpModelsUseCase).execute()
        limit = 10 if control else 30
        async with ApiClientFactory(container=container).create() as api:
            indexed = await index(api_client=api, dataset=book)
            labels = indexed.labels_by_id
            results = []
            candidates = {}
            for query in book.queries:
                response = await search(
                    api_client=api, query=query, labels_by_id=labels, limit=limit
                )
                assert response.status == 200
                results.append(response)
                chunks = {labels[key]: chunk for key, chunk in capture.chunks.items()}
                candidates[query.id] = [
                    response.latency_ms,
                    [
                        [hit.label, chunks[hit.label] if hit.type == "document" else 0]
                        for hit in response.hits
                    ],
                ]
        if control:
            run = Run(
                **Revision.current().model_dump(),
                pipeline_variant="no_reranker",
                ran_on=datetime.now(UTC).date().isoformat(),
                embedding_model=models.embedding_model,
                reranker_model=None,
                summary_model=recorded.model,
                search_settings=settings,
                limit=limit,
                dataset=book.name(),
                corpus_variant=variant,
                documents_without_summary=[],
                ingest_ms=indexed.ingest_ms,
                reranker_timeouts=0,
                queries=results,
            )
            (ROOT / "runs" / "ocr_bad__no_reranker.json").write_text(
                run.model_dump_json(indent=2) + "\n"
            )
        else:
            (ROOT / f"{variant}_candidates.json").write_text(
                json.dumps(
                    {"ingest": indexed.ingest_ms, "queries": candidates}, separators=(",", ":")
                )
                + "\n"
            )
        print(variant, control, len(results), min(len(r.hits) for r in results))
    finally:
        await container.aclose()


if __name__ == "__main__":
    with PostgresContainer("pgvector/pgvector:pg18", driver="asyncpg") as postgres:
        database = PostgresTestDatabase(url=postgres.get_connection_url())
        database.migrate()
        for variant in ("clean", "ocr_bad"):
            asyncio.run(collect(database, variant, control=False))
        asyncio.run(collect(database, "ocr_bad", control=True))
