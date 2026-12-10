from diwire import Container, DependencyRegistrationPolicy, MissingPolicy

from search_api.api import Api
from search_api.database import Database
from search_api.documents import AddDocument
from search_api.embedder import Embedder, FastembedEmbedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.reranker import FastembedReranker, Reranker
from search_api.search import Search
from search_api.settings import Settings
from search_api.summarizer import ClaudeSummarizer, Summarizer


def create_container() -> Container:
    """Register every component of the app. Nothing is registered automatically.

    Tests replace the three external systems (Claude and the two local models) with fakes:
    `container.add_instance(FakeReranker(), provides=Reranker)`.
    """
    container = Container(
        missing_policy=MissingPolicy.ERROR,
        dependency_registration_policy=DependencyRegistrationPolicy.IGNORE,
    )
    container.add_instance(Settings())
    container.add(Database)
    container.add(ClientRepository)
    container.add(DocumentRepository)
    container.add(ClaudeSummarizer, provides=Summarizer)
    container.add(FastembedEmbedder, provides=Embedder)
    container.add(FastembedReranker, provides=Reranker)
    container.add(AddDocument)
    container.add(Search)
    container.add(Api)
    return container
