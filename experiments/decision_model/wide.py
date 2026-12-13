"""Extend the frozen prefix with fresh, deeper RRF candidates using an isolated Postgres."""

import asyncio
import json
import sys
from time import perf_counter

from testcontainers.community.postgres import PostgresContainer

from experiments.decision_model.judge import BOOK, ROOT, Passage, passages
from experiments.decision_model.retrieve import Capture
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.services.rank_fusion_service import RankFusionService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.search import SearchQuery, SearchUseCase
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.ioc.container import create_container
from tests._support.api_client_factory import ApiClientFactory
from tests._support.postgres_test_database import PostgresTestDatabase
from tests.evals.harness.dataset import Dataset, RecordedSummaries
from tests.evals.harness.run import ReplaySummaryGateway, index


def wider_inputs(book: Dataset) -> dict[str, tuple[float, list[Passage]]]:
    pool = passages(book, summaries=True)
    selections = {}
    for path in ROOT.glob(f"wide_{book.variant}_*.json"):
        for key, (ms, pairs) in json.loads(path.read_bytes()).items():
            selections[key] = (ms, [pool[label][chunk] for label, chunk in pairs])
    return selections


async def extend(
    search: SearchUseCase, capture: Capture, labels: dict, text: str, prefix: list
) -> list:
    start = perf_counter()
    result = await search.execute(query=SearchQuery(text=text, limit=100))
    elapsed = round((perf_counter() - start) * 1000, 3)
    pairs = dict(prefix)
    for hit in result.hits:
        if hit.document is None:
            pairs.setdefault(labels[str(hit.client.id)], 0)
        else:
            key = str(hit.document.id)
            pairs.setdefault(labels[key], capture.chunks[key])
    return [elapsed, list(pairs.items())[:100]]


async def collect(database: PostgresTestDatabase, variant: str, split: str) -> None:
    book = Dataset.load_unjudged(root=BOOK, variant=variant)
    frozen = json.loads((ROOT / f"{variant}_candidates.json").read_bytes())["queries"]
    container = create_container()
    capture = Capture()
    settings = SearchSettings.model_construct(
        reranker_enabled=False, retriever_limit=400, document_candidate_limit=100
    )
    container.add_instance(database.settings(), provides=PostgresSettings)
    container.add_instance(settings)
    container.add_instance(capture, provides=RankFusionService)
    container.add_instance(
        ReplaySummaryGateway.for_dataset(
            dataset=book, recorded=RecordedSummaries.load(dataset=book)
        ),
        provides=SummaryGateway,
    )
    try:
        await database.empty_tables(engine=await container.aresolve(PostgresEngine))
        await container.resolve(WarmUpModelsUseCase).execute()
        async with ApiClientFactory(container=container).create() as api:
            indexed = await index(api_client=api, dataset=book)
            search = container.resolve(SearchUseCase)
            wider = {}
            for query in book.queries:
                if query.metadata.split == split:
                    wider[query.id] = await extend(
                        search, capture, indexed.labels_by_id, query.text, frozen[query.id][1]
                    )
        print(variant, split, len(wider), min(len(row[1]) for row in wider.values()))
        (ROOT / f"wide_{variant}_{split}.json").write_text(
            json.dumps(wider, separators=(",", ":")) + "\n"
        )
    finally:
        await container.aclose()


if __name__ == "__main__":
    pg = PostgresContainer("pgvector/pgvector:pg18", driver="asyncpg")
    with pg.with_command("postgres -c hnsw.ef_search=400") as postgres:
        database = PostgresTestDatabase(url=postgres.get_connection_url())
        database.migrate()
        for variant in sys.argv[2:]:
            asyncio.run(collect(database, variant, sys.argv[1]))
