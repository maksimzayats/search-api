"""Explicit dependency-injection wiring for every settings, resource, port, and controller."""

from diwire import Container, DependencyRegistrationPolicy, MissingPolicy

from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.clients.infrastructure.anthropic.anthropic_client import (
    AnthropicClient,
    AnthropicClientResource,
)
from search_api.core.clients.infrastructure.anthropic.anthropic_settings import AnthropicSettings
from search_api.core.clients.infrastructure.anthropic.summary_gateway import (
    AnthropicSummaryGateway,
)
from search_api.core.clients.infrastructure.anthropic.summary_settings import SummarySettings
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_repository import (
    PostgresDocumentChunkRepository,
)
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.services.chunking_service import ChunkingService
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.clients.use_cases.add_client_document import AddClientDocumentUseCase
from search_api.core.clients.use_cases.create_client import CreateClientUseCase
from search_api.core.clients.use_cases.get_client import GetClientUseCase
from search_api.core.clients.use_cases.get_client_document import GetClientDocumentUseCase
from search_api.core.search.gateways.decider_gateway import DeciderGateway
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.infrastructure.fastembed.reranker_gateway import (
    FastembedRerankerGateway,
)
from search_api.core.search.infrastructure.fastembed.reranker_model import (
    FastembedRerankerModel,
    FastembedRerankerModelResource,
)
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.infrastructure.openrouter.client import (
    OpenRouterClient,
    OpenRouterClientResource,
)
from search_api.core.search.infrastructure.openrouter.decider_gateway import (
    OpenRouterDeciderGateway,
)
from search_api.core.search.services.query_cleanup_service import QueryCleanupService
from search_api.core.search.services.rank_fusion_service import RankFusionService
from search_api.core.search.services.rerank_cut_service import RerankCutService
from search_api.core.search.services.search_hit_service import SearchHitService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.search import SearchUseCase
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.fastembed.embedding_gateway import (
    FastembedEmbeddingGateway,
)
from search_api.core.shared.infrastructure.fastembed.embedding_model import (
    FastembedEmbeddingModel,
    FastembedEmbeddingModelResource,
)
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from search_api.core.shared.infrastructure.postgres.engine import (
    PostgresEngine,
    PostgresEngineResource,
)
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.core.shared.infrastructure.postgres.transaction_factory import (
    PostgresTransactionFactory,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.delivery.fastapi.controllers.clients import ClientsController
from search_api.delivery.fastapi.controllers.search import SearchController
from search_api.delivery.fastapi.factory import FastAPIFactory


def create_container() -> Container:
    """Create and wire the application DI container.

    Every component is registered explicitly with `container.add(...)`, and every resource
    that opens connections or loads models lazily with `container.add_context_manager(...)`.
    Auto-registration is disabled (`MissingPolicy.ERROR`), so resolving an unregistered type
    fails immediately. Every resolved object lives as long as the container;
    `container.aclose()` closes all managed resources.
    """
    container = Container(
        missing_policy=MissingPolicy.ERROR,
        dependency_registration_policy=DependencyRegistrationPolicy.IGNORE,
    )

    # Settings and resources.
    container.add(PostgresSettings, dependencies={})  # Reads the environment on first resolve.
    container.add(AnthropicSettings, dependencies={})
    container.add(SummarySettings, dependencies={})
    container.add(FastembedSettings, dependencies={})
    container.add(RerankerSettings, dependencies={})
    container.add(SearchSettings, dependencies={})
    container.add_context_manager(PostgresEngineResource, provides=PostgresEngine)
    container.add_context_manager(OpenRouterClientResource, provides=OpenRouterClient)
    container.add_context_manager(AnthropicClientResource, provides=AnthropicClient)
    container.add_context_manager(
        FastembedEmbeddingModelResource,
        provides=FastembedEmbeddingModel,
    )
    container.add_context_manager(FastembedRerankerModelResource, provides=FastembedRerankerModel)

    # Ports -> implementations.
    container.add(PostgresTransactionFactory, provides=TransactionFactory)
    container.add(PostgresClientRepository, provides=ClientRepository)
    container.add(PostgresDocumentRepository, provides=DocumentRepository)
    container.add(PostgresDocumentChunkRepository, provides=DocumentChunkRepository)
    container.add(AnthropicSummaryGateway, provides=SummaryGateway)
    container.add(FastembedEmbeddingGateway, provides=EmbeddingGateway)
    container.add(OpenRouterDeciderGateway, provides=DeciderGateway)
    container.add(FastembedRerankerGateway, provides=RerankerGateway)

    # Services.
    container.add(ChunkingService)
    container.add(DocumentPassageService)
    container.add(QueryCleanupService)
    container.add(RankFusionService)
    container.add(RerankCutService)
    container.add(SearchHitService)

    # Use cases.
    container.add(CreateClientUseCase)
    container.add(GetClientUseCase)
    container.add(AddClientDocumentUseCase)
    container.add(GetClientDocumentUseCase)
    container.add(SearchUseCase)
    container.add(WarmUpModelsUseCase)

    # HTTP delivery.
    container.add(ClientsController)
    container.add(SearchController)
    container.add(FastAPIFactory)

    return container
