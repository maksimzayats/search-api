import pytest
from diwire import Container

from search_api.ioc.container import get_container
from tests._support.api_client_factory import ApiClientFactory


@pytest.fixture
def container() -> Container:
    """Return a fresh app container. Tests add overrides before they open an API client."""
    return get_container()


@pytest.fixture
def api_client_factory(container: Container) -> ApiClientFactory:
    """Return a factory that opens an HTTP client for the app built from `container`."""
    return ApiClientFactory(container=container)
