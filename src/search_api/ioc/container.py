from diwire import Container, DependencyRegistrationPolicy, MissingPolicy

from search_api.core.clients.infrastructure.in_memory.client_repository import (
    InMemoryClientRepository,
)
from search_api.core.clients.infrastructure.in_memory.document_repository import (
    InMemoryDocumentRepository,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.search.gateways.search_gateway import SearchGateway
from search_api.core.search.infrastructure.stub.search_gateway import StubSearchGateway


def get_container() -> Container:
    """Create the app container.

    Concrete classes (use cases, controllers, factory) register themselves on first
    resolve. Only ports (abstract repositories and gateways) need a binding here.
    Every resolved object lives as long as the container, so the in-memory
    repositories keep their data between requests.
    """
    container = Container(
        missing_policy=MissingPolicy.REGISTER_RECURSIVE,
        dependency_registration_policy=DependencyRegistrationPolicy.REGISTER_RECURSIVE,
    )
    container.add(InMemoryClientRepository, provides=ClientRepository)
    container.add(InMemoryDocumentRepository, provides=DocumentRepository)
    container.add(StubSearchGateway, provides=SearchGateway)
    return container
