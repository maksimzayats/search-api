import pytest
from diwire import Container

from search_api.ioc.container import get_container


@pytest.fixture
def container() -> Container:
    """Return a fresh app container. Tests add overrides before they build the app."""
    return get_container()
