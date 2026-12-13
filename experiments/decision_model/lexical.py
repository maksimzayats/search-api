"""Freeze true lexical candidates without loading an embedding model, even at ingest."""

import asyncio
import json
import sys

from testcontainers.community.postgres import PostgresContainer

from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.retrieve import Capture
from experiments.decision_model.wide import extend
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.services.rank_fusion_service import RankFusionService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.search import SearchUseCase
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.ioc.container import create_container
from tests._support.api_client_factory import ApiClientFactory
from tests._support.postgres_test_database import PostgresTestDatabase
from tests.evals.harness.dataset import Dataset, RecordedSummaries
from tests.evals.harness.run import ReplaySummaryGateway, index

OUT = ROOT / "runs/simple"
SETTINGS = SearchSettings.model_construct(
    vector_search_enabled=False,
    reranker_enabled=False,
    retriever_limit=400,
    document_candidate_limit=100,
)


class NoEmbedding(EmbeddingGateway):
    async def warm_up(self) -> None:
        pass

    def model_name(self) -> str:
        return "none"

    async def embed_query(self, *, text: str) -> tuple:
        msg = f"Unexpected query embedding request ({len(text)} characters)"
        raise AssertionError(msg)

    async def embed_passages(self, *, texts: list[str]) -> list[tuple]:
        # The unmodified insert requires a vector. The search path never reads it.
        return [(1.0,) + (0.0,) * 383 for _ in texts]


async def collect(database: PostgresTestDatabase, variant: str, split: str) -> None:
    book = Dataset.load_unjudged(root=BOOK, variant=variant)
    container = create_container()
    capture = Capture()
    container.add_instance(database.settings(), provides=PostgresSettings)
    container.add_instance(SETTINGS)
    container.add_instance(NoEmbedding(), provides=EmbeddingGateway)
    container.add_instance(capture, provides=RankFusionService)
    container.add_instance(
        ReplaySummaryGateway.for_dataset(
            dataset=book, recorded=RecordedSummaries.load(dataset=book)
        ),
        provides=SummaryGateway,
    )
    try:
        await database.empty_tables(engine=await container.aresolve(PostgresEngine))
        async with ApiClientFactory(container=container).create() as api:
            indexed = await index(api_client=api, dataset=book)
            search = container.resolve(SearchUseCase)
            rows = {
                q.id: await extend(search, capture, indexed.labels_by_id, q.text, [])
                for q in book.queries
                if q.metadata.split == split
            }
        print(variant, split, len(rows), sum(len(row[1]) for row in rows.values()))
        with (OUT / f"lexical_{variant}_{split}.json").open("x") as handle:
            json.dump({"ingest": indexed.ingest_ms, "queries": rows}, handle, separators=(",", ":"))
            handle.write("\n")
    finally:
        await container.aclose()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if sys.argv[1] == "test":
        assert (OUT / "selection.json").exists()
    with PostgresContainer("pgvector/pgvector:pg18", driver="asyncpg") as postgres:
        database = PostgresTestDatabase(url=postgres.get_connection_url())
        database.migrate()
        for variant in sys.argv[2:]:
            asyncio.run(collect(database, variant, sys.argv[1]))
