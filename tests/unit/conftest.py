import pytest
from diwire import Container

from search_api.core.clients.services.chunking_service import ChunkingService
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.search.services.rank_fusion_service import RankFusionService


@pytest.fixture
def chunking_service(app_container: Container) -> ChunkingService:
    return app_container.resolve(ChunkingService)


@pytest.fixture
def document_passage_service(app_container: Container) -> DocumentPassageService:
    return app_container.resolve(DocumentPassageService)


@pytest.fixture
def rank_fusion_service(app_container: Container) -> RankFusionService:
    return app_container.resolve(RankFusionService)
